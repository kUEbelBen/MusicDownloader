"""Findet Titel (Metadaten von Deezer) auf YouTube Music, lädt das Audio (M4A) und schreibt Tags + Cover."""
import logging
import re
import unicodedata
import glob
import itertools
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor, wait
from difflib import SequenceMatcher
from pathlib import Path

import httpx
import yt_dlp

try:  # JS-Laufzeit für yt-dlp (nötig, sonst blockt YouTube viele Downloads mit 403)
    from deno import find_deno_bin
    _JS_RUNTIMES = {"deno": {"path": find_deno_bin()}}
except Exception:  # noqa: BLE001
    _JS_RUNTIMES = {"deno": {}}
from mutagen.mp4 import MP4, MP4Cover
from ytmusicapi import YTMusic

from . import auth, config, db, genres, lyrics, navidrome
from .catalog import CatalogError, catalog
from .catalog import release_type as _release_type

log = logging.getLogger("downloader")
_executor = ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_DOWNLOADS)
_ytm = YTMusic()


# ---------- Hilfsfunktionen ----------

def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]|feat\..*|ft\..*|- .*remaster.*", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _safe(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")
    return name[:150] or "_"


def build_path(track: dict, playlist: str | None = None) -> Path:
    values = {
        "artist": track["artists"][0] if track["artists"] else "Unbekannt",
        "album_artist": track.get("album_artist") or (track["artists"] or ["Unbekannt"])[0],
        "album": track.get("album") or "Singles",
        "title": track["title"],
        # Ab CD 2 mit CD-Nummer davor ("2-01"), sonst überschreiben sich gleichnamige Titel
        # verschiedener CDs (z. B. zweimal "01 - Intro")
        "track": (f"{track['disc_number']}-" if (track.get("disc_number") or 1) > 1 else "")
                 + f"{track.get('track_number') or 0:02d}",
        "disc": str(track.get("disc_number") or 1),
        "year": track.get("year") or "",
        "playlist": playlist or "",
        "genre": (track.get("genres") or ["Unbekannt"])[0],
    }
    parts = [_safe(p.format(**values)) for p in config.settings.track_template.split("/") if p.strip()]
    path = config.settings.music_dir.joinpath(*parts)
    # Endung anhängen, nicht with_suffix(): sonst wird „Mr. Brightside“ zu „Mr.m4a“
    return path.with_name(path.name + ".m4a")


# ---------- YouTube-Music-Suche ----------

def _score(track: dict, cand: dict) -> float:
    dur = cand.get("duration_seconds")
    if not dur or not cand.get("videoId"):
        return 0
    diff = abs(dur - (track.get("duration_ms") or 0) / 1000)
    if diff > 15:
        return 0
    title = SequenceMatcher(None, _norm(track["title"]), _norm(cand.get("title", ""))).ratio()
    cand_artists = _norm(" ".join(a["name"] for a in cand.get("artists") or []))
    artist = max(
        (SequenceMatcher(None, _norm(a), cand_artists).ratio() for a in track["artists"]), default=0
    )
    if _norm(track["artists"][0]) in cand_artists:
        artist = 1.0
    return title * 0.45 + artist * 0.35 + (1 - diff / 15) * 0.20


def find_on_youtube(track: dict) -> list[str]:
    """Passende YouTube-Music-Titel, bester zuerst (max. 3) – falls der beste gesperrt ist."""
    queries = []
    if track.get("isrc"):
        queries.append(track["isrc"])
    queries.append(f"{', '.join(track['artists'])} - {track['title']}")
    scores: dict[str, float] = {}
    for q in queries:
        try:
            results = _ytm.search(q, filter="songs", limit=10)
        except Exception as e:  # noqa: BLE001
            log.warning("YT-Music-Suche fehlgeschlagen (%s): %s", q, e)
            continue
        for cand in results:
            s = _score(track, cand)
            if s >= 0.55:
                scores[cand["videoId"]] = max(s, scores.get(cand["videoId"], 0))
        if scores and max(scores.values()) >= 0.8:
            break
    return sorted(scores, key=scores.get, reverse=True)[:3]


class AgeRestricted(Exception):
    pass


def _cookie_file() -> str | None:
    path = config.settings.youtube_cookies
    return str(path) if path and path.is_file() else None


# ---------- Download + Tagging ----------

# ---------- Abbrechen ----------

class Cancelled(Exception):
    pass


_cancelled: set[int] = set()       # IDs, die abgebrochen werden sollen
_futures: dict[int, object] = {}   # ID -> Future in der Warteschlange


def _check_cancel(download_id: int | None):
    if download_id is not None and download_id in _cancelled:
        raise Cancelled()


