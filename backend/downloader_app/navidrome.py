"""Playlists direkt in Navidrome anlegen (Subsonic-API).

So angelegte Playlists gehören dem angemeldeten Benutzer und lassen sich dort frei bearbeiten.
Ablauf: Navidrome neu einlesen lassen → Songs dort finden → Playlist anlegen bzw. ergänzen.
"""
import logging
import time
import unicodedata
from pathlib import Path

import httpx
from mutagen.mp4 import MP4

from . import config

log = logging.getLogger("navidrome")

API_VERSION = "1.16.1"
CLIENT = "MusicDownloader"


class NavidromeError(Exception):
    pass


class NavidromeUnavailable(NavidromeError):
    """Navidrome antwortet nicht (aus, neu gestartet, falsche Adresse)."""


def call_as(creds: dict, endpoint: str, params: list[tuple[str, str]] | None = None,
            timeout: float = 30) -> dict:
    """Eine Anfrage an Navidrome mit dem Zugang eines angemeldeten Benutzers."""
    # Token = md5(Passwort + Salt), im Browser berechnet. Das Passwort sieht dieser Dienst nie.
    # Für Navidrome reichen Token und Salt aber zum Anmelden, sie sind also auch geheim.
    base = [("u", creds["navidrome_user"]), ("t", creds["navidrome_token"]), ("s", creds["navidrome_salt"]),
            ("v", API_VERSION), ("c", CLIENT), ("f", "json")]
    server = config.settings.navidrome_url
    try:
        r = httpx.get(f"{server}/rest/{endpoint}", params=base + (params or []), timeout=timeout)
        r.raise_for_status()
        data = r.json()["subsonic-response"]
    except (httpx.HTTPError, ValueError, KeyError) as e:
        # Den Text von e nicht weitergeben: httpx nennt darin die ganze Adresse samt Token und
        # Salt. "from None" hält ihn auch aus dem Log heraus.
        raise NavidromeUnavailable(
            f"Navidrome nicht erreichbar ({server}, {type(e).__name__})") from None
    if data.get("status") != "ok":
        err = data.get("error") or {}
        if err.get("code") in (40, 41):
            raise NavidromeError("Navidrome: Benutzername oder Passwort falsch")
        raise NavidromeError(f"Navidrome: {err.get('message') or 'unbekannter Fehler'}")
    return data


# ---------- Neu einlesen ----------

def rescan(creds: dict | None, max_wait: float = 600) -> bool:
    """Lässt Navidrome neue Dateien einlesen und wartet darauf. False, wenn es keinen Admin-Zugang
    gibt (dann bleibt nur der automatische Scan von Navidrome)."""
    if not creds:
        log.info("Kein Admin angemeldet – warte auf automatischen Scan")
        return False
    try:
        call_as(creds, "startScan")
    except NavidromeError as e:
        log.info("Scan konnte nicht gestartet werden (%s) – warte auf automatischen Scan", e)
        return False
    deadline = time.time() + max_wait
    time.sleep(2)
    while time.time() < deadline:
        status = call_as(creds, "getScanStatus").get("scanStatus") or {}
        if not status.get("scanning"):
            return True
        time.sleep(3)
    log.warning("Navidrome-Scan dauert länger als %s s", max_wait)
    return True


# ---------- Songs finden ----------

def _norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return " ".join(s.split())


def _tags(path: Path, row: dict) -> dict:
    """Was Navidrome sieht, steht in der Datei – also von dort lesen (Fallback: Datenbank)."""
    try:
        audio = MP4(path)
        tags = audio.tags or {}
        return {
            "title": (tags.get("\xa9nam") or [row.get("title")])[0],
            "album": (tags.get("\xa9alb") or [row.get("album")])[0],
            "artist": (tags.get("\xa9ART") or [row.get("artist")])[0],
            "duration": audio.info.length,
        }
    except Exception:  # noqa: BLE001
        return {"title": row.get("title"), "album": row.get("album"), "artist": row.get("artist"),
                "duration": (row.get("duration_ms") or 0) / 1000}


