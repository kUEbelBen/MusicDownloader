"""Einstellungen aus der Umgebung und die Rechte der Datenbankdatei."""
from pathlib import Path

import pytest

from downloader_app import config, db


def test_defaults_fit_the_container(monkeypatch):
    for name in ("DATA", "MUSIC_DIR", "NAVIDROME_URL", "FRONTEND", "TRACK_TEMPLATE", "YOUTUBE_COOKIES"):
        monkeypatch.delenv(f"DOWNLOADER_{name}", raising=False)
    s = config.load_settings()
    assert (s.data_dir, s.music_dir) == (Path("/data"), Path("/music"))
    assert s.navidrome_url == "http://navidrome:4533"
    assert s.frontend_dir is None and s.youtube_cookies is None
    assert s.track_template == config.TRACK_TEMPLATE


def test_relative_folders_become_absolute(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DOWNLOADER_MUSIC_DIR", "../musik")
    assert config.load_settings().music_dir == tmp_path.parent / "musik"


@pytest.mark.parametrize("value", ["{album}", "{titel} {title}", "{title", "{} {title}"])
def test_bad_template_stops_the_start(monkeypatch, value):
    monkeypatch.setenv("DOWNLOADER_TRACK_TEMPLATE", value)
    with pytest.raises(ValueError, match="DOWNLOADER_TRACK_TEMPLATE"):
        config.load_settings()


def test_template_and_cookies(monkeypatch):
    monkeypatch.setenv("DOWNLOADER_TRACK_TEMPLATE", "{artist}/{title}")
    monkeypatch.setenv("DOWNLOADER_YOUTUBE_COOKIES", "/data/cookies.txt")
    s = config.load_settings()
    assert (s.track_template, s.youtube_cookies) == ("{artist}/{title}", Path("/data/cookies.txt"))


def test_only_owner_can_read_database(settings):
    settings.db_path.chmod(0o644)  # so liegt die alte Datenbank heute da
    db.init_db()
    assert settings.db_path.stat().st_mode & 0o777 == 0o600


def test_interrupted_downloads_become_errors():
    from .conftest import make_track

    download_id = db.add_download(make_track(), None)
    db.init_db()  # Neustart
    assert db.get_download(download_id)["status"] == "error"
