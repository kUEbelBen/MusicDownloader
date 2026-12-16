"""Einstellungen des Downloaders.

Alle Einstellungen kommen aus Umgebungsvariablen, in der Weboberfläche gibt es keine.
Beim Entwickeln stehen sie in backend/.env (nicht im Repository), im Container in
docker-compose.yml. Fehlt eine Variable, gilt der Standardwert, und der passt für
den Container.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from string import Formatter

from dotenv import load_dotenv

# Liest backend/.env, falls vorhanden. Schon gesetzte Variablen werden NICHT
# überschrieben, im Container gewinnt also immer docker-compose.yml.
load_dotenv()

MAX_PARALLEL_DOWNLOADS = 4

# Ordner und Dateiname eines Songs. "/" trennt Ordner, ".m4a" kommt von selbst dazu.
TRACK_TEMPLATE = "{album_artist}/{album}/{track} - {title}"
PLACEHOLDERS = {"artist", "album_artist", "album", "title", "track", "disc", "year", "genre", "playlist"}


# frozen=True: Die Einstellungen können nach dem Laden nicht mehr versehentlich
# geändert werden.
@dataclass(frozen=True)
class Settings:
    data_dir: Path  # Datenbank und Hörproben (dauerhaft)
    music_dir: Path  # Navidromes Musikordner, hier landen die Songs
    navidrome_url: str  # für Anmeldung und Playlists
    # Ordner mit der fertig gebauten Seite (frontend/dist). Nur im Container gesetzt,
    # beim Entwickeln liefert Vite die Seite aus.
    frontend_dir: Path | None = None
    track_template: str = TRACK_TEMPLATE
    # cookies.txt eines YouTube-Kontos, nur nötig für Songs mit Altersbeschränkung
    youtube_cookies: Path | None = None

    @property
    def db_path(self) -> Path:
        return self.data_dir / "database.db"

    @property
    def listen_dir(self) -> Path:
        return self.data_dir / "listen"


def _folder(value: str) -> Path:
    """Immer ein vollständiger Pfad: Er landet als file_path in der Datenbank und muss
    auch dann noch stimmen, wenn der Dienst aus einem anderen Ordner startet."""
    return Path(os.path.abspath(Path(value).expanduser()))


def _template(value: str) -> str:
    """Beim Start prüfen: Ein Tippfehler würde sonst erst jeden Download scheitern lassen."""
    try:
        used = {name for _, name, _, _ in Formatter().parse(value) if name is not None}
    except ValueError as e:  # z. B. eine Klammer, die nicht geschlossen wird
        raise ValueError(f"DOWNLOADER_TRACK_TEMPLATE ist ungültig: {e}") from e
    if unknown := used - PLACEHOLDERS:
        raise ValueError(f"DOWNLOADER_TRACK_TEMPLATE: unbekannte Platzhalter {sorted(unknown)}")
    if "title" not in used:
        raise ValueError("DOWNLOADER_TRACK_TEMPLATE muss {title} enthalten")
    return value


def load_settings() -> Settings:
    frontend = os.environ.get("DOWNLOADER_FRONTEND")
    cookies = os.environ.get("DOWNLOADER_YOUTUBE_COOKIES")
    return Settings(
        data_dir=_folder(os.environ.get("DOWNLOADER_DATA", "/data")),
        music_dir=_folder(os.environ.get("DOWNLOADER_MUSIC_DIR", "/music")),
        navidrome_url=os.environ.get("DOWNLOADER_NAVIDROME_URL", "http://navidrome:4533").rstrip("/"),
        frontend_dir=Path(frontend) if frontend else None,
        track_template=_template(os.environ.get("DOWNLOADER_TRACK_TEMPLATE") or TRACK_TEMPLATE),
        youtube_cookies=_folder(cookies) if cookies else None,
    )


# Die anderen Dateien greifen immer über "config.settings" zu, nicht über
# "from .config import settings". So können die Tests den Wert austauschen und
# landen nie in den echten Ordnern.
settings = load_settings()
