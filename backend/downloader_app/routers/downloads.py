"""Downloads starten, Bibliothek anzeigen, Songs löschen."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import db, downloader
from ..catalog import CatalogError, catalog
from ..schema import DownloadsState, DownloadStarted, Enqueued, Kind, Ok, Removed
from .auth import require_admin

router = APIRouter(prefix="/api", tags=["downloads"])


class DownloadRequest(BaseModel):
    type: Kind
    id: str = Field(pattern=r"^[0-9]+$")
    add_to: str | None = None  # in diese Navidrome-Playlist (Name; neu, wenn es sie nicht gibt)
    ids: list[str] | None = None  # nur diese Titel des Albums / der Playlist (Auswahl)


@router.post("/download", response_model=DownloadStarted)
def start_download(req: DownloadRequest, request: Request):
    try:
        data = catalog.resolve(req.type, req.id)
    except CatalogError as e:
        raise HTTPException(e.status, str(e)) from e

    if req.type == "track":
        tracks, source, playlist = [data], None, None
    else:
        tracks, source = data["tracks"], f"{req.type}:{data['title']}"
        playlist = data["title"] if req.type == "playlist" else None
        if req.ids:
            # Nur ausgewählte Titel: keine gleichnamige Navidrome-Playlist anlegen
            wanted = set(req.ids)
            tracks = [t for t in tracks if t["id"] in wanted]
            playlist = None
            if not tracks:
                raise HTTPException(400, "Keiner der ausgewählten Titel wurde gefunden")

    add_to = (req.add_to or "").strip() or None
    result = downloader.enqueue(tracks, source=source, playlist=playlist,
                                user=request.state.user, add_to=add_to,
                                source_id=req.id if source else None)
    return {**result, "title": data["title"], "add_to": add_to, "type": req.type}


@router.get("/downloads", response_model=DownloadsState)
def downloads(request: Request):
    items = db.list_downloads()
    active = sum(1 for i in items if i["status"] in ("queued", "downloading"))
    return {"items": items, "active": active, "albums": db.album_counts(),
            "events": downloader.events(request.state.user["username"])}


@router.post("/downloads/{download_id}/retry", response_model=Enqueued)
def retry(download_id: int, request: Request):
    d = db.get_download(download_id)
    if not d:
        raise HTTPException(404, "Nicht gefunden")
    try:
        track = catalog.track(d["track_id"])
    except CatalogError as e:
        raise HTTPException(e.status, str(e)) from e
    db.delete_download(download_id)
    return downloader.enqueue([track], source=d["source"], source_id=d["source_id"], force=True,
                              user=request.state.user)


@router.delete("/downloads/{download_id}", dependencies=[Depends(require_admin)], response_model=Removed)
def remove(download_id: int, delete_file: bool = False):
    """Eintrag entfernen; mit delete_file=true auch Datei, .lrc und leere Ordner."""
    d = db.get_download(download_id)
    if not d:
        raise HTTPException(404, "Nicht gefunden")
    if d["status"] in ("queued", "downloading"):
        # Abbrechen: wartende sind sofort weg, laufende stoppen in wenigen Sekunden (halbe Datei wird gelöscht)
        downloader.cancel(download_id)
        return {"cancelled": True}
    result = {}
    if delete_file and d["file_path"]:
        try:
            result = downloader.delete_song(d["file_path"])
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        except OSError as e:
            raise HTTPException(500, f"Datei konnte nicht gelöscht werden: {e}") from e
        db.delete_by_file(d["file_path"])
    db.delete_download(download_id)
    return result


@router.delete("/downloads", dependencies=[Depends(require_admin)])
def clear_errors() -> Ok:
    """Alle fehlgeschlagenen Einträge aus der Liste nehmen."""
    db.clear_finished()
    return Ok()
