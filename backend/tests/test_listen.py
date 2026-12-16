"""Probehören: der ganze Song von YouTube, ohne YouTube."""
import pytest
import yt_dlp

from downloader_app import downloader, listen
from downloader_app.catalog import catalog


@pytest.fixture
def youtube(monkeypatch, settings):
    """Nachgestelltes yt-dlp. fails: So viele Versuche scheitern, bevor einer klappt."""
    state = {"fails": 0, "tried": []}

    class FakeYdl:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def extract_info(self, url):
            video_id = url.split("=")[-1]
            state["tried"].append(video_id)
            if len(state["tried"]) <= state["fails"]:
                raise yt_dlp.utils.DownloadError("HTTP Error 403: Forbidden")
            path = settings.listen_dir / f"1.part-{video_id}.m4a"
            path.write_bytes(b"audio")
            return {"title": "Song", "requested_downloads": [{"filepath": str(path)}]}

    monkeypatch.setattr(listen.yt_dlp, "YoutubeDL", FakeYdl)
    monkeypatch.setattr(catalog, "track", lambda track_id: {"id": track_id})
    monkeypatch.setattr(downloader, "find_on_youtube", lambda track: ["a", "b"])
    monkeypatch.setattr(listen, "_info", {})
    return state


@pytest.mark.parametrize(("fails", "tried"), [(0, ["a"]), (1, ["a", "a"]), (2, ["a", "a", "b"])])
def test_tries_again_before_taking_the_next_hit(user, settings, youtube, fails, tried):
    youtube["fails"] = fails
    response = user.post("/api/listen/1/prepare")
    assert response.status_code == 200 and response.json()["youtube_id"] == tried[-1]
    assert youtube["tried"] == tried
    assert [f.name for f in settings.listen_dir.iterdir()] == ["1.m4a"]


def test_gives_up_with_a_readable_message(user, settings, youtube):
    youtube["fails"] = 9
    response = user.post("/api/listen/1/prepare")
    assert response.status_code == 502
    assert response.json()["detail"] == "YouTube hat den Song nicht geliefert"
