# MusicDownloader

Songs, Alben, Playlists und Künstler suchen und direkt in den Musikordner deines eigenen [Navidrome](https://www.navidrome.org)-Servers laden. Angemeldet wird mit dem normalen Navidrome-Konto.

- Läuft als ein Docker-Container neben Navidrome
- Suche und Angaben zu den Songs (Titel, Cover, Tracknummern) kommen von Deezer, ohne Konto und ohne API-Schlüssel. Der Ton kommt von YouTube Music, als M4A.
- Sucht zu jedem Song Genres und Songtexte und zeigt, was schon da ist
- Lädt ganze Alben und Playlists oder nur ausgewählte Songs, auf Wunsch gleich in eine Navidrome-Playlist
- Probehören vor dem Laden: 30 Sekunden oder der ganze Song

Lade nur Musik herunter, bei der du das darfst.

## Voraussetzungen

- Navidrome läuft in Docker und wurde mit Docker Compose gestartet, sodass es ein eigenes Netzwerk hat (z. B. `navidrome_default`)
- Docker mit Docker Compose
- Schreibzugriff auf Navidromes Musikordner

## Installation

Eine Compose-Datei anlegen, Pfade anpassen, starten. Der Downloader bekommt einen eigenen Ordner und bleibt von Navidrome getrennt.

1. Einen Ordner anlegen und darin die Datei `docker-compose.yml` mit diesem Inhalt erstellen (auch zu finden in [`docker-compose.yml`](docker-compose.yml)):
   ```yaml
   services:
     music-downloader:
       image: ghcr.io/kuebelben/music-downloader:latest
       container_name: music-downloader
       user: "1000:1000"
       ports:
         - "8095:8095"
       restart: unless-stopped
       volumes:
         - /pfad/zu/musik:/music
         - /pfad/zu/downloader:/data
       networks: [default, navidrome]

   networks:
     navidrome:
       name: navidrome_default
       external: true
   ```
   - Links vom Doppelpunkt steht der Ordner auf dem Server, rechts der Name, unter dem der Container ihn sieht. Ändere nur die linke Seite.
   - `/pfad/zu/musik` ist derselbe Musikordner wie bei Navidrome.
   - `user` ist der Benutzer, dem der Musikordner gehört. Die Nummern zeigt `ls -ln /pfad/zu`.
   - `navidrome_default` ist das Netzwerk, in dem Navidrome läuft. Den Namen zeigt `docker network ls`.
2. Den Ordner für die eigenen Daten anlegen (sonst legt Docker ihn für root an, und der Dienst darf nicht hineinschreiben):
   ```bash
   mkdir -p /pfad/zu/downloader
   ```
3. Starten:
   ```bash
   docker compose up -d
   ```
4. Im Browser `http://<adresse-des-servers>:8095` öffnen und mit dem Navidrome-Konto anmelden.

Was der Dienst gerade macht, zeigt `docker logs -f music-downloader`.

## Wer darf was?

Suchen, laden und anhören dürfen alle mit einem Navidrome-Konto. Songs löschen und Downloads abbrechen dürfen nur Navidrome-Admins.

Damit ein neuer Song in eine Playlist kann, muss Navidrome ihn erst einlesen, und das darf dort nur ein Admin auslösen. Lädt jemand anderes, nimmt der Downloader dafür die letzte Admin-Anmeldung. Ist gerade kein Admin angemeldet, wartet er auf Navidromes eigenes Einlesen. Eine Anmeldung gilt 30 Tage.

## Aktualisieren

```bash
docker compose pull && docker compose up -d
```

**Klappen plötzlich keine Downloads mehr,** hat meistens YouTube etwas geändert. Bei jedem Start holt der Container die neueste Version von yt-dlp, deshalb hilft oft schon:

```bash
docker compose restart
```

## Einstellungen

Normalerweise ist nichts weiter nötig. Optional unter `environment:`:

| Variable | Standard | Bedeutung |
|---|---|---|
| `DOWNLOADER_NAVIDROME_URL` | `http://navidrome:4533` | Adresse von Navidrome |
| `DOWNLOADER_TRACK_TEMPLATE` | `{album_artist}/{album}/{track} - {title}` | Ordner und Dateiname. Möglich sind `{artist}`, `{album_artist}`, `{album}`, `{title}`, `{track}`, `{disc}`, `{year}`, `{genre}` und `{playlist}`. Die Endung `.m4a` kommt von selbst dazu. |
| `DOWNLOADER_YOUTUBE_COOKIES` | keine | Pfad im Container zur `cookies.txt` eines YouTube-Kontos, z. B. `/data/cookies.txt`. Nur nötig für Songs mit Altersbeschränkung. |
| `TZ` | `Europe/Berlin` | Zeitzone |

Die Seite läuft über http und ist für das Heimnetz gedacht.

## Entwickeln

- **Backend** (`backend/`): Python mit FastAPI. Einstellungen in `backend/.env` (Vorlage `backend/.env.example`, unbedingt mit eigenen Testordnern), Tests mit `pytest`.
  ```bash
  cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
  uvicorn downloader_app.app:app --reload --port 8096
  ```
- **Frontend** (`frontend/`): Svelte 5 mit TypeScript und Vite. `npm run dev` leitet `/api` an das Backend auf Port 8096 weiter.
  ```bash
  cd frontend && npm install && npm run dev
  ```
  Prüfen mit `npm test`, `npm run lint` und `npm run check`. Ändert sich das Datenformat im Backend, erzeugt `npm run types` die TypeScript-Typen neu.

Das Image aus dem eigenen Code bauen:

```bash
docker build -t ghcr.io/kuebelben/music-downloader:latest .
```

Bei jedem Push auf `main` baut GitHub Actions das Image für amd64 und arm64 neu und legt es unter `ghcr.io/kuebelben/music-downloader` ab.

## Lizenz

[MIT](LICENSE)
