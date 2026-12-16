# MusicDownloader als ein Container, in zwei Stufen gebaut:
#   1. Stufe "frontend": Node baut die Seite (npm run build → dist/).
#   2. Stufe: Python mit dem Backend, dazu nur das fertige dist/.
# Node und node_modules landen dadurch nicht im fertigen Image.

# ── Stufe 1: Frontend bauen ──────────────────────────────────────────────────
# --platform=$BUILDPLATFORM: Die fertige Seite ist für jeden Rechner gleich.
# Deshalb baut GitHub sie nur einmal, direkt auf seinem eigenen Rechner,
# statt sie für arm64 (Pi) langsam nachzuahmen.
FROM --platform=$BUILDPLATFORM node:26-slim AS frontend
WORKDIR /src
# Erst nur die Paketlisten: Solange sie sich nicht ändern, nimmt Docker die
# installierten Pakete aus dem Zwischenspeicher und baut schneller.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ── Stufe 2: Backend mit dem fertigen Frontend ───────────────────────────────
# Kein ffmpeg nötig: Die Songs kommen schon fertig als M4A.
FROM python:3.13-slim
WORKDIR /app
COPY backend/pyproject.toml backend/start.sh ./
COPY backend/downloader_app ./downloader_app
# Ohne [dev]: pytest usw. braucht der Betrieb nicht. Die zweite Zeile bricht den Bau ab,
# wenn deno fehlt: Ohne diese JavaScript-Laufzeit blockt YouTube viele Downloads.
RUN pip install --no-cache-dir . \
    && python -c "import deno; print(deno.find_deno_bin())"
COPY --from=frontend /src/dist ./frontend

# Standard-Einstellungen im Container (siehe backend/downloader_app/config.py).
# HOME: Benutzer 1000 hat hier kein eigenes Verzeichnis, yt-dlp und deno wollen dort aber
# Zwischenspeicher anlegen. TZ: sonst stehen alle Zeiten in UTC.
ENV DOWNLOADER_DATA=/data \
    DOWNLOADER_MUSIC_DIR=/music \
    DOWNLOADER_FRONTEND=/app/frontend \
    HOME=/tmp \
    TZ=Europe/Berlin \
    PYTHONUNBUFFERED=1

# Nicht als root laufen; die Compose-Datei setzt 1000:1000
USER 1000:1000
EXPOSE 8095

# Docker fragt regelmäßig das Lebenszeichen ab (docker ps zeigt "healthy").
# Die ersten zwei Minuten zählen nicht: Da wird noch yt-dlp aktualisiert.
HEALTHCHECK --interval=60s --timeout=5s --start-period=120s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8095/api/health')"

CMD ["sh", "/app/start.sh"]
