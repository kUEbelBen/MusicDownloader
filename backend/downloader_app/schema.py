"""Wie die Antworten der API aussehen.

FastAPI prüft jede Antwort gegen diese Modelle und beschreibt sie in
/api/openapi.json. Daraus erzeugt `npm run types` die TypeScript-Typen fürs
Frontend. Was hier nicht steht, verlässt den Server auch nicht.
"""

from typing import Literal

from pydantic import BaseModel

Kind = Literal["track", "album", "playlist", "artist"]
ReleaseType = Literal["album", "single", "ep"]
Status = Literal["queued", "downloading", "done", "error"]


class Ok(BaseModel):
    ok: bool = True


class Health(BaseModel):
    status: Literal["ok"] = "ok"


# ---------- Anmeldung ----------


class UserInfo(BaseModel):
    username: str
    is_admin: bool


# ---------- Suche und Detailansichten (Daten von Deezer) ----------


class Track(BaseModel):
    type: Literal["track"]
    id: str
    title: str
    artists: list[str]
    artist_ids: list[str]
    album: str | None
    album_id: str | None
    album_type: str | None  # so, wie Deezer es nennt
    album_artist: str | None
    album_artists: list[str]
    cover: str | None
    duration_ms: int | None
    track_number: int | None
    disc_number: int | None
    total_tracks: int | None
    year: str | None
    isrc: str | None
    explicit: bool
    url: str | None
    preview: bool  # gibt es eine 30-Sekunden-Hörprobe?
    partial: bool  # Gäste, Tracknummer usw. fehlen noch


class Album(BaseModel):
    type: Literal["album"]
    id: str
    title: str
    subtitle: str  # Künstler, auf Künstlerseiten leer
    artist_name: str | None = None  # nur auf Künstlerseiten, für die "Vorhanden"-Anzeige
    cover: str | None
    year: str
    release_date: str
    total_tracks: int | None
    release_type: ReleaseType | None


class Playlist(BaseModel):
    type: Literal["playlist"]
    id: str
    title: str
    subtitle: str  # von wem sie ist
    cover: str | None
    total_tracks: int | None
    description: str


class Artist(BaseModel):
    type: Literal["artist"]
    id: str
    title: str
    subtitle: str
    cover: str | None


class AlbumDetail(Album):
    genres: list[str]
    tracks: list[Track]


class PlaylistDetail(Playlist):
    tracks: list[Track]


class ArtistDetail(Artist):
    tracks: list[Track]  # beliebte Titel
    albums: list[Album]


class SearchResults(BaseModel):
    """Suche nach einer Art: genau eine der vier Listen ist gefüllt."""

    track: list[Track] = []
    album: list[Album] = []
    playlist: list[Playlist] = []
    artist: list[Artist] = []


class TrackArtists(BaseModel):
    artists: list[str]
    title: str
    cover: str | None = None  # nur, wenn das Bild aus der Liste veraltet sein kann
    preview: bool  # auch true, wenn nur eine andere Ausgabe des Songs eine Hörprobe hat


class PlaylistSong(BaseModel):
    """Gerade genug, um zu erkennen, ob der Song schon da ist."""
    id: str
    title: str
    album: str | None
    artists: list[str]
    duration_ms: int | None


class ResolvedLink(BaseModel):
    type: Kind
    id: str


# ---------- Downloads und Bibliothek ----------


class Download(BaseModel):
    id: int
    track_id: str
    title: str
    artist: str
    album: str | None
    album_id: str | None
    cover_url: str | None
    duration_ms: int | None
    source: str | None  # z. B. "playlist:Name"
    source_id: str | None  # Deezer-ID dazu, fehlt bei älteren Einträgen
    status: Status
    error: str | None  # bei "done": Datei war schon da
    file_path: str | None
    youtube_id: str | None
    created_at: str
    finished_at: str | None
    genre: str | None  # "Hip-Hop/Rap; Pop Rap"
    username: str | None


class AlbumCounts(BaseModel):
    """Wie viele Titel je Album schon geladen sind."""

    ids: dict[str, int]  # nach Album-ID
    names: dict[str, int]  # nach "albumname|künstler"


class Event(BaseModel):
    """Meldung aus dem Hintergrund, z. B. „Playlist fertig“."""

    id: int
    msg: str
    error: bool


class DownloadsState(BaseModel):
    items: list[Download]
    active: int
    albums: AlbumCounts
    events: list[Event]


class Enqueued(BaseModel):
    queued: int
    skipped: int


class DownloadStarted(Enqueued):
    type: Kind
    title: str
    add_to: str | None


class Removed(BaseModel):
    """Was beim Löschen oder Abbrechen passiert ist."""

    cancelled: bool = False  # lief noch und wurde abgebrochen
    files: int = 0
    folders: int = 0


# ---------- Navidrome-Playlists ----------


class NavidromePlaylist(BaseModel):
    id: str
    name: str
    songs: int
    contains: int | None = None  # wie viele der gefragten Songs schon drin sind


class NavidromePlaylists(BaseModel):
    of: int  # so viele der gefragten Songs sind überhaupt schon geladen
    playlists: list[NavidromePlaylist]


# ---------- Probehören ----------


class ListenInfo(BaseModel):
    """Welches YouTube-Video zu hören ist."""

    youtube_id: str
    youtube_title: str | None
    youtube_artist: str | None
