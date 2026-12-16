"""Genres zu Songs ermitteln und speichern.

Quellen (beide kostenlos, ohne API-Schlüssel):
- iTunes-Suche: ein Hauptgenre pro Titel (z. B. "Hip-Hop/Rap") – deckt fast alles ab.
- MusicBrainz: Genres des Künstlers (z. B. "Dancehall", "Pop Rap") – ergänzend, falls vorhanden.

Gespeichert wird als Genre-Tag in der M4A (mehrere Werte, Navidrome liest das) und in der Datenbank.

Fehlende Genres für schon geladene Songs nachholen:
    python -m downloader_app.genres          (nur Songs ohne Genre)
    python -m downloader_app.genres --alle   (alle Songs neu)
"""
import logging
import re
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import httpx
from mutagen.mp4 import MP4

from . import db

log = logging.getLogger("genres")

ITUNES_URL = "https://itunes.apple.com/search"
MB_URL = "https://musicbrainz.org/ws/2"
HEADERS = {"User-Agent": "MusicDownloader/1.0 (self-hosted)", "Accept": "application/json"}
MAX_GENRES = 3


class _Throttle:
    """Mindestabstand zwischen Anfragen an einen Dienst – auch bei parallelen Downloads."""

    def __init__(self, interval: float):
        self.interval = interval
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self):
        with self._lock:
            pause = self._last + self.interval - time.time()
            if pause > 0:
                time.sleep(pause)
            self._last = time.time()


# iTunes-Genre pro Album merken: Songs eines Albums haben fast immer dasselbe Genre.
# Schlüssel ist (Album, Künstler) – so bekommen Sampler/Compilations trotzdem Genres pro Künstler,
# und Playlists sucht jeder Song selbst (nur Songs aus demselben Album teilen sich das Ergebnis).
_album_genres: dict[tuple[str, str], str] = {}
_album_lock = threading.Lock()

# Genre-Suche nach dem Download: ein eigener Hintergrund-Thread, damit Downloads nicht warten
_queue = ThreadPoolExecutor(max_workers=1, thread_name_prefix="genres")

_itunes = _Throttle(3.0)  # Apple erlaubt etwa 20 Anfragen pro Minute
_mb = _Throttle(1.1)      # MusicBrainz erlaubt 1 Anfrage pro Sekunde
_client = httpx.Client(timeout=15, headers=HEADERS)


# Buchstaben, die NFKD nicht zerlegt und die sonst verloren gingen (z. B. "Diøn" -> "Dion")
_TRANSLIT = str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE",
                           "ß": "ss", "đ": "d", "Đ": "D", "ł": "l", "Ł": "L", "þ": "th"})


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").translate(_TRANSLIT)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]|feat\..*|ft\..*|- .*remaster.*", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _get(throttle: _Throttle, url: str, params: dict) -> dict | None:
    for _ in range(3):
        throttle.wait()
        try:
            r = _client.get(url, params=params)
        except httpx.HTTPError as e:
            log.warning("Genre-Quelle nicht erreichbar (%s): %s", url, e)
            return None
        if r.status_code in (429, 503):  # überlastet / Limit – kurz warten, nochmal
            time.sleep(5)
            continue
        if r.status_code != 200:
            return None
        try:
            return r.json()
        except ValueError:
            return None
    return None


# ---------- iTunes: Genre des Titels ----------

def _base_title(title: str) -> str:
    """Versionszusätze entfernen: "Titanium - Hardstyle" -> "Titanium", "X - Radio Edit" -> "X"."""
    return re.split(r"\s+-\s+", title, maxsplit=1)[0]


def _pick_itunes(data: dict | None, artist: str, title: str, dur: int | None) -> str | None:
    best, best_score = None, 0.0
    for r in (data or {}).get("results", []):
        a, t = _norm(r.get("artistName", "")), _norm(r.get("trackName", ""))
        # Treffer muss zum Künstler passen (sonst z. B. "Secksi" -> "SECHSKIES")
        if _norm(artist) not in a and a not in _norm(artist):
            continue
        score = SequenceMatcher(None, _norm(title), t).ratio()
        if dur and r.get("trackTimeMillis") and abs(dur - r["trackTimeMillis"]) <= 5000:
            score += 0.2
        if score > best_score and r.get("primaryGenreName"):
            best, best_score = r["primaryGenreName"], score
    if best and best_score >= 0.6:
        return best
    # Kein passender Titel: Genre irgendeines Songs desselben Künstlers ist besser als nichts
    for r in (data or {}).get("results", []):
        if _norm(r.get("artistName", "")) == _norm(artist) and r.get("primaryGenreName"):
            return r["primaryGenreName"]
    return None


