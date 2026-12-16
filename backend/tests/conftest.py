"""Gemeinsame Test-Bausteine.

pytest liest conftest.py automatisch. Alles, was hier mit @pytest.fixture markiert ist,
kann jeder Test einfach als Parameter verlangen.

Zwei Dinge gelten für JEDEN Test (autouse): Datenbank und Musikordner sind frische, leere
Wegwerf-Ordner, und jede Verbindung ins Netz schlägt sofort fehl. So kann kein Test echte
Songs löschen oder echte Playlists ändern.
"""
import socket
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from downloader_app import auth, config, db, downloader, navidrome
from downloader_app.app import app

TOKEN = "0123456789abcdef0123456789abcdef"
SALT = "a1b2c3d4e5f6"


@pytest.fixture(autouse=True)
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> config.Settings:
    """Eigene Ordner für diesen Test. tmp_path ist eingebaut: ein leerer Ordner pro Test."""
    test_settings = config.Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.test",
    )
    test_settings.music_dir.mkdir()
    monkeypatch.setattr(config, "settings", test_settings)
    db.init_db()
    return test_settings


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*args, **kwargs):
        raise AssertionError("Ein Test wollte ins Netz")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)


@pytest.fixture(autouse=True)
def no_background(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Downloads nur in die Warteschlange legen, nie wirklich starten.
    Gibt die IDs der Einträge zurück, die gestartet worden wären."""
    started: list[int] = []

    class Waiting:
        def cancel(self) -> bool:
            return True

    def submit(fn, download_id, *args):
        started.append(download_id)
        return Waiting()

    monkeypatch.setattr(downloader._executor, "submit", submit)
    monkeypatch.setattr(downloader, "wait", lambda futures: None)
    monkeypatch.setattr(downloader, "_wait_for_rows", lambda row_ids: None)
    return started


@pytest.fixture
def anonymous() -> TestClient:
    """Ein Browser ohne Anmeldung."""
    return TestClient(app)


@pytest.fixture
def login_as() -> Callable[..., TestClient]:
    """Ein angemeldeter Browser. Die Sitzung wird direkt in die Datenbank geschrieben."""

    def make(name: str, *, admin: bool) -> TestClient:
        db.create_session(f"sitzung-{name}", name, admin, TOKEN, SALT, days=1)
        return TestClient(app, cookies={auth.COOKIE: f"sitzung-{name}"})

    return make


@pytest.fixture
def admin(login_as: Callable[..., TestClient]) -> TestClient:
    return login_as("Ben", admin=True)


@pytest.fixture
def user(login_as: Callable[..., TestClient]) -> TestClient:
    return login_as("Mia", admin=False)


@pytest.fixture
def fake_navidrome(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Ersetzt Navidrome: answers[endpoint] ist die Antwort oder eine Ausnahme."""
    answers: dict = {}

    def call(creds, endpoint, params=None, timeout=30):
        answer = answers[endpoint]
        if isinstance(answer, Exception):
            raise answer
        answers.setdefault("calls", []).append((endpoint, creds, params))
        return answer

    monkeypatch.setattr(navidrome, "call_as", call)
    return answers


def make_track(track_id: str = "1", **changes) -> dict:
    """Ein Titel, wie catalog.track ihn liefert."""
    return {
        "type": "track", "id": track_id, "title": "DNA", "artists": ["Huebi"], "artist_ids": ["7"],
        "album": "Zukunft", "album_id": "70", "album_type": "album", "album_artist": "Huebi",
        "album_artists": ["Huebi"], "cover": None, "duration_ms": 180_000, "track_number": 3,
        "disc_number": 1, "total_tracks": 12, "year": "2026", "isrc": None, "explicit": False,
        "url": None, "preview": True, "partial": False, **changes,
    }


def add_done(path: Path | str, track_id: str = "1", **changes) -> int:
    """Ein fertiger Eintrag in der Bibliothek."""
    download_id = db.add_download(make_track(track_id, **changes), None, "Ben")
    db.update_download(download_id, status="done", file_path=str(path), genre="")
    return download_id