def find_song(path: Path, row: dict, creds: dict) -> str | None:
    t = _tags(path, row)
    try:
        res = call_as(creds, "search3", [("query", t["title"]), ("songCount", "50"),
                                ("artistCount", "0"), ("albumCount", "0")])
    except NavidromeError as e:
        log.warning("Suche nach %s fehlgeschlagen: %s", t["title"], e)
        return None
    songs = (res.get("searchResult3") or {}).get("song") or []
    hits = [s for s in songs
            if _norm(s.get("title")) == _norm(t["title"]) and _norm(s.get("album")) == _norm(t["album"])]
    if not hits:
        return None
    # Bei mehreren (z. B. gleicher Titel auf zwei CDs): Dateiname und Länge entscheiden
    name = path.name.casefold()
    hits.sort(key=lambda s: (not (s.get("path") or "").casefold().endswith(name),
                             abs((s.get("duration") or 0) - t["duration"])))
    return hits[0]["id"]


def song_key(title: str | None, album: str | None) -> tuple[str, str]:
    """Gleicher Song = gleicher Titel im gleichen Album (wie find_song)."""
    return _norm(title), _norm(album)


def file_key(path: str, row: dict) -> tuple[str, str]:
    t = _tags(Path(path), row)
    return song_key(t["title"], t["album"])


def playlist_keys(playlist_id: str, creds: dict) -> set[tuple[str, str]]:
    entries = (call_as(creds, "getPlaylist", [("id", playlist_id)]).get("playlist") or {}).get("entry") or []
    return {song_key(e.get("title"), e.get("album")) for e in entries}


# ---------- Playlist anlegen / ergänzen ----------

def _own_playlist(name: str, creds: dict) -> dict | None:
    user = creds["navidrome_user"]
    for p in (call_as(creds, "getPlaylists").get("playlists") or {}).get("playlist") or []:
        # synchronisierte Playlists (aus .m3u8) sind schreibgeschützt – die nicht anfassen
        if p.get("name") == name and p.get("owner") == user and not p.get("readonly"):
            return p
    return None


def sync_playlist(name: str, rows: list[dict], creds: dict, scan_creds: dict | None) -> dict:
    """Legt die Playlist in Navidrome für den Benutzer aus creds an. Gibt es dort schon eine eigene
    mit dem Namen, werden nur fehlende Songs hinten angehängt – eigene Änderungen in Navidrome
    bleiben erhalten. scan_creds: Admin-Zugang, mit dem Navidrome vorher neu einliest."""
    rows = [r for r in rows if r.get("file_path") and Path(r["file_path"]).exists()]
    if not rows:
        return {"added": 0, "missing": 0}
    rescan(scan_creds)

    ids, missing = [], []
    for attempt in range(3):  # frisch geladene Dateien sind evtl. noch nicht eingelesen
        ids, missing = [], []
        for r in rows:
            sid = find_song(Path(r["file_path"]), r, creds)
            (ids.append(sid) if sid else missing.append(r))
        if not missing or attempt == 2:
            break
        time.sleep(20)
        rescan(scan_creds)
    ids = list(dict.fromkeys(ids))  # doppelte raus, Reihenfolge behalten

    existing = _own_playlist(name, creds)
    if existing:
        have = {e["id"] for e in (call_as(creds, "getPlaylist", [("id", existing["id"])])
                                  .get("playlist") or {}).get("entry") or []}
        new = [i for i in ids if i not in have]
        for i in range(0, len(new), 50):
            call_as(creds, "updatePlaylist", [("playlistId", existing["id"])]
                  + [("songIdToAdd", x) for x in new[i:i + 50]])
        added = len(new)
    else:
        call_as(creds, "createPlaylist", [("name", name)] + [("songId", x) for x in ids])
        added = len(ids)
    if missing:
        log.warning("Navidrome-Playlist %s: %d Songs nicht gefunden: %s", name, len(missing),
                    ", ".join(r.get("title") or "?" for r in missing[:10]))
    log.info("Navidrome-Playlist %s: %d Songs hinzugefügt", name, added)
    return {"added": added, "missing": len(missing), "updated": bool(existing)}