def itunes_genre(track: dict) -> str | None:
    artist = (track.get("artists") or [""])[0]
    full = track.get("title") or ""
    if not artist or not full:
        return None
    # Erst mit vollem Titel ("Believe Hardstyle Version"), dann ohne Zusatz ("Titanium - Hardstyle" -> "Titanium")
    terms = list(dict.fromkeys([_norm(full), _norm(_base_title(full))]))
    for term in terms:
        if not term:
            continue
        data = _get(_itunes, ITUNES_URL, {
            "term": f"{artist} {term}", "media": "music", "entity": "song", "limit": 10, "country": "DE",
        })
        genre = _pick_itunes(data, artist, term, track.get("duration_ms"))
        if genre:
            return genre
    return None


# ---------- MusicBrainz: Genres des Künstlers (dauerhaft zwischengespeichert) ----------

def _mb_query_escape(s: str) -> str:
    return re.sub(r'([+\-&|!(){}\[\]^"~*?:\\/])', r"\\\1", s)


def _clean_title(title: str) -> str:
    """Titel ohne Versionszusatz, Klammern und Gäste: "Run (feat. RedFoo) - Remix" -> "Run"."""
    t = _base_title(title)
    t = re.sub(r"\(.*?\)|\[.*?\]", "", t)
    t = re.split(r"\s+(?:feat\.?|ft\.?|featuring)\s+", t, maxsplit=1, flags=re.I)[0]
    return t.strip() or title


def mb_artist_genres(artist: str, title: str) -> list[str]:
    """Genres des Künstlers. Der Künstler wird über den Song bestätigt: nur wenn es bei
    MusicBrainz von genau diesem Künstler einen Song mit diesem Titel gibt. Eine reine
    Namenssuche verwechselt sonst gleichnamige Künstler (z. B. "Diøn" mit dem Sänger "Dion")."""
    key = _norm(artist)
    if not key:
        return []
    cached = db.get_artist_genres(key)
    if cached is not None:
        return cached

    base = _norm(_base_title(title))
    found = _get(_mb, f"{MB_URL}/recording", {
        "query": f'recording:"{_mb_query_escape(_clean_title(title))}" AND artist:"{_mb_query_escape(artist)}"',
        "limit": 10, "fmt": "json",
    })
    artist_id = None
    for rec in (found or {}).get("recordings", []):
        if SequenceMatcher(None, base, _norm(rec.get("title", ""))).ratio() < 0.85:
            continue
        for credit in rec.get("artist-credit") or []:
            a = credit.get("artist") or {}
            # exakter Vergleich ohne Umschrift: "Diøn" darf nicht zu "Dion" passen
            if (a.get("name") or "").casefold() == artist.casefold():
                artist_id = a.get("id")
                break
        if artist_id:
            break
    if not artist_id:
        return []  # nicht bestätigt -> lieber keine Zusatz-Genres (wird nicht zwischengespeichert)

    info = _get(_mb, f"{MB_URL}/artist/{artist_id}", {"inc": "genres", "fmt": "json"})
    if info is None:
        return []
    ranked = sorted(info.get("genres", []), key=lambda g: -g.get("count", 0))
    genres = [g["name"] for g in ranked if g.get("count", 0) > 0][:MAX_GENRES]
    db.save_artist_genres(key, genres)
    return genres


# ---------- Zusammenführen ----------

def _pretty(g: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in g.split(" "))


