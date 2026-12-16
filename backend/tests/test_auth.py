"""Anmeldung, Sitzungen und Admin-Schutz."""
import logging

import httpx
import pytest

from downloader_app import auth, db, navidrome
from downloader_app.app import app

from .conftest import SALT, TOKEN

LOGIN = {"user": "Ben", "token": TOKEN, "salt": SALT}


def test_login_creates_session(anonymous, fake_navidrome):
    fake_navidrome["getUser"] = {"user": {"username": "Ben", "adminRole": True}}
    response = anonymous.post("/api/auth/login", json=LOGIN)
    assert response.json() == {"username": "Ben", "is_admin": True}
    assert "httponly" in response.headers["set-cookie"].lower()
    assert anonymous.get("/api/auth/me").json()["username"] == "Ben"


def test_wrong_password(anonymous, fake_navidrome):
    fake_navidrome["getUser"] = navidrome.NavidromeError("Navidrome: Benutzername oder Passwort falsch")
    response = anonymous.post("/api/auth/login", json=LOGIN)
    assert response.status_code == 401
    assert "falsch" in response.json()["detail"]
    assert "set-cookie" not in response.headers


def test_navidrome_down_is_not_a_wrong_password(anonymous, fake_navidrome):
    fake_navidrome["getUser"] = navidrome.NavidromeUnavailable("Navidrome nicht erreichbar")
    assert anonymous.post("/api/auth/login", json=LOGIN).status_code == 502


def test_plain_password_is_rejected(anonymous):
    """Schickt jemand aus Versehen das Passwort statt des Tokens, wird es abgelehnt."""
    assert anonymous.post("/api/auth/login", json={**LOGIN, "token": "geheim"}).status_code == 422


def test_logout_ends_session(user):
    assert user.get("/api/auth/me").status_code == 200
    session = user.cookies[auth.COOKIE]
    user.post("/api/auth/logout")
    assert db.get_session(session) is None


def test_expired_session(anonymous):
    db.create_session("alt", "Ben", True, TOKEN, SALT, days=1)
    with db.connect() as conn:
        conn.execute("UPDATE sessions SET expires_at = datetime('now', '-1 minute')")
    anonymous.cookies.set(auth.COOKIE, "alt")
    assert anonymous.get("/api/auth/me").status_code == 401
    assert anonymous.get("/api/downloads").status_code == 401


def test_every_other_address_needs_login(anonymous):
    """Geht die Liste aller Adressen durch, findet also auch künftige ohne Schutz."""
    public = {"/api/health", "/api/auth/login", "/api/auth/logout", "/api/auth/me"}
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in public:
            continue
        url = path.replace("{item_id}", "1").replace("{track_id}", "1").replace("{download_id}", "1")
        for method in methods:
            assert anonymous.request(method, url).status_code == 401, f"{method} {path}"
            checked += 1
    assert checked > 15


@pytest.mark.parametrize(("method", "path"), [
    ("DELETE", "/api/downloads/1"),
    ("DELETE", "/api/downloads"),
])
def test_admin_only(user, method, path):
    assert user.request(method, path, json={}).status_code == 403


def test_token_and_salt_never_leave_the_server(admin):
    """Sie reichen für Navidrome zum Anmelden."""
    texts = [admin.get(path).text for path in ("/api/auth/me", "/api/downloads")]
    for text in texts:
        assert TOKEN not in text and SALT not in text


@pytest.mark.parametrize("status", [None, 404])
def test_navidrome_errors_do_not_leak_the_token(monkeypatch, caplog, status):
    """httpx nennt in seinen Fehlertexten die ganze Adresse, samt Token und Salt."""
    def get(url, params, timeout):
        request = httpx.Request("GET", url, params=params)
        if status is None:
            raise httpx.ConnectError(f"keine Verbindung zu {request.url}", request=request)
        return httpx.Response(status, request=request)

    monkeypatch.setattr(navidrome.httpx, "get", get)
    creds = {"navidrome_user": "Ben", "navidrome_token": TOKEN, "navidrome_salt": SALT}
    with caplog.at_level(logging.DEBUG), pytest.raises(navidrome.NavidromeUnavailable) as error:
        try:
            navidrome.call_as(creds, "ping")
        except navidrome.NavidromeError:
            logging.getLogger("test").exception("Playlist fehlgeschlagen")
            raise
    assert TOKEN not in str(error.value)
    assert TOKEN not in caplog.text


def test_httpx_does_not_log_addresses():
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
