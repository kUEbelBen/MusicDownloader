"""Musik-Metadaten von Deezer (kostenlos, ohne Konto und ohne API-Schlüssel).

Deezer liefert Suche, Alben, Künstler, Playlists, ISRC, Track-/CD-Nummer und Cover. Das Audio
kommt von YouTube Music (siehe downloader.py).
"""
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from . import db

API = "https://api.deezer.com"
MIN_INTERVAL = 0.11      # Deezer erlaubt 50 Anfragen / 5 s
CACHE_TTL = 15 * 60      # Antworten so lange zwischenspeichern
DEEZER_RE = re.compile(r"deezer\.com/(?:[a-z]{2}(?:-[a-z]{2})?/)?(track|album|playlist|artist)/(\d+)")
DEEZER_SHORT_RE = re.compile(r"https?://(?:link\.deezer\.com|deezer\.page\.link)/\S+")
# Die offene API kennt nur das Upload-Datum (neu hochgeladene Alben: „2026“ statt „2016“).
# Das ursprüngliche Datum steht nur auf der öffentlichen Albumseite – dort einmal nachlesen
# und dauerhaft in der Datenbank merken.
ALBUM_PAGE = "https://www.deezer.com/de/album/{}"
APP_STATE_RE = re.compile(r"window\.__DZR_APP_STATE__\s*=\s*(\{.*?\})\s*</script>", re.S)


class CatalogError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def release_type(record_type: str | None, total_tracks: int | None) -> str | None:
    """Album / Single / EP. Deezer kennt album, single, ep und compile; Compilations werden
    zu Single (bis 3 Titel) bzw. Album."""
    n = total_tracks or 0
    if record_type in ("single", "ep"):
        return record_type
    if record_type == "compile":
        return "single" if 0 < n <= 3 else "album"
    return "album" if record_type == "album" else None


# Gäste im Titel, z. B. „Song (feat. X)“ – stehen schon bei den Künstlern
_FEAT_RE = re.compile(r"\s*[\(\[](?:feat\.?|ft\.?|featuring|with)\s[^\)\]]*[\)\]]", re.I)


