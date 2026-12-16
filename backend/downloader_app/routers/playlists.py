"""Navidrome-Playlists des angemeldeten Benutzers, für „In Playlist herunterladen“."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from .. import auth, db, navidrome
from ..schema import Kind, NavidromePlaylists

router = APIRouter(prefix="/api/navidrome", tags=["navidrome"])


@router.get("/playlists", response_model=NavidromePlaylists)
def my_playlists(request: Request, type: Kind | None = None, id: str | None = None, ids: str | None = None):
    """Eigene, bearbeitbare Playlists.
    Mit type=track|album und id (oder ids=…, kommagetrennte Titel-IDs einer Auswahl): pro Playlist
    zählen, wie viele dieser Songs schon drin sind."""
    creds = auth.navidrome_creds(request.state.user)
    owner = request.state.user["username"]
    try:
        data = navidrome.call_as(creds, "getPlaylists")
    except navidrome.NavidromeError as e:
        raise HTTPException(502, str(e)) from e
    lists = [{"id": p["id"], "name": p["name"], "songs": p.get("songCount", 0)}
             for p in (data.get("playlists") or {}).get("playlist") or []
             if p.get("owner") == owner and not p.get("readonly")]
    # Welche der (schon geladenen) Songs stecken schon in welcher Playlist?
    if ids:
        rows = [d for i in ids.split(",")[:500] if (d := db.find_done(i.strip()))]
    elif type == "track" and id:
        rows = [d] if (d := db.find_done(id)) else []
    elif type == "album" and id:
        rows = db.done_in_album(id)
    else:
        rows = []
    keys = {navidrome.file_key(r["file_path"], r) for r in rows
            if r["file_path"] and Path(r["file_path"]).exists()}
    if keys and lists:
        def count(p):
            try:
                return len(keys & navidrome.playlist_keys(p["id"], creds))
            except navidrome.NavidromeError:
                return None
        with ThreadPoolExecutor(max_workers=8) as pool:
            for p, n in zip(lists, pool.map(count, lists)):
                p["contains"] = n
    return {"of": len(keys), "playlists": sorted(lists, key=lambda p: p["name"].casefold())}
