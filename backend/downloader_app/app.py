"""Einstiegspunkt des Downloaders.

uvicorn startet diese Datei: `uvicorn downloader_app.app:app`
Hier wird die App zusammengesetzt, die Adressen selbst stehen in routers/.

Wichtig: Es darf nur EIN uvicorn-Prozess laufen. Warteschlange, Abbrechen und
Meldungen liegen im Arbeitsspeicher, ein zweiter Prozess wüsste nichts davon.
"""
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import yt_dlp
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth, config, db, downloader, genres
from .routers import auth as auth_routes
from .routers import catalog, downloads, listen, playlists
from .schema import Health

# Fremde Bibliotheken nur bei Warnungen: httpx würde sonst jede Adresse ins Log schreiben,
# und bei Navidrome stehen darin Token und Salt. Unsere eigenen Meldungen ab INFO.
logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for name in ("app", "downloader", "genres", "listen", "lyrics", "navidrome"):
    logging.getLogger(name).setLevel(logging.INFO)
log = logging.getLogger("app")

# Ohne Anmeldung erreichbar. Alles andere unter /api/ ist gesperrt, auch Adressen,
# bei denen jemand die Prüfung vergisst.
PUBLIC = ("/api/auth/", "/api/health", "/api/docs", "/api/openapi.json")

CallNext = Callable[[Request], Awaitable[Response]]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Läuft beim Start (vor yield) und beim Beenden (nach yield) des Dienstes."""
    db.init_db()
    genres.resume_pending()  # offene Genre-Suchen vom letzten Lauf nachholen (im Hintergrund)
    deno = downloader._JS_RUNTIMES["deno"].get("path")
    log.info("yt-dlp %s, deno: %s", yt_dlp.version.__version__, deno or "NICHT gefunden")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="MusicDownloader",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)


# Middleware läuft bei JEDER Anfrage, vor und nach der eigentlichen Adresse. Die zuletzt
# eingetragene liegt außen: cache_rules sieht deshalb auch die 401 von require_login.
@app.middleware("http")
async def require_login(request: Request, call_next: CallNext) -> Response:
    """Alle Adressen unter /api/ außer den öffentlichen brauchen eine gültige Sitzung."""
    path = request.url.path
    if path.startswith("/api/") and not path.startswith(PUBLIC):
        user = auth.current(request.cookies.get(auth.COOKIE))
        if not user:
            return JSONResponse({"detail": "Nicht angemeldet"}, status_code=401)
        request.state.user = user
    return await call_next(request)


@app.middleware("http")
async def cache_rules(request: Request, call_next: CallNext) -> Response:
    """Sagt dem Browser, was er sich merken darf."""
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/"):
        # Persönliche und sich ständig ändernde Daten: nie zwischenspeichern
        response.headers["Cache-Control"] = "private, no-store"
    elif path.startswith("/assets/"):
        # Vite hängt eine Prüfsumme an jeden Dateinamen, der Inhalt ändert sich also nie.
        # Nur bei Erfolg: Ein "nicht gefunden" darf der Browser nicht ein Jahr behalten.
        lasting = response.status_code < 400
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if lasting else "no-store"
    else:
        # index.html verweist auf die aktuellen Dateien, deshalb immer nachfragen
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/api/health", tags=["health"])
def health() -> Health:
    """Lebenszeichen für den Docker-Healthcheck."""
    return Health()


for module in (auth_routes, listen, downloads, playlists, catalog):
    app.include_router(module.router)


def serve_frontend(target: FastAPI, directory: Path) -> None:
    """Die fertig gebaute Seite unter / ausliefern (nur im Container).

    Muss NACH den API-Adressen stehen, sonst würde es /api/... verschlucken.
    """
    target.mount("/", StaticFiles(directory=directory, html=True), name="frontend")


if config.settings.frontend_dir is not None:
    serve_frontend(app, config.settings.frontend_dir)
