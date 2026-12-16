"""Anmeldung mit dem Navidrome-Konto.

Der Browser schickt nie das Passwort, sondern nur Benutzer, Token und Salt
(Token = md5(Passwort + Salt)). Navidrome prüft sie und sagt, ob das Konto Admin ist.

Token und Salt werden zur Sitzung gespeichert: Damit legt der Downloader Playlists
später im Namen dieses Benutzers an. Über die API kommen sie nie wieder heraus.
"""
import secrets

from . import db, navidrome

# Anderer Name als im alten Downloader ("md_session"): Cookies gelten je Rechner, nicht je
# Port. Mit demselben Namen würden sich beide gegenseitig abmelden, solange sie parallel laufen.
COOKIE = "downloader_session"
SESSION_DAYS = 30


def login(username: str, token: str, salt: str) -> tuple[str, dict]:
    """Prüft die Zugangsdaten bei Navidrome. Gibt (Sitzungs-ID, Benutzer) zurück."""
    creds = {"navidrome_user": username, "navidrome_token": token, "navidrome_salt": salt}
    data = navidrome.call_as(creds, "getUser", [("username", username)], timeout=10)
    info = data.get("user") or {}
    user = {"username": info.get("username") or username, "is_admin": bool(info.get("adminRole"))}
    # Zufällig und lang: Die ID lässt sich nicht erraten und braucht deshalb keine Unterschrift
    sid = secrets.token_urlsafe(32)
    db.create_session(sid, user["username"], user["is_admin"], token, salt, SESSION_DAYS)
    return sid, user


def current(sid: str | None) -> dict | None:
    """Benutzer zur Sitzung – oder None, wenn nicht (mehr) angemeldet."""
    return db.get_session(sid) if sid else None


def logout(sid: str | None):
    if sid:
        db.delete_session(sid)


def navidrome_creds(user: dict | None) -> dict | None:
    """Zugang, mit dem Playlists für diesen Benutzer angelegt werden (None = nicht angemeldet)."""
    if not user or not user.get("username") or not user.get("nd_token"):
        return None
    return {"navidrome_user": user["username"], "navidrome_token": user["nd_token"],
            "navidrome_salt": user["nd_salt"]}


def scan_creds(user: dict) -> dict | None:
    """Zugang, mit dem Navidrome neue Songs einliest. Das darf dort nur ein Admin. Lädt jemand
    anderes, springt deshalb die jüngste Admin-Anmeldung ein. None, wenn es gerade keine gibt."""
    return navidrome_creds(user if user["is_admin"] else db.latest_admin_session())