def cancel(download_id: int) -> str:
    """Wartend: gleich raus. Läuft gerade: yt-dlp bricht beim nächsten Fortschritt ab, _run räumt auf."""
    _cancelled.add(download_id)
    fut = _futures.pop(download_id, None)
    if fut is not None and fut.cancel():  # hatte noch nicht angefangen
        _cancelled.discard(download_id)
        db.delete_download(download_id)
        return "queued"
    return "running"


def _remove_partial(target: Path):
    """Halb geladene Dateien und dadurch leer gewordene Ordner entfernen."""
    stem = target.with_suffix("")
    for f in target.parent.glob(glob.escape(stem.name) + ".*"):
        f.unlink(missing_ok=True)
    music_dir = config.settings.music_dir
    folder = target.parent
    while folder != music_dir and music_dir in folder.parents:
        try:
            folder.rmdir()  # nur wenn leer
        except OSError:
            break
        folder = folder.parent


def _download_audio(video_id: str, target: Path, download_id: int | None = None):
    target.parent.mkdir(parents=True, exist_ok=True)
    opts = {
        # m4a/AAC direkt laden: braucht kein ffmpeg
        "format": "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]",
        "outtmpl": str(target.with_suffix("")) + ".%(ext)s",
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "overwrites": True,
        "js_runtimes": _JS_RUNTIMES,
        "retries": 5,
        # Abbrechen: der Hook läuft bei jedem Fortschritt, die Ausnahme beendet yt-dlp
        "progress_hooks": [lambda _d: _check_cancel(download_id)],
    }
    cookies = _cookie_file()
    if cookies:
        opts["cookiefile"] = cookies
    last = None
    for _ in range(2):  # YouTube liefert gelegentlich sporadisch 403 – einmal neu versuchen
        _check_cancel(download_id)
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([f"https://music.youtube.com/watch?v={video_id}"])
            break
        except Cancelled:
            raise
        except yt_dlp.utils.DownloadError as e:
            _check_cancel(download_id)  # yt-dlp verpackt die Ausnahme aus dem Hook manchmal
            if "confirm your age" in str(e) or "age-restricted" in str(e).lower():
                raise AgeRestricted(str(e)) from e  # neu versuchen bringt hier nichts
            last = e
    else:
        raise last
    if not target.exists():
        raise RuntimeError("Audiodatei wurde nicht erstellt")


RELEASE_TYPE_TAG = "----:com.apple.iTunes:MusicBrainz Album Type"  # liest Navidrome als „releasetype“


def release_type(track: dict) -> str | None:
    return _release_type(track.get("album_type"), track.get("total_tracks"))


def _tag(path: Path, track: dict):
    audio = MP4(path)
    audio["\xa9nam"] = track["title"]
    audio["\xa9ART"] = ", ".join(track["artists"])
    # Gemeinschaftsalbum: alle Hauptkünstler als einzelne Werte – Navidrome zeigt das Album dann
    # bei jedem von ihnen („Bonez MC • RAF Camora“). Mit Komma in einem Wert hielte Navidrome
    # das für einen einzigen Künstler. Der Ordner bleibt beim ersten (siehe build_path).
    audio["aART"] = track.get("album_artists") or [track.get("album_artist") or track["artists"][0]]
    if track.get("album"):
        audio["\xa9alb"] = track["album"]
    if track.get("year"):
        audio["\xa9day"] = track["year"]
    if track.get("track_number"):
        audio["trkn"] = [(track["track_number"], track.get("total_tracks") or 0)]
    if track.get("disc_number"):
        audio["disk"] = [(track["disc_number"], 0)]
    if track.get("genres"):
        audio["\xa9gen"] = track["genres"]
    kind = release_type(track)
    if kind:
        audio[RELEASE_TYPE_TAG] = kind.encode()
        audio.pop("cpil", None)  # keine Compilations (siehe release_type)
    audio["----:com.apple.iTunes:DEEZER_ID"] = track["id"].encode()
    if track.get("isrc"):
        audio["----:com.apple.iTunes:ISRC"] = track["isrc"].encode()
    if track.get("cover"):
        try:
            # raise_for_status: Für fehlende Bilder leitet Deezer um, das ergäbe ein leeres Cover
            img = httpx.get(track["cover"], timeout=20).raise_for_status().content
            audio["covr"] = [MP4Cover(img, imageformat=MP4Cover.FORMAT_JPEG)]
        except httpx.HTTPError:
            pass
    audio.save()


def _full_track(track: dict) -> dict:
    """Metadaten nachladen (Gäste, Album, Tracknummer, ISRC). Bei Überlastung von Deezer kurz warten."""
    for attempt in range(3):
        try:
            return catalog.track(track["id"])
        except CatalogError as e:
            if e.status != 429 or attempt == 2:
                raise
            time.sleep(10)


