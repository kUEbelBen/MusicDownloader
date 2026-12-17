"""Suche und Detailansichten (Album, Playlist, Künstler, Link-Auflösung) – Daten von Deezer.

Jede Art hat eine eigene Adresse, damit das Frontend genaue Typen bekommt. Früher gab es
eine gemeinsame (/api/{kind}/{item_id}), die auch fremde Adressen abfangen konnte.
"""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from ..catalog import CatalogError, catalog
from ..schema import (
    AlbumDetail, ArtistDetail, Kind, PlaylistDetail, PlaylistSong, ResolvedLink, SearchResults, Track,
    TrackArtists,
)

router = APIRouter(prefix="/api", tags=["catalog"])

DeezerId = Annotated[str, Path(pattern=r"^[0-9]+$")]
SearchText = Annotated[str, Query(min_length=1)]


def _call(fn, *args):
    """Fehler von Deezer als verständliche HTTP-Antwort weitergeben."""
    try:
        return fn(*args)
    except CatalogError as e:
        raise HTTPException(e.status, str(e)) from e


def _ids(ids: str, limit: int) -> list[str]:
    """"1,2,x" → ["1", "2"], höchstens limit Stück."""
    return [i for i in ids.split(",") if i.isdigit()][:limit]


@router.get("/search", response_model=SearchResults)
def search(q: SearchText, type: Kind = "track", offset: Annotated[int, Query(ge=0)] = 0):
    """20 Treffer einer Art, mit offset die nächsten."""
    return {type: _call(catalog.search, q, type, 20, offset)}


@router.get("/search/all", response_model=SearchResults)
def search_all(q: SearchText):
    """„Alle“: von jeder Art die ersten zehn."""
    return _call(catalog.search_all, q)


@router.get("/album-artists")
def album_artists(ids: str) -> dict[str, list[str]]:
    """Alle Hauptkünstler für Album-Karten (kommagetrennte Album-IDs, max. 50)."""
    return _call(catalog.album_artists, _ids(ids, 50))


@router.get("/track-artists", response_model=dict[str, TrackArtists])
def track_artists(ids: str):
    """Alle Künstler für Songzeilen (kommagetrennte Titel-IDs, max. 50)."""
    return _call(catalog.track_artists, _ids(ids, 50))


@router.get("/playlist-tracks", response_model=dict[str, list[PlaylistSong]])
def playlist_tracks(ids: str):
    """Songs für Playlist-Karten (kommagetrennte Playlist-IDs, max. 10)."""
    return _call(catalog.playlist_tracks, _ids(ids, 10))


@router.get("/album-years")
def album_years(ids: str) -> dict[str, str]:
    """Ursprüngliche Erscheinungsdaten für Album-Karten (kommagetrennte Album-IDs, max. 12)."""
    return catalog.original_dates(_ids(ids, 12))


@router.get("/resolve", response_model=ResolvedLink)
def resolve(url: str):
    """Deezer-Link in Typ + ID auflösen."""
    kind, item_id = _call(catalog.resolve_link, url)
    return {"type": kind, "id": item_id}


@router.get("/track/{item_id}", response_model=Track)
def track(item_id: DeezerId):
    return _call(catalog.track, item_id)


@router.get("/album/{item_id}", response_model=AlbumDetail)
def album(item_id: DeezerId):
    return _call(catalog.album, item_id)


@router.get("/playlist/{item_id}", response_model=PlaylistDetail)
def playlist(item_id: DeezerId):
    return _call(catalog.playlist, item_id)


@router.get("/artist/{item_id}", response_model=ArtistDetail)
def artist(item_id: DeezerId):
    return _call(catalog.artist, item_id)