def lookup(track: dict) -> list[str]:
    """Bis zu 3 Genres: zuerst das iTunes-Titelgenre, dann passende Künstler-Genres."""
    try:
        result: list[str] = []
        artist = _norm((track.get("artists") or [""])[0])
        key = (_norm(track.get("album") or ""), artist) if track.get("album") and artist else None
        with _album_lock:
            main = _album_genres.get(key) if key else None
        if not main:
            main = itunes_genre(track)
            if main and key:
                with _album_lock:
                    _album_genres[key] = main
        if main:
            result.append(main)
        for g in mb_artist_genres((track.get("artists") or [""])[0], track.get("title") or ""):
            words = set(_norm(g).split())
            # "hip hop" steckt schon in "Hip-Hop/Rap" -> nicht doppelt
            if any(words <= set(_norm(x).split()) for x in result):
                continue
            result.append(_pretty(g))
        return result[:MAX_GENRES]
    except Exception:  # noqa: BLE001
        log.exception("Genre-Suche fehlgeschlagen")
        return []


def _apply(download_id: int, path: Path, track: dict):
    """Genre suchen, in die Datei schreiben und speichern ("" = gesucht, nichts gefunden)."""
    try:
        found = lookup(track)
        if found and path.exists():
            write_tag(path, found)
        db.update_download(download_id, genre="; ".join(found))
    except Exception:  # noqa: BLE001
        log.exception("Genre für %s konnte nicht gespeichert werden", path)


def schedule(download_id: int, path: Path, track: dict):
    """Genre nach dem Download im Hintergrund nachtragen – der Download ist sofort fertig."""
    _queue.submit(_apply, download_id, path, track)


def _track_from_file(d: dict, path: Path) -> dict:
    audio = MP4(path)
    tags = audio.tags or {}
    return {
        "artists": [a.strip() for a in (tags.get("\xa9ART") or [d.get("artist") or ""])[0].split(",")],
        "title": (tags.get("\xa9nam") or [d.get("title") or ""])[0],
        "album": (tags.get("\xa9alb") or [d.get("album")])[0],
        "duration_ms": int(audio.info.length * 1000),
    }


def resume_pending():
    """Nach einem Neustart: Songs, deren Genre-Suche noch ausstand (genre IS NULL), nachholen."""
    pending = 0
    for d in db.list_downloads():
        if d["status"] != "done" or d.get("genre") is not None or not d.get("file_path"):
            continue
        path = Path(d["file_path"])
        if not path.exists() or path.suffix != ".m4a":
            continue
        try:
            schedule(d["id"], path, _track_from_file(d, path))
            pending += 1
        except Exception:  # noqa: BLE001
            log.exception("Genre-Nachtrag für %s nicht möglich", path)
    if pending:
        log.info("Genre-Suche für %d Songs nachgeholt", pending)


def write_tag(path: Path, genres: list[str]):
    audio = MP4(path)
    audio["\xa9gen"] = genres
    audio.save()


def has_genre(path: Path) -> bool:
    try:
        return bool((MP4(path).tags or {}).get("\xa9gen"))
    except Exception:  # noqa: BLE001
        return False


def backfill(redo: bool = False):
    """Genres für alle fertigen Downloads nachtragen, die noch keine haben (redo=True: alle neu)."""
    items = [d for d in db.list_downloads() if d["status"] == "done" and d.get("file_path")]
    found = missing = skipped = 0
    for d in items:
        path = Path(d["file_path"])
        if not path.exists() or path.suffix != ".m4a" or (has_genre(path) and not redo):
            skipped += 1
            continue
        track = _track_from_file(d, path)
        genres = lookup(track)
        if genres:
            write_tag(path, genres)
            db.update_download(d["id"], genre="; ".join(genres))
            found += 1
            print(f"✓ {track['artists'][0]} - {track['title']}: {', '.join(genres)}")
        else:
            if d.get("genre") is None:
                db.update_download(d["id"], genre="")  # gesucht, nichts gefunden
            missing += 1
            print(f"✗ {track['artists'][0]} - {track['title']}")
    print(f"\nFertig: {found} mit Genre, {missing} ohne Treffer, {skipped} übersprungen")


if __name__ == "__main__":
    import sys

    db.init_db()
    # --alle: auch Songs mit vorhandenem Genre neu bestimmen
    backfill(redo="--alle" in sys.argv)