class Deezer:
    def __init__(self):
        self._client = httpx.Client(timeout=20, follow_redirects=True)
        self._req_lock = threading.Lock()
        self._last_req = 0.0
        self._cache: dict[str, tuple[float, dict]] = {}
        self._web = httpx.Client(timeout=20, follow_redirects=True,
                                 headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "de"})
        self._web_slots = threading.Semaphore(3)  # höchstens 3 Albumseiten gleichzeitig

    # ---------- HTTP ----------

    def _get(self, path: str, params: dict | None = None, fresh: bool = False, keep: bool = True) -> dict:
        """Anfrage an Deezer. fresh: nicht aus dem Zwischenspeicher, keep=False: nicht hineinlegen."""
        url = path if path.startswith("http") else f"{API}{path}"
        # Achtung: httpx.URL(url, params=None) wirft die Query aus url weg (z. B. index= bei „next“)
        key = str(httpx.URL(url, params=params)) if params else url
        hit = self._cache.get(key)
        if hit and not fresh and time.time() - hit[0] < CACHE_TTL:
            return hit[1]
        for attempt in range(4):
            with self._req_lock:
                pause = self._last_req + MIN_INTERVAL - time.time()
                if pause > 0:
                    time.sleep(pause)
                self._last_req = time.time()
            try:
                r = self._client.get(url, params=params)
                data = r.json()
            except (httpx.HTTPError, ValueError) as e:
                if attempt < 3:
                    time.sleep(2)
                    continue
                raise CatalogError(f"Deezer nicht erreichbar: {e}", 502) from e
            err = data.get("error") if isinstance(data, dict) else None
            if err:
                code = err.get("code")
                if code == 4 and attempt < 3:  # Quota: kurz warten
                    time.sleep(5)
                    continue
                if code == 800:
                    raise CatalogError("Bei Deezer nicht gefunden", 404)
                raise CatalogError(f"Deezer-Fehler: {err.get('message') or code}", 502)
            if keep:
                if len(self._cache) > 3000:
                    self._cache.clear()
                self._cache[key] = (time.time(), data)
            return data
        raise CatalogError("Deezer ist gerade überlastet – bitte kurz warten", 429)

    def _pages(self, path: str, limit: int = 100, max_items: int = 2000) -> list[dict]:
        """Alle Einträge einer Deezer-Liste (folgt „next“)."""
        data = self._get(path, {"limit": limit})
        items = list(data.get("data") or [])
        while data.get("next") and len(items) < max_items:
            data = self._get(data["next"])
            items += data.get("data") or []
        return items

    # ---------- Ursprüngliches Erscheinungsdatum ----------

    def _fetch_original(self, album_id: str) -> str:
        with self._web_slots:
            try:
                html = self._web.get(ALBUM_PAGE.format(album_id)).text
            except httpx.HTTPError:
                return ""  # nicht merken – beim nächsten Mal erneut versuchen
        m = APP_STATE_RE.search(html)
        if not m:
            return ""  # Seite anders aufgebaut / gesperrt – nicht merken, später erneut versuchen
        try:
            data = json.loads(m.group(1)).get("DATA") or {}
        except ValueError:
            return ""
        date = data.get("ORIGINAL_RELEASE_DATE") or ""
        if str(data.get("ALB_ID")) != str(album_id) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) \
                or date.startswith("0000"):
            date = ""
        db.set_album_date(str(album_id), date)  # auch leer merken: nicht erneut laden
        return date

    def original_dates(self, album_ids: list[str], fetch: bool = True) -> dict[str, str]:
        """Album-ID -> ursprüngliches Datum. Ohne fetch nur, was schon gemerkt ist."""
        ids = [str(i) for i in album_ids]
        known = {k: v for k, v in db.get_album_dates(ids).items() if v}
        if fetch:
            missing = [i for i in ids if i not in db.get_album_dates(ids)]
            if missing:
                with ThreadPoolExecutor(3) as ex:
                    for aid, d in zip(missing, ex.map(self._fetch_original, missing)):
                        if d:
                            known[aid] = d
        return known

    def _with_original(self, album: dict | None) -> dict | None:
        """Album (API) mit ursprünglichem statt Upload-Datum."""
        if not album or not album.get("id"):
            return album
        d = self.original_dates([album["id"]]).get(str(album["id"]))
        return {**album, "release_date": d} if d else album

    # ---------- Normalisierung ----------

    @staticmethod
    def _cover(obj: dict | None) -> str | None:
        obj = obj or {}
        return obj.get("cover_xl") or obj.get("cover_big") or obj.get("picture_xl") or obj.get("picture_big")

    def _track(self, t: dict, album: dict | None = None, complete: bool = False) -> dict:
        album = album or t.get("album") or {}
        contributors = [c for c in t.get("contributors") or [] if c.get("name")]
        artists = contributors or ([t["artist"]] if t.get("artist") else [])
        release = album.get("release_date") or t.get("release_date") or ""
        title = t.get("title") or ""
        if len(artists) > 1:  # Gäste stehen schon bei den Künstlern – „(feat. …)“ aus dem Titel nehmen
            title = _FEAT_RE.sub("", title).strip() or title
        return {
            "id": str(t["id"]),
            "type": "track",
            "title": title,
            "artists": [a["name"] for a in artists if a.get("name")],
            "artist_ids": [str(a.get("id")) for a in artists],
            "album": album.get("title"),
            "album_id": str(album["id"]) if album.get("id") else None,
            "album_type": album.get("record_type"),  # album | single | ep | compile
            "album_artist": (album.get("artist") or t.get("artist") or {}).get("name"),
            # Alle Hauptkünstler des Albums (Gemeinschaftsalben wie „Palmen aus Plastik“) – nur
            # bekannt, wenn das Album selbst geladen wurde (/album/{id} hat „contributors“)
            "album_artists": [c["name"] for c in album.get("contributors") or []
                              if c.get("name") and c.get("role") == "Main"],
            "cover": self._cover(album),
            "duration_ms": (t.get("duration") or 0) * 1000 or None,
            "track_number": t.get("track_position"),
            "disc_number": t.get("disk_number"),
            "total_tracks": album.get("nb_tracks"),
            "year": release[:4] or None,
            "isrc": t.get("isrc"),
            "explicit": bool(t.get("explicit_lyrics")),
            "url": t.get("link"),
            "preview": bool(t.get("preview")),  # 30-s-Hörprobe vorhanden (Adresse holt /api/listen)
            # unvollständig (Gäste, Tracknummer, Album-Infos fehlen) → beim Download nachladen
            "partial": not complete,
        }

    def _album_summary(self, a: dict) -> dict:
        return {
            "id": str(a["id"]), "type": "album", "title": a.get("title") or "",
            "subtitle": (a.get("artist") or {}).get("name") or "",
            "cover": self._cover(a),
            "year": (a.get("release_date") or "")[:4],
            "release_date": a.get("release_date") or "",
            "total_tracks": a.get("nb_tracks"),
            "release_type": release_type(a.get("record_type"), a.get("nb_tracks")),
        }

    def _playlist_summary(self, p: dict) -> dict:
        return {
            "id": str(p["id"]), "type": "playlist", "title": p.get("title") or "",
            "subtitle": (p.get("user") or p.get("creator") or {}).get("name") or "",
            "cover": self._cover(p),
            "total_tracks": p.get("nb_tracks"),
            "description": p.get("description") or "",
        }

    def _artist_summary(self, a: dict) -> dict:
        return {
            "id": str(a["id"]), "type": "artist", "title": a.get("name") or "",
            "subtitle": "Künstler", "cover": self._cover(a),
        }

    def _summary(self, kind: str, item: dict) -> dict:
        return {"track": self._track, "album": self._album_summary, "playlist": self._playlist_summary,
                "artist": self._artist_summary}[kind](item)

    # ---------- Suche ----------

    def search(self, query: str, kind: str, limit: int = 20, offset: int = 0) -> list[dict]:
        data = self._get(f"/search/{kind}", {"q": query, "limit": limit, "index": offset})
        return [self._summary(kind, i) for i in data.get("data") or [] if i]

    def search_all(self, query: str) -> dict:
        """„Alle“: Songs, Künstler, Alben und Playlists (vier Anfragen parallel)."""
        kinds = ["track", "artist", "album", "playlist"]
        with ThreadPoolExecutor(4) as ex:
            results = list(ex.map(lambda k: self.search(query, k, 10), kinds))
        return dict(zip(kinds, results))

    # ---------- Einzelne Einträge ----------

    def track(self, track_id: str) -> dict:
        """Vollständige Titel-Infos (für Tags): Titel + Album."""
        t = self._get(f"/track/{track_id}")
        album = None
        if (t.get("album") or {}).get("id"):
            try:
                album = self._get(f"/album/{t['album']['id']}")
            except CatalogError as e:
                # Album bei Deezer gelöscht, den Titel gibt es noch: Dann reichen Name und Jahr, die
                # beim Titel stehen. Andere Fehler (Überlastung) weitergeben, sonst fehlten Angaben.
                if e.status != 404:
                    raise
        return self._track(t, self._with_original(album), complete=True)

    def album(self, album_id: str) -> dict:
        a = self._with_original(self._get(f"/album/{album_id}"))
        info = self._album_summary(a)
        info["genres"] = [g["name"] for g in (a.get("genres") or {}).get("data") or []]
        tracks = self._pages(f"/album/{album_id}/tracks", 500)
        # Gemeinschafts-Release (z. B. „Shabab x RAF Camora“): Deezer nennt beim Album nur den
        # ersten Künstler. Die Gäste der einzelnen Titel lädt die Seite danach nach (track_artists).
        mains = [c["name"] for c in a.get("contributors") or [] if c.get("name") and c.get("role") == "Main"]
        if len(mains) > 1:
            info["subtitle"] = ", ".join(mains)
        info["tracks"] = [self._track(t, album=a) for t in tracks]
        return info

    def _album_cover(self, album_id: str | None) -> str | None:
        """Aktuelles Cover eines Albums. Playlists enthalten oft alte, inzwischen gesperrte Ausgaben
        (readable=false). Deezer nennt dort noch die alte Bildadresse, unter der nur ein Platzhalter
        liegt. Das richtige Cover kennt dann nur /album/{id}."""
        if not album_id:
            return None
        try:
            return self._cover(self._get(f"/album/{album_id}"))
        except CatalogError:
            return None

    def preview_url(self, track: dict, fresh: bool = False) -> str | None:
        """Adresse der 30-s-Vorschau zu einem Titel (Antwort von /track/{id}). Gesperrte Ausgaben
        haben keine mehr. Dann die der neuen Ausgabe nehmen: Die ISRC ist die Kennnummer der
        Aufnahme und bei beiden gleich."""
        if track.get("preview") or not track.get("isrc"):
            return track.get("preview") or None
        try:
            return self._get(f"/track/isrc:{track['isrc']}", fresh=fresh).get("preview") or None
        except CatalogError:
            return None

    def track_artists(self, track_ids: list[str]) -> dict[str, dict]:
        """Alle Künstler je Titel – nur wo es mehr als einer ist. Listen (Album, Playlist, Suche)
        nennen bei Deezer nur den Hauptkünstler, z. B. „Maxwell“ statt „Maxwell, RAF Camora, Bonez MC“.
        Bei gesperrten Titeln kommt dazu, was die Liste nicht weiß: das aktuelle Cover (_album_cover)
        und ob es doch eine Vorschau gibt (preview_url)."""
        def one(tid):
            try:
                raw = self._get(f"/track/{tid}")
            except CatalogError:
                return tid, None
            t = self._track(raw)
            cover, preview = None, t["preview"]
            if raw.get("readable") is False:
                cover, preview = self._album_cover(t["album_id"]), bool(self.preview_url(raw))
            if len(t["artists"]) < 2 and not cover and preview == t["preview"]:
                return tid, None
            return tid, {"artists": t["artists"], "title": t["title"], "cover": cover, "preview": preview}
        with ThreadPoolExecutor(4) as ex:
            return {tid: v for tid, v in ex.map(one, track_ids) if v}

    def playlist(self, playlist_id: str) -> dict:
        p = self._get(f"/playlist/{playlist_id}")
        info = self._playlist_summary(p)
        # Auch bei Deezer nicht abspielbare Songs (readable=false, Lizenz) mitnehmen –
        # von Deezer kommen nur die Metadaten, das Audio von YouTube
        info["tracks"] = [self._track(t) for t in self._pages(f"/playlist/{playlist_id}/tracks") if t.get("id")]
        return info

    def playlist_tracks(self, playlist_ids: list[str]) -> dict[str, list[dict]]:
        """Die Songs je Playlist, jeder einmal und nur mit dem, woran man erkennt, ob er schon da ist
        – für „3/50“ auf den Karten. Was nicht geladen werden konnte, fehlt im Ergebnis."""
        def one(pid):
            try:
                # Alles mit einer Anfrage (so viele wie _pages höchstens holt). Nicht merken: Die
                # Antwort ist bei großen Playlists mehrere MB groß, gebraucht wird nur wenig davon.
                data = self._get(f"/playlist/{pid}/tracks", {"limit": 2000}, keep=False)
            except CatalogError:
                return pid, None
            songs = {}
            for raw in data.get("data") or []:
                if raw.get("id"):
                    t = self._track(raw)
                    songs[t["id"]] = {k: t[k] for k in ("id", "title", "album", "artists", "duration_ms")}
            return pid, list(songs.values())
        with ThreadPoolExecutor(4) as ex:
            return {pid: songs for pid, songs in ex.map(one, playlist_ids) if songs is not None}

    def artist(self, artist_id: str) -> dict:
        a = self._get(f"/artist/{artist_id}")
        info = self._artist_summary(a)
        info["tracks"] = [self._track(t) for t in self._get(f"/artist/{artist_id}/top", {"limit": 10}).get("data") or []]
        albums = self._pages(f"/artist/{artist_id}/albums", 100, 300)
        # Schon bekannte ursprüngliche Daten einsetzen (fehlende lädt die Seite nach, album_years)
        orig = self.original_dates([x["id"] for x in albums], fetch=False)
        albums = [{**x, "release_date": orig.get(str(x["id"])) or x.get("release_date")} for x in albums]
        # Neueste zuerst (Deezer liefert sie nach Beliebtheit gemischt)
        albums.sort(key=lambda x: x.get("release_date") or "", reverse=True)
        # Künstler-Alben haben kein „artist“-Feld – den Namen selbst eintragen
        # Ohne Künstlernamen auf den Karten: Deezer sagt hier nicht, wer bei Gemeinschafts-Singles
        # dabei ist. Der Name bleibt in „artist_name“ für die „Vorhanden“-Anzeige.
        info["albums"] = [{**self._album_summary(x), "subtitle": "", "artist_name": a.get("name") or ""}
                          for x in albums]
        return info

    def album_artists(self, album_ids: list[str]) -> dict[str, list[str]]:
        """Alle Hauptkünstler je Album – nur für Gemeinschafts-Releases (mehr als einer).
        Die Suche liefert bei Alben nur den ersten Künstler."""
        def one(aid):
            try:
                a = self._get(f"/album/{aid}")
            except CatalogError:
                return aid, []
            return aid, [c["name"] for c in a.get("contributors") or [] if c.get("name") and c.get("role") == "Main"]
        with ThreadPoolExecutor(4) as ex:
            return {aid: names for aid, names in ex.map(one, album_ids) if len(names) > 1}

    def resolve(self, kind: str, item_id: str) -> dict:
        """Titel, Album, Playlist oder Künstler laden – für den Download."""
        return {"track": self.track, "album": self.album,
                "playlist": self.playlist, "artist": self.artist}[kind](item_id)

    def resolve_link(self, text: str) -> tuple[str, str]:
        """Deezer-Link (auch Kurzlink) → (Typ, ID)."""
        short = DEEZER_SHORT_RE.search(text)
        if short:
            try:
                text = str(self._client.get(short.group(0)).url)
            except httpx.HTTPError as e:
                raise CatalogError(f"Deezer-Link konnte nicht geöffnet werden: {e}", 502) from e
        m = DEEZER_RE.search(text)
        if not m:
            raise CatalogError("Das ist kein gültiger Deezer-Link", 400)
        return m.group(1), m.group(2)


catalog = Deezer()
