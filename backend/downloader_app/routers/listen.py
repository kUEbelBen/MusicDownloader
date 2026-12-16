"""Probehören vor dem Download (siehe downloader_app/listen.py)."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from fastapi.responses import FileResponse, RedirectResponse

from .. import listen
from ..catalog import CatalogError
from ..schema import ListenInfo

router = APIRouter(prefix="/api/listen", tags=["listen"])

# Nur Ziffern: Die ID wird Teil eines Dateinamens
TrackId = Annotated[str, Path(pattern=r"^[0-9]+$")]


@router.get("/{track_id}/preview", response_class=RedirectResponse, status_code=302)
def preview(track_id: TrackId):
    """30-s-Vorschau von Deezer: Weiterleitung auf die frisch signierte mp3."""
    try:
        url = listen.preview_url(track_id)
    except CatalogError as e:
        raise HTTPException(e.status, str(e)) from e
    if not url:
        raise HTTPException(404, "Für diesen Song gibt es keine Vorschau")
    return url


@router.post("/{track_id}/prepare", response_model=ListenInfo)
def prepare(track_id: TrackId):
    """Ganzen Song (niedrige Qualität) von YouTube holen – dauert ein paar Sekunden."""
    try:
        return listen.prepare(track_id)
    except CatalogError as e:
        raise HTTPException(e.status, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(502, str(e)) from e


@router.get("/{track_id}/audio", response_class=FileResponse)
def audio(track_id: TrackId):
    path = listen.audio_path(track_id)
    if not path.exists():
        raise HTTPException(404, "Erst vorbereiten")
    return FileResponse(path, media_type="audio/mp4")
