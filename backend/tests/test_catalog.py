"""Katalog: Angaben, die Deezer in Listen weglässt oder veraltet nennt."""
import pytest

from downloader_app.catalog import CatalogError, Deezer


@pytest.fixture
def deezer(monkeypatch):
    """Deezer ohne Internet: antwortet aus `answers`, alles andere gibt es nicht."""
    answers: dict[str, dict] = {}

    def get(self, path, params=None, fresh=False, keep=True):
        if path not in answers:
            raise CatalogError("Bei Deezer nicht gefunden", 404)
        return answers[path]

    monkeypatch.setattr(Deezer, "_get", get)
    return Deezer(), answers


def track(readable: bool) -> dict:
    return {"id": 1, "title": "DNA", "readable": readable, "artist": {"id": 7, "name": "Huebi"},
            "album": {"id": 2, "title": "Zukunft", "cover_xl": "alt.jpg"}}


def test_withdrawn_track_gets_the_current_cover(deezer):
    catalog, answers = deezer
    answers["/track/1"] = track(readable=False)
    answers["/album/2"] = {"id": 2, "cover_xl": "neu.jpg"}
    assert catalog.track_artists(["1"])["1"]["cover"] == "neu.jpg"


def test_album_gone_keeps_the_rest(deezer):
    catalog, answers = deezer
    answers["/track/1"] = track(readable=False)
    assert catalog.track_artists(["1"]) == {}


def test_normal_track_needs_no_extra_request(deezer):
    catalog, answers = deezer
    answers["/track/1"] = track(readable=True)
    answers["/album/2"] = {"id": 2, "cover_xl": "neu.jpg"}
    assert catalog.track_artists(["1"]) == {}


def test_withdrawn_track_uses_the_preview_of_the_new_release(deezer):
    catalog, answers = deezer
    answers["/track/1"] = {**track(readable=False), "preview": "", "isrc": "DE1"}
    assert catalog.track_artists(["1"]) == {}  # keine neue Ausgabe
    answers["/track/isrc:DE1"] = {"id": 9, "preview": "neu.mp3"}
    assert catalog.track_artists(["1"])["1"]["preview"] is True
    assert catalog.preview_url(answers["/track/1"]) == "neu.mp3"


def test_own_preview_comes_first(deezer):
    catalog, answers = deezer
    answers["/track/isrc:DE1"] = {"id": 9, "preview": "neu.mp3"}
    assert catalog.preview_url({"preview": "eigene.mp3", "isrc": "DE1"}) == "eigene.mp3"


def test_track_of_a_deleted_album_can_still_be_loaded(deezer):
    catalog, answers = deezer
    answers["/track/1"] = track(readable=False)
    result = catalog.track("1")
    assert (result["title"], result["album"], result["album_artist"]) == ("DNA", "Zukunft", "Huebi")


def test_other_album_errors_are_passed_on(deezer, monkeypatch):
    """Bei Überlastung lieber später nochmal, statt einen Song mit fehlenden Angaben zu laden."""
    catalog, _ = deezer

    def get(self, path, params=None, fresh=False):
        if path.startswith("/album/"):
            raise CatalogError("überlastet", 429)
        return track(readable=True)

    monkeypatch.setattr(Deezer, "_get", get)
    with pytest.raises(CatalogError) as error:
        catalog.track("1")
    assert error.value.status == 429


def test_playlist_tracks_lists_every_song_once(deezer):
    catalog, answers = deezer
    answers["/playlist/5/tracks"] = {"data": [track(readable=True), {"id": 2}, track(readable=True)]}
    found = catalog.playlist_tracks(["5", "6"])
    assert list(found) == ["5"]  # 6 gibt es nicht
    assert [t["id"] for t in found["5"]] == ["1", "2"]
    assert found["5"][0] == {"id": "1", "title": "DNA", "album": "Zukunft", "artists": ["Huebi"],
                              "duration_ms": None}
