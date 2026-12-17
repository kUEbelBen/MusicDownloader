"""Downloads starten, abbrechen, Bibliothek und Playlists."""
import pytest

from downloader_app import auth, db, downloader, navidrome
from downloader_app.catalog import CatalogError, catalog

from .conftest import SALT, TOKEN, add_done, make_track


@pytest.fixture
def album(monkeypatch):
    tracks = [make_track(str(i), title=f"Song {i}") for i in (1, 2, 3)]
    monkeypatch.setattr(catalog, "resolve", lambda kind, item_id: {"title": "Zukunft", "tracks": tracks})
    return tracks


def test_album_download_skips_existing_songs(user, album, no_background):
    add_done("/egal.m4a", "2")
    response = user.post("/api/download", json={"type": "album", "id": "70"})
    assert response.json() == {"queued": 2, "skipped": 1, "title": "Zukunft", "add_to": None, "type": "album"}
    assert len(no_background) == 2
    newest = db.list_downloads()[0]
    assert (newest["username"], newest["source"]) == ("Mia", "album:Zukunft")


def test_remembers_which_playlist(user, album, monkeypatch):
    """Viele Playlists heißen gleich, unterscheiden kann man sie nur an der Deezer-ID."""
    user.post("/api/download", json={"type": "playlist", "id": "5"})
    first = user.get("/api/downloads").json()["items"][0]
    assert (first["source"], first["source_id"]) == ("playlist:Zukunft", "5")
    # Auch nach "Nochmal versuchen"
    monkeypatch.setattr(catalog, "track", make_track)
    user.post(f"/api/downloads/{first['id']}/retry")
    assert user.get("/api/downloads").json()["items"][0]["source_id"] == "5"


def test_old_database_gets_the_new_column():
    add_done("/egal.m4a")
    with db.connect() as conn:
        conn.execute("ALTER TABLE downloads DROP COLUMN source_id")
    db.init_db()
    db.init_db()  # beim zweiten Start ist sie schon da
    assert [d["source_id"] for d in db.list_downloads()] == [None]


def test_only_selected_songs(user, album):
    response = user.post("/api/download", json={"type": "album", "id": "70", "ids": ["3"]})
    assert response.json()["queued"] == 1
    assert [d["track_id"] for d in db.list_downloads()] == ["3"]


def test_unknown_selection(user, album):
    assert user.post("/api/download", json={"type": "album", "id": "70", "ids": ["99"]}).status_code == 400


def test_deezer_error_is_passed_on(user, monkeypatch):
    def missing(kind, item_id):
        raise CatalogError("Bei Deezer nicht gefunden", 404)

    monkeypatch.setattr(catalog, "resolve", missing)
    response = user.post("/api/download", json={"type": "track", "id": "1"})
    assert (response.status_code, response.json()["detail"]) == (404, "Bei Deezer nicht gefunden")


def test_playlist_is_created_as_the_user(user, album, fake_navidrome, monkeypatch):
    """Die Playlist gehört dem angemeldeten Benutzer, auch wenn ein Admin das Einlesen übernimmt."""
    calls = []
    monkeypatch.setattr(downloader.navidrome, "sync_playlist",
                        lambda name, rows, creds, scan: calls.append((name, creds)) or {"added": 3, "missing": 0})
    monkeypatch.setattr(downloader.threading, "Thread", _DirectThread)
    user.post("/api/download", json={"type": "album", "id": "70", "add_to": "Mix"})
    assert calls == [("Mix", {"navidrome_user": "Mia", "navidrome_token": TOKEN, "navidrome_salt": SALT})]


@pytest.mark.parametrize(("add_to", "expected"), [(None, "Deezer-Liste"), ("Mix", "Mix")])
def test_chosen_playlist_beats_the_deezer_name(user, album, monkeypatch, add_to, expected):
    """Eine ganze Deezer-Playlist kommt in die ausgesuchte, sonst in eine mit ihrem Namen."""
    names = []
    monkeypatch.setattr(catalog, "resolve", lambda kind, item_id: {"title": "Deezer-Liste", "tracks": album})
    monkeypatch.setattr(downloader.navidrome, "sync_playlist",
                        lambda name, rows, creds, scan: names.append(name) or {"added": 3, "missing": 0})
    monkeypatch.setattr(downloader.threading, "Thread", _DirectThread)
    user.post("/api/download", json={"type": "playlist", "id": "5", "add_to": add_to})
    assert names == [expected]


class _DirectThread:
    """Führt die Arbeit sofort aus statt im Hintergrund."""

    def __init__(self, target, daemon=None):
        self.start = target


