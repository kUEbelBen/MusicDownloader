"""Probehören: 30-s-Vorschau von Deezer oder der ganze Song von YouTube Music.

Der ganze Song wird in niedriger Qualität (~48 kbit/s AAC) in den Datenordner (listen/) geladen – ohne Tags,
ohne Ordner, ohne Datenbank-Eintrag – und nach einer Weile wieder gelöscht. Es ist derselbe
YouTube-Treffer, den ein richtiger Download nehmen würde.
"""
import logging
import threading
import time
from pathlib import Path

import yt_dlp

from . import config, downloader
from .catalog import catalog

log = logging.getLogger("listen")
KEEP_SECONDS = 2 * 3600
KEEP_FILES = 40
# 139 = AAC ~48 kbit/s: halb so groß wie die normale Qualität, deutlich schneller geladen
FORMAT = "139/worstaudio[ext=m4a]/bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]"

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()
_info: dict[str, dict] = {}  # track_id -> {"youtube_id", "youtube_title"}


def preview_url(track_id: str) -> str | None:
    """Frische Vorschau-Adresse – Deezer signiert sie nur für ~15 Minuten."""
    return catalog.preview_url(catalog._get(f"/track/{track_id}", fresh=True), fresh=True)


def audio_path(track_id: str) -> Path:
    return config.settings.listen_dir / f"{track_id}.m4a"


def _cleanup():
    files = sorted(config.settings.listen_dir.glob("*"), key=lambda f: f.stat().st_mtime, reverse=True)
    now = time.time()
    for i, f in enumerate(files):
        if i >= KEEP_FILES or now - f.stat().st_mtime > KEEP_SECONDS:
            f.unlink(missing_ok=True)
            _info.pop(f.stem, None)


def prepare(track_id: str) -> dict:
    """Lädt den ganzen Song (falls noch nicht da) und sagt, welches YouTube-Video es ist."""
    with _locks_guard:
        lock = _locks.setdefault(track_id, threading.Lock())
    with lock:  # zweimal schnell geklickt: nur einmal laden
        target = audio_path(track_id)
        if target.exists() and track_id in _info:
            target.touch()
            return _info[track_id]
        folder = config.settings.listen_dir
        folder.mkdir(parents=True, exist_ok=True)
        _cleanup()
        track = catalog.track(track_id)
        candidates = downloader.find_on_youtube(track)
        if not candidates:
            raise RuntimeError("Kein passender Titel auf YouTube Music gefunden")
        opts = {
            "format": FORMAT,
            "outtmpl": str(folder / f"{track_id}.part-%(id)s.%(ext)s"),
            "quiet": True, "no_warnings": True, "noprogress": True, "overwrites": True,
            "js_runtimes": downloader._JS_RUNTIMES, "retries": 3,
        }
        cookies = downloader._cookie_file()
        if cookies:
            opts["cookiefile"] = cookies
        last = None
        # Jeden Treffer zweimal: YouTube antwortet gelegentlich grundlos mit 403. Ist der beste
        # gesperrt oder altersbeschränkt, kommt danach der nächste dran.
        for video_id in (v for v in candidates for _ in range(2)):
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(f"https://music.youtube.com/watch?v={video_id}")
                done = Path(info["requested_downloads"][0]["filepath"])
                done.replace(target)
                _info[track_id] = {"youtube_id": video_id, "youtube_title": info.get("title"),
                                   "youtube_artist": info.get("artist") or info.get("uploader")}
                return _info[track_id]
            except yt_dlp.utils.DownloadError as e:
                log.info("Probehören: %s ging nicht: %s", video_id, e)
                last = e
            finally:
                for f in folder.glob(f"{track_id}.part-*"):
                    f.unlink(missing_ok=True)
        msg = str(last or "")
        if "confirm your age" in msg or "age-restricted" in msg.lower():
            raise RuntimeError("Bei YouTube altersbeschränkt – zum Anhören werden YouTube-Cookies gebraucht")
        raise RuntimeError("YouTube hat den Song nicht geliefert")