def _run(download_id: int, track: dict, playlist: str | None, retag: bool = False):
    _futures.pop(download_id, None)
    target = None
    try:
        _check_cancel(download_id)
        db.update_download(download_id, status="downloading")
        if track.get("partial"):
            # Suche/Playlist liefern nur das Nötigste: Album, Gäste, Tracknummer, ISRC nachladen
            track = _full_track(track)
            db.update_download(
                download_id, title=track["title"], artist=", ".join(track["artists"]),
                album=track.get("album"), album_id=track.get("album_id"), cover_url=track.get("cover"),
                duration_ms=track.get("duration_ms"),
            )
        # Genre: nur vorab suchen, wenn die Ordnerstruktur {genre} braucht – sonst nach dem
        # Download im Hintergrund, damit die Genre-Suche (Apple: ~20 Anfragen/Min.) nicht bremst
        genre_now = "{genre}" in config.settings.track_template
        if genre_now:
            track = {**track, "genres": genres.lookup(track)}
            db.update_download(download_id, genre="; ".join(track["genres"]))
        target = build_path(track, playlist)
        if target.exists():
            if retag:
                # Album-Download: vorhandene Datei (z. B. aus einer anderen Ausgabe des Albums)
                # bekommt die Tags dieses Albums – sonst zeigt Navidrome zwei Alben an
                try:
                    _tag(target, track)
                except Exception:  # noqa: BLE001
                    log.exception("Tags von %s konnten nicht aktualisiert werden", target)
            db.update_download(download_id, status="done", file_path=str(target),
                               finished_at=_now(),
                               error="Datei war bereits vorhanden" + (" – Tags ans Album angepasst" if retag else ""))
            if not genre_now and not genres.has_genre(target):
                genres.schedule(download_id, target, track)
            return
        candidates = find_on_youtube(track)
        if not candidates:
            raise RuntimeError("Kein passender Titel auf YouTube Music gefunden")
        for i, video_id in enumerate(candidates):
            db.update_download(download_id, youtube_id=video_id)
            try:
                _download_audio(video_id, target, download_id)
                break
            except AgeRestricted:
                log.info("%s ist altersbeschränkt – nächster Treffer", video_id)
                if i == len(candidates) - 1:
                    raise RuntimeError(
                        "Bei YouTube altersbeschränkt – lässt sich nur mit YouTube-Cookies laden "
                        "(DOWNLOADER_YOUTUBE_COOKIES in docker-compose.yml)" if not _cookie_file() else
                        "Bei YouTube altersbeschränkt – auch mit den hinterlegten Cookies nicht "
                        "ladbar (Konto nicht altersverifiziert oder Cookies abgelaufen?)") from None
        _check_cancel(download_id)
        _tag(target, track)
        lyrics.download_for(target, track)  # optional: ohne Treffer läuft der Download normal weiter
        db.update_download(download_id, status="done", file_path=str(target), finished_at=_now())
        if not genre_now:
            genres.schedule(download_id, target, track)  # Datei ist fertig, Genre kommt gleich dazu
    except Cancelled:
        # Abbruch-Stellen liegen alle vor „fertig“ und nach „Datei gab es noch nicht“ –
        # was unter target liegt, ist also nur unser halber Download
        log.info("Download %s abgebrochen", download_id)
        if target is not None:
            _remove_partial(target)
        db.delete_download(download_id)
    except Exception as e:  # noqa: BLE001
        log.exception("Download %s fehlgeschlagen", download_id)
        msg = str(e).replace("ERROR: ", "")
        db.update_download(download_id, status="error", error=msg[:300], finished_at=_now())
    finally:
        _cancelled.discard(download_id)


def _now() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _wait_for_rows(row_ids: set[int], max_wait: float = 6 * 3600):
    """Warten, bis alle Einträge fertig oder fehlgeschlagen sind – auch übersprungene Songs,
    die gerade für jemand anderen laden, gehören in die Playlist."""
    deadline = time.time() + max_wait
    while time.time() < deadline:
        row_ids = {i for i in row_ids
                   if (d := db.get_download(i)) and d["status"] in ("queued", "downloading")}
        if not row_ids:
            return
        time.sleep(5)
    log.warning("Playlist: %d Songs laden nach %s s immer noch", len(row_ids), max_wait)


def _done_rows(row_ids: list[int]) -> list[dict]:
    rows = [db.get_download(i) for i in dict.fromkeys(row_ids)]
    return [r for r in rows if r and r["status"] == "done" and r.get("file_path")]


