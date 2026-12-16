"""Dateipfade und Löschen: Hier geht es um echte Musik, deshalb besonders genau."""
from dataclasses import replace

import pytest

from downloader_app import config, db, downloader

from .conftest import add_done, make_track


def path_for(track: dict, playlist: str | None = None) -> str:
    """Pfad relativ zum Musikordner."""
    return str(downloader.build_path(track, playlist).relative_to(config.settings.music_dir))


def test_default_template():
    assert path_for(make_track()) == "Huebi/Zukunft/03 - DNA.m4a"


def test_second_disc_gets_its_number():
    """Sonst überschreiben sich gleichnamige Titel zweier CDs."""
    assert path_for(make_track(disc_number=2)) == "Huebi/Zukunft/2-03 - DNA.m4a"


def test_dot_in_title_is_kept():
    assert path_for(make_track(title="Mr. Brightside")).endswith("03 - Mr. Brightside.m4a")


def test_placeholders(settings, monkeypatch):
    template = "{playlist}/{genre}/{year}/{title}"
    monkeypatch.setattr(config, "settings", replace(settings, track_template=template))
    track = make_track(genres=["Rap"])
    assert path_for(track, "Mix") == "Mix/Rap/2026/DNA.m4a"


@pytest.mark.parametrize("name", ["../../etc/passwd", "..", "/etc", "a/b\\c"])
def test_names_cannot_leave_the_music_folder(name):
    path = path_for(make_track(title=name, album=name, album_artist=name))
    assert ".." not in path.split("/")
    assert len(path.split("/")) == 3


@pytest.fixture
def song(settings):
    path = settings.music_dir / "Huebi/Zukunft/03 - DNA.m4a"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"audio")
    path.with_suffix(".lrc").write_text("[00:01] Text")
    return path


def test_delete_removes_song_lyrics_and_empty_folders(admin, settings, song):
    download_id = add_done(song)

    response = admin.delete(f"/api/downloads/{download_id}?delete_file=true")

    assert response.json() == {"cancelled": False, "files": 2, "folders": 2}
    assert settings.music_dir.is_dir() and not (settings.music_dir / "Huebi").exists()
    assert db.list_downloads() == []


def test_delete_keeps_neighbours(admin, song):
    neighbour = song.with_name("04 - Nachbar.m4a")
    neighbour.write_bytes(b"audio")
    admin.delete(f"/api/downloads/{add_done(song)}?delete_file=true")
    assert neighbour.exists() and not song.exists()


def test_without_delete_file_the_song_stays(admin, song):
    admin.delete(f"/api/downloads/{add_done(song)}")
    assert song.exists()


@pytest.mark.parametrize("where", ["outside", "dotdot", "symlink", "folder"])
def test_delete_only_inside_music_folder(admin, settings, tmp_path, where):
    outside = tmp_path / "wichtig.m4a"
    outside.write_bytes(b"nicht loeschen")
    if where == "outside":
        path = outside
    elif where == "dotdot":
        path = settings.music_dir / ".." / "wichtig.m4a"
    elif where == "symlink":
        path = settings.music_dir / "link.m4a"
        path.symlink_to(outside)
    else:
        path = settings.music_dir
    download_id = add_done(path)

    response = admin.delete(f"/api/downloads/{download_id}?delete_file=true")

    assert response.status_code == 400
    assert outside.exists() and settings.music_dir.is_dir()
    assert db.get_download(download_id)  # der Eintrag bleibt auch