def test_cancel_waiting_download(admin, album):
    admin.post("/api/download", json={"type": "album", "id": "70", "ids": ["1"]})
    download_id = db.list_downloads()[0]["id"]
    assert admin.delete(f"/api/downloads/{download_id}").json()["cancelled"] is True
    assert db.list_downloads() == []


def test_library_has_no_limit(user):
    """Früher war bei 500 Schluss, ältere Songs galten als nicht vorhanden."""
    with db.connect() as conn:
        conn.executemany("INSERT INTO downloads(track_id, title, artist, status) VALUES (?, 'x', 'y', 'done')",
                         [(str(i),) for i in range(700)])
    state = user.get("/api/downloads").json()
    assert len(state["items"]) == 700
    assert state["active"] == 0


def test_messages_only_for_their_user(user, admin, monkeypatch):
    monkeypatch.setattr(downloader, "_events", type(downloader._events)(maxlen=50))
    downloader.notify("Playlist fertig", user="Mia")
    assert [e["msg"] for e in user.get("/api/downloads").json()["events"]] == ["Playlist fertig"]
    assert admin.get("/api/downloads").json()["events"] == []


def test_clear_errors_keeps_songs(admin):
    add_done("/egal.m4a", "1")
    db.update_download(db.add_download(make_track("2"), None), status="error")
    admin.delete("/api/downloads")
    assert [d["status"] for d in db.list_downloads()] == ["done"]


def test_own_editable_playlists_only(user, fake_navidrome):
    fake_navidrome["getPlaylists"] = {"playlists": {"playlist": [
        {"id": "1", "name": "zuletzt", "owner": "Mia", "songCount": 4},
        {"id": "2", "name": "Anfang", "owner": "Mia"},
        {"id": "3", "name": "Synchronisiert", "owner": "Mia", "readonly": True},
        {"id": "4", "name": "Fremd", "owner": "Ben"},
    ]}}
    playlists = user.get("/api/navidrome/playlists").json()["playlists"]
    assert [(p["name"], p["songs"]) for p in playlists] == [("Anfang", 0), ("zuletzt", 4)]


def test_playlist_shows_how_many_songs_are_in(user, settings, fake_navidrome):
    song = settings.music_dir / "DNA.m4a"
    song.write_bytes(b"keine echte Audiodatei")
    add_done(song)
    fake_navidrome["getPlaylists"] = {"playlists": {"playlist": [{"id": "1", "name": "Mix", "owner": "Mia"}]}}
    fake_navidrome["getPlaylist"] = {"playlist": {"entry": [{"title": "dna", "album": "Zukunft"}]}}
    result = user.get("/api/navidrome/playlists?type=track&id=1").json()
    assert (result["of"], result["playlists"][0]["contains"]) == (1, 1)


def _creds(name: str) -> dict:
    return {"navidrome_user": name, "navidrome_token": TOKEN, "navidrome_salt": SALT}


def test_navidrome_rescans_as_admin(user, login_as):
    """Neu einlesen darf in Navidrome nur ein Admin. Für Mia springt Bens Anmeldung ein."""
    mia, ben = {"username": "Mia", "is_admin": False}, {"username": "Ben", "is_admin": True}
    for person in (mia, ben):
        person.update(nd_token=TOKEN, nd_salt=SALT)
    assert auth.scan_creds(mia) is None  # kein Admin angemeldet
    login_as("Ben", admin=True)
    assert auth.scan_creds(mia) == _creds("Ben")
    assert auth.scan_creds(ben) == _creds("Ben")
    with db.connect() as conn:
        conn.execute("UPDATE sessions SET expires_at = datetime('now', '-1 day') WHERE username = 'Ben'")
    assert auth.scan_creds(mia) is None  # abgelaufen


def test_only_the_rescan_uses_the_admin(settings, fake_navidrome, monkeypatch):
    """Songs suchen und die Playlist anlegen läuft als Mia, die Playlist gehört also ihr."""
    monkeypatch.setattr(navidrome.time, "sleep", lambda seconds: None)
    song = settings.music_dir / "DNA.m4a"
    song.write_bytes(b"keine echte Audiodatei")
    row = db.get_download(add_done(song))
    fake_navidrome |= {
        "startScan": {}, "getScanStatus": {}, "getPlaylists": {}, "createPlaylist": {},
        "search3": {"searchResult3": {"song": [{"id": "s1", "title": "DNA", "album": "Zukunft"}]}},
    }
    result = navidrome.sync_playlist("Mix", [row], _creds("Mia"), _creds("Ben"))
    assert result == {"added": 1, "missing": 0, "updated": False}
    who = {endpoint: creds["navidrome_user"] for endpoint, creds, _ in fake_navidrome["calls"]}
    assert who == {"startScan": "Ben", "getScanStatus": "Ben", "search3": "Mia",
                   "getPlaylists": "Mia", "createPlaylist": "Mia"}
