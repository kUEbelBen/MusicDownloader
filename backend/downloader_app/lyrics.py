"""Lädt Lyrics von LRCLIB (lrclib.net) und speichert sie zum Song.

- Synchronisierte Lyrics (mit Zeitstempeln) werden bevorzugt, sonst normaler Text.
- Gespeichert wird als .lrc-Datei neben dem Song und zusätzlich eingebettet in die M4A,
  damit Navidrome und andere Player sie finden.

Fehlende Lyrics für schon geladene Songs nachholen:
    python -m downloader_app.lyrics
"""
import logging
import time
from pathlib import Path

import httpx
from mutagen.mp4 import MP4

log = logging.getLogger("lyrics")

API = "https://lrclib.net/api"
HEADERS = {"User-Agent": "MusicDownloader (self-hosted)"}


def _request(path: str, params: dict):
    try:
        r = httpx.get(f"{API}/{path}", params=params, headers=HEADERS, timeout=15)
    except httpx.HTTPError as e:
        log.warning("LRCLIB nicht erreichbar: %s", e)
        return None
    if r.status_code != 200:
        return None
    return r.json()


def fetch(artist: str, title: str, album: str | None, duration_s: float | None) -> str | None:
    """Gibt die Lyrics als Text zurück (LRC-Format, wenn synchronisiert) oder None."""
    params = {"artist_name": artist, "track_name": title}
    if album:
        params["album_name"] = album
    if duration_s:
        params["duration"] = round(duration_s)

    # 1. Exakte Suche (Künstler, Titel, Album, Länge)
    result = _request("get", params)

    # 2. Freie Suche, Treffer mit passender Länge nehmen
    if not result:
        hits = _request("search", {"artist_name": artist, "track_name": title}) or []
        hits = [
            h for h in hits
            if not duration_s or abs((h.get("duration") or 0) - duration_s) <= 3
        ]
        result = next((h for h in hits if h.get("syncedLyrics")), None) or (hits[0] if hits else None)

    if not result or result.get("instrumental"):
        return None

    return result.get("syncedLyrics") or result.get("plainLyrics") or None


def save(audio_path: Path, lyrics: str):
    audio_path.with_suffix(".lrc").write_text(lyrics.strip() + "\n", encoding="utf-8")
    audio = MP4(audio_path)
    audio["\xa9lyr"] = lyrics.strip()
    audio.save()


def download_for(audio_path: Path, track: dict) -> bool:
    """Lyrics für einen gerade geladenen Song holen. Fehler brechen den Download nie ab."""
    try:
        lyrics = fetch(
            track["artists"][0] if track.get("artists") else "",
            track["title"],
            track.get("album"),
            (track.get("duration_ms") or 0) / 1000 or None,
        )
        if lyrics:
            save(audio_path, lyrics)
            return True
    except Exception:  # noqa: BLE001
        log.exception("Lyrics für %s konnten nicht gespeichert werden", audio_path)
    return False


def has_lyrics(audio_path: Path) -> bool:
    if audio_path.with_suffix(".lrc").exists():
        return True
    try:
        return bool(MP4(audio_path).tags.get("\xa9lyr"))
    except Exception:  # noqa: BLE001
        return False


def backfill():
    """Lyrics für alle fertigen Downloads nachladen, die noch keine haben."""
    from . import db

    items = [d for d in db.list_downloads() if d["status"] == "done" and d.get("file_path")]
    found = missing = skipped = 0

    for d in items:
        path = Path(d["file_path"])
        if not path.exists() or has_lyrics(path):
            skipped += 1
            continue

        audio = MP4(path)
        tags = audio.tags or {}
        artist = (tags.get("\xa9ART") or [d.get("artist") or ""])[0].split(",")[0].strip()
        title = (tags.get("\xa9nam") or [d.get("title") or ""])[0]
        album = (tags.get("\xa9alb") or [d.get("album")])[0]

        lyrics = fetch(artist, title, album, audio.info.length)
        if lyrics:
            save(path, lyrics)
            found += 1
            print(f"✓ {artist} - {title}")
        else:
            missing += 1
            print(f"✗ {artist} - {title}")

        time.sleep(0.3)  # LRCLIB nicht überlasten

    print(f"\nFertig: {found} gefunden, {missing} ohne Lyrics, {skipped} übersprungen")


if __name__ == "__main__":
    backfill()
