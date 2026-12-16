"""Zusammenspiel: Lebenszeichen, Cache-Regeln, Frontend neben der API, Suche."""
import pytest
from fastapi.testclient import TestClient

from downloader_app.app import app, serve_frontend
from downloader_app.catalog import catalog

from .conftest import make_track


@pytest.fixture
def with_frontend(tmp_path):
    """Wie im Container: API und gebaute Seite in einer App. Danach wird die Seite wieder
    ausgehängt, damit andere Tests sie nicht sehen."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<h1>Seite</h1>")
    (dist / "assets" / "app-123.js").write_text("1")
    before = list(app.router.routes)
    serve_frontend(app, dist)
    yield TestClient(app)
    app.router.routes[:] = before


def test_health_without_login(anonymous):
    assert anonymous.get("/api/health").json() == {"status": "ok"}


def test_frontend_does_not_hide_the_api(with_frontend):
    assert "Seite" in with_frontend.get("/").text
    assert with_frontend.get("/api/health").json() == {"status": "ok"}
    assert with_frontend.get("/api/downloads").status_code == 401


@pytest.mark.parametrize(("path", "expected"), [
    ("/", "no-cache"),
    ("/assets/app-123.js", "public, max-age=31536000, immutable"),
    ("/assets/weg.js", "no-store"),
    ("/api/health", "private, no-store"),
    ("/api/downloads", "private, no-store"),  # auch die 401
])
def test_cache_rules(with_frontend, path, expected):
    assert with_frontend.get(path).headers["cache-control"] == expected


def test_search_fills_the_matching_list(user, monkeypatch):
    monkeypatch.setattr(catalog, "search", lambda q, kind, limit, offset: [make_track()])
    result = user.get("/api/search?q=dna&type=track").json()
    assert result["track"][0]["title"] == "DNA"
    assert result["album"] == []


@pytest.mark.parametrize("path", ["/api/album/abc", "/api/listen/..%2Fx/audio", "/api/listen/x/prepare"])
def test_ids_are_numbers(user, path):
    method = "POST" if path.endswith("prepare") else "GET"
    assert user.request(method, path).status_code in (404, 422)


def test_preview_redirects(user, monkeypatch):
    monkeypatch.setattr(catalog, "_get", lambda path, fresh: {"preview": "https://cdn.test/1.mp3"})
    response = user.get("/api/listen/1/preview", follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (302, "https://cdn.test/1.mp3")


def test_listen_audio(user, settings):
    assert user.get("/api/listen/5/audio").status_code == 404
    settings.listen_dir.mkdir()
    (settings.listen_dir / "5.m4a").write_bytes(b"0123456789")
    # Teilstücke ("Range") braucht der Browser zum Vor- und Zurückspulen
    response = user.get("/api/listen/5/audio", headers={"Range": "bytes=2-4"})
    assert (response.status_code, response.content) == (206, b"234")