def _songs(count: int) -> str:
    return "1 Song" if count == 1 else f"{count} Songs"


def enqueue(tracks: list[dict], source: str | None = None, playlist: str | None = None,
            force: bool = False, user: dict | None = None, add_to: str | None = None,
            source_id: str | None = None) -> dict:
    """Stellt Titel in die Warteschlange. Bereits geladene Titel werden übersprungen.
    source, source_id: woher die Titel kommen, z. B. "playlist:Name" und die Deezer-ID dazu.
    playlist: eine Deezer-Playlist wird geladen (Navidrome-Playlist, Platzhalter {playlist}).
    add_to: in diese Navidrome-Playlist des Benutzers packen (statt in eine namens playlist)."""
    queued, skipped, futures = 0, 0, []
    row_ids: list[int] = []  # Eintrag je Titel (neu oder schon vorhanden) – für die Playlist
    retag = bool(source and source.startswith("album:"))
    for t in tracks:
        existing = None if force else (db.find_done(t["id"]) or db.find_active(t["id"]))
        if existing:
            skipped += 1
            row_ids.append(existing["id"])
            continue
        did = db.add_download(t, source, (user or {}).get("username"), source_id)
        row_ids.append(did)
        fut = _executor.submit(_run, did, t, playlist, retag)
        _futures[did] = fut
        futures.append(fut)
        queued += 1
    creds = auth.navidrome_creds(user)  # Playlist gehört dem angemeldeten Benutzer
    # Die ausdrücklich gewählte Playlist hat Vorrang: Sonst landeten die Songs einer Deezer-Playlist
    # unter deren Namen, obwohl man eine andere ausgesucht hat
    target = add_to or playlist
    if target and creds:
        # Playlist erst anlegen, wenn alle Titel fertig sind – dann stehen die echten Pfade fest
        def finish():
            wait(futures)
            _wait_for_rows(set(row_ids))
            try:
                rows = _done_rows(row_ids)
                failed = len(set(row_ids)) - len(rows)
                r = navidrome.sync_playlist(target, rows, creds, auth.scan_creds(user))
                what = (f"mit {_songs(r['added'])} angelegt" if not r.get("updated")
                        else f"um {_songs(r['added'])} ergänzt" if r["added"]
                        else "unverändert – die Songs waren schon drin")
                problems = ([f"{_songs(failed)} nicht geladen"] if failed else []) \
                    + ([f"{_songs(r['missing'])} in Navidrome nicht gefunden"] if r["missing"] else [])
                notify(f"Navidrome-Playlist „{target}“ {what}"
                       + (" – " + ", ".join(problems) if problems else ""),
                       error=bool(problems), user=user["username"])
            except Exception as e:  # noqa: BLE001
                log.exception("Navidrome-Playlist %s fehlgeschlagen", target)
                notify(f"Navidrome-Playlist „{target}“ fehlgeschlagen: {e}", error=True, user=user["username"])
        threading.Thread(target=finish, daemon=True).start()
    return {"queued": queued, "skipped": skipped}


# Meldungen aus dem Hintergrund (z. B. Navidrome-Playlist fertig) – das Frontend zeigt sie als Toast
_events: deque = deque(maxlen=50)
_event_ids = itertools.count(1)


def notify(msg: str, error: bool = False, user: str | None = None):
    """user gesetzt: nur dieser Benutzer bekommt die Meldung zu sehen."""
    _events.append({"id": next(_event_ids), "msg": msg, "error": error, "user": user})


def events(username: str | None = None) -> list[dict]:
    return [e for e in _events if e["user"] in (None, username)]


def delete_song(file_path: str) -> dict:
    """Löscht einen Song von der Festplatte: Audiodatei, .lrc und dadurch leer gewordene
    Album-/Künstlerordner. Gelöscht wird nur innerhalb des Musikordners."""
    music_dir = config.settings.music_dir.resolve()
    path = Path(file_path).expanduser().resolve()
    if not path.is_relative_to(music_dir) or path == music_dir:
        raise ValueError("Die Datei liegt nicht im Musikordner und wird deshalb nicht gelöscht")

    files = 0
    for f in (path, path.with_suffix(".lrc")):
        if f.is_file():
            f.unlink()
            files += 1

    # Leere Ordner nach oben hin aufräumen (Album, dann Künstler), nie den Musikordner selbst
    folders, parent = 0, path.parent
    while parent != music_dir and parent.is_relative_to(music_dir):
        try:
            parent.rmdir()  # klappt nur, wenn der Ordner leer ist
        except OSError:
            break
        folders += 1
        parent = parent.parent

    return {"files": files, "folders": folders}
