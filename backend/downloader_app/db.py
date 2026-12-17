"""SQLite-Zugriff: Bibliothek, Sitzungen und gemerkte Daten von Deezer und Co."""
import sqlite3
import threading
from contextlib import contextmanager

from . import config

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id     TEXT NOT NULL,   -- Deezer-ID des Titels
    title        TEXT NOT NULL,
    artist       TEXT NOT NULL,
    album        TEXT,
    cover_url    TEXT,
    duration_ms  INTEGER,
    source       TEXT,            -- z. B. "playlist:Name" oder "album:Name"
    status       TEXT NOT NULL,   -- queued | downloading | done | error
    error        TEXT,
    file_path    TEXT,
    youtube_id   TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    finished_at  TEXT,
    genre        TEXT,            -- "Hip-Hop/Rap; Pop Rap"; NULL = Genre-Suche steht noch aus, "" = nichts gefunden
    album_id     TEXT,            -- Deezer-ID des Albums
    username     TEXT,            -- wer den Download gestartet hat
    source_id    TEXT             -- Deezer-ID zu source; NULL bei einzelnen Songs und älteren Einträgen
);
CREATE INDEX IF NOT EXISTS idx_downloads_track ON downloads(track_id);
CREATE TABLE IF NOT EXISTS sessions (
    id          TEXT PRIMARY KEY,   -- zufällige Session-ID (Cookie)
    username    TEXT NOT NULL,      -- Navidrome-Benutzer
    is_admin    INTEGER NOT NULL,
    nd_token    TEXT NOT NULL,      -- Subsonic-Token md5(Passwort + Salt), nicht das Passwort
    nd_salt     TEXT NOT NULL,
    expires_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS album_dates (
    album_id    TEXT PRIMARY KEY,   -- Deezer-Album-ID
    original    TEXT NOT NULL,      -- ursprüngliches Erscheinungsdatum (JJJJ-MM-TT), leer = unbekannt
    fetched_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE TABLE IF NOT EXISTS artist_genres (
    artist      TEXT PRIMARY KEY,   -- normalisierter Künstlername
    genres      TEXT NOT NULL,      -- durch ";" getrennt, leer = nichts gefunden
    fetched_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""


def get_album_dates(album_ids: list[str]) -> dict[str, str]:
    """Gemerkte ursprüngliche Erscheinungsdaten (auch leere = schon nachgeschaut, nichts gefunden)."""
    if not album_ids:
        return {}
    with connect() as conn:
        q = ",".join("?" * len(album_ids))
        return {r[0]: r[1] for r in conn.execute(
            f"SELECT album_id, original FROM album_dates WHERE album_id IN ({q})", album_ids)}


def set_album_date(album_id: str, original: str):
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO album_dates (album_id, original) VALUES (?, ?)",
                     (album_id, original))


@contextmanager
def connect():
    with _lock:
        conn = sqlite3.connect(config.settings.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def init_db():
    path = config.settings.db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    # Nur der Besitzer darf die Datenbank lesen: Mit Token und Salt darin könnte man sich
    # bei Navidrome anmelden. chmod zusätzlich, weil touch eine vorhandene Datei nicht ändert.
    path.touch(mode=0o600)
    path.chmod(0o600)
    with connect() as conn:
        conn.executescript(SCHEMA)
        # CREATE TABLE IF NOT EXISTS ändert eine vorhandene Tabelle nicht: neue Spalten nachrüsten
        if "source_id" not in {r["name"] for r in conn.execute("PRAGMA table_info(downloads)")}:
            conn.execute("ALTER TABLE downloads ADD COLUMN source_id TEXT")
        # Downloads, die beim letzten Beenden noch liefen, gelten als abgebrochen.
        conn.execute(
            "UPDATE downloads SET status='error', error='Abgebrochen (Server neu gestartet)' "
            "WHERE status IN ('queued','downloading')"
        )


# ---------- Anmeldung ----------

def create_session(sid: str, username: str, is_admin: bool, token: str, salt: str, days: int):
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < datetime('now')")
        conn.execute(
            "INSERT INTO sessions(id, username, is_admin, nd_token, nd_salt, expires_at) "
            "VALUES(?, ?, ?, ?, ?, datetime('now', ?))",
            (sid, username, int(is_admin), token, salt, f"+{days} days"))


def get_session(sid: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id=? AND expires_at >= datetime('now')",
                           (sid,)).fetchone()
    if not row:
        return None
    return {**dict(row), "is_admin": bool(row["is_admin"])}


def latest_admin_session() -> dict | None:
    """Die jüngste noch gültige Anmeldung eines Admins."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE is_admin=1 AND expires_at >= datetime('now') "
                           "ORDER BY expires_at DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def delete_session(sid: str):
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE id=?", (sid,))


# ---------- Downloads ----------

def add_download(track: dict, source: str | None, username: str | None = None,
                 source_id: str | None = None) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO downloads(track_id, title, artist, album, album_id, cover_url, duration_ms, "
            "source, username, source_id, status) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued')",
            (
                track["id"], track["title"], ", ".join(track["artists"]), track.get("album"),
                track.get("album_id"), track.get("cover"), track.get("duration_ms"), source, username,
                source_id,
            ),
        )
        return cur.lastrowid


def album_counts() -> dict:
    """Wie viele Titel je Album schon fertig geladen sind – für den ✓-Hinweis bei Alben.
    "ids": nach Album-ID (genau).
    "names": nach "albumname|erster künstler" (klein), damit auch ältere Downloads zählen."""
    with connect() as conn:
        ids = {r[0]: r[1] for r in conn.execute(
            "SELECT album_id, COUNT(DISTINCT track_id) FROM downloads "
            "WHERE status='done' AND album_id IS NOT NULL GROUP BY album_id")}
        rows = conn.execute(
            "SELECT album, artist, file_path, track_id FROM downloads "
            "WHERE status='done' AND album IS NOT NULL").fetchall()
    names: dict[str, set] = {}
    for album, artist, path, sid in rows:
        for name in artist.split(", "):  # Features: Titel zählt für jeden beteiligten Künstler
            names.setdefault(f"{album.lower()}|{name.lower()}", set()).add(path or sid)
    return {"ids": ids, "names": {k: len(v) for k, v in names.items()}}


def update_download(download_id: int, **fields):
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE downloads SET {cols} WHERE id=?", (*fields.values(), download_id))


def list_downloads() -> list[dict]:
    """Alle Einträge, neueste zuerst. Bewusst ohne Obergrenze: Die Oberfläche erkennt
    daran, welche Songs schon da sind."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM downloads ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def get_download(download_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM downloads WHERE id=?", (download_id,)).fetchone()
    return dict(row) if row else None


def find_done(track_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM downloads WHERE track_id=? AND status='done' ORDER BY id DESC LIMIT 1",
            (track_id,),
        ).fetchone()
    return dict(row) if row else None


def done_in_album(album_id: str) -> list[dict]:
    """Fertige Downloads eines Albums (je Datei einmal)."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM downloads WHERE album_id=? AND status='done' AND file_path IS NOT NULL "
            "GROUP BY file_path", (album_id,)).fetchall()
    return [dict(r) for r in rows]


def find_active(track_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM downloads WHERE track_id=? AND status IN ('queued','downloading') LIMIT 1",
            (track_id,),
        ).fetchone()
    return dict(row) if row else None


def delete_download(download_id: int):
    with connect() as conn:
        conn.execute("DELETE FROM downloads WHERE id=?", (download_id,))


def get_artist_genres(artist: str) -> list[str] | None:
    """Zwischengespeicherte Künstler-Genres (None = noch nie abgefragt). Einträge gelten 90 Tage."""
    with connect() as conn:
        row = conn.execute(
            "SELECT genres FROM artist_genres WHERE artist=? AND fetched_at > datetime('now', 'localtime', '-90 days')",
            (artist,),
        ).fetchone()
    if row is None:
        return None
    return [g for g in row["genres"].split(";") if g]


def save_artist_genres(artist: str, genres: list[str]):
    with connect() as conn:
        conn.execute(
            "INSERT INTO artist_genres(artist, genres) VALUES(?, ?) "
            "ON CONFLICT(artist) DO UPDATE SET genres=excluded.genres, fetched_at=datetime('now', 'localtime')",
            (artist, ";".join(genres)),
        )


def delete_by_file(file_path: str):
    """Alle Einträge entfernen, die auf diese Datei zeigen (z. B. mehrfach geladene Songs)."""
    with connect() as conn:
        conn.execute("DELETE FROM downloads WHERE file_path=? AND status NOT IN ('queued','downloading')",
                     (file_path,))


def clear_finished():
    with connect() as conn:
        conn.execute("DELETE FROM downloads WHERE status='error'")
