/**
 * Alle Anfragen an das Backend an einer Stelle.
 *
 * Die Typen kommen aus schema.d.ts, die `npm run types` aus dem Backend
 * erzeugt. Ändert sich dort etwas, zeigt TypeScript hier sofort, was nicht
 * mehr passt.
 */
import { md5 } from './md5'
import type { components } from './schema'

// Kurze Namen für die Typen aus dem Backend
type Schemas = components['schemas']
export type UserInfo = Schemas['UserInfo']
export type Track = Schemas['Track']
/** Das Nötigste, um zu erkennen, ob ein Song schon da ist. Jeder Track passt auch. */
export type Song = Schemas['PlaylistSong']
export type Album = Schemas['Album']
export type Playlist = Schemas['Playlist']
export type Artist = Schemas['Artist']
export type AlbumDetail = Schemas['AlbumDetail']
export type PlaylistDetail = Schemas['PlaylistDetail']
export type ArtistDetail = Schemas['ArtistDetail']
export type SearchResults = Schemas['SearchResults']
export type ResolvedLink = Schemas['ResolvedLink']
export type Download = Schemas['Download']
export type DownloadsState = Schemas['DownloadsState']
export type DownloadStarted = Schemas['DownloadStarted']
export type Removed = Schemas['Removed']
export type NavidromePlaylist = Schemas['NavidromePlaylist']
export type ListenInfo = Schemas['ListenInfo']
/** Was man suchen kann */
export type Kind = ResolvedLink['type']
/** Was eine eigene Detailansicht hat */
export type DetailKind = Exclude<Kind, 'track'>
export type Detail = AlbumDetail | PlaylistDetail | ArtistDetail

const API = '/api'

/** Fehler mit HTTP-Status und einer Meldung, die man so anzeigen kann. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// Wird gerufen, wenn die Sitzung abgelaufen ist. App.svelte zeigt dann die Anmeldung.
let sessionExpired = () => {}

export function onSessionExpired(callback: () => void): void {
  sessionExpired = callback
}

/** Eine Anfrage schicken. Bei Fehlern (4xx, 5xx) wird ein ApiError geworfen. */
async function send(path: string, init: RequestInit = {}): Promise<Response> {
  let response: Response
  try {
    response = await fetch(API + path, {
      ...init,
      // Das Sitzungs-Cookie mitschicken (gleiche Adresse, also erlaubt)
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', ...init.headers },
    })
  } catch {
    // fetch selbst scheitert nur, wenn der Server gar nicht antwortet
    throw new ApiError(0, 'Der Server ist gerade nicht erreichbar.')
  }
  if (!response.ok) {
    // Unter /auth/ heißt 401 "falsches Passwort" oder "noch nicht angemeldet",
    // überall sonst ist die Sitzung abgelaufen.
    if (response.status === 401 && !path.startsWith('/auth/')) sessionExpired()
    throw new ApiError(response.status, await errorMessage(response))
  }
  return response
}

/** Daten holen: send() und die Antwort als JSON lesen. */
export async function get<T>(path: string): Promise<T> {
  return (await send(path)).json()
}

/** Etwas auslösen oder ändern und die Antwort lesen. */
async function post<T>(path: string, body?: unknown, method = 'POST'): Promise<T> {
  return (await send(path, { method, body: JSON.stringify(body) })).json()
}

/** FastAPI schickt Fehler als {"detail": "…"}. Sonst eine allgemeine Meldung. */
async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return body.detail
    }
  } catch {
    // keine JSON-Antwort, z. B. eine Fehlerseite
  }
  return `Unerwarteter Fehler (${response.status}).`
}

// ── Anmeldung ────────────────────────────────────────────────────────────────

/** Zufälliger Salt aus 12 Hex-Zeichen, für jede Anmeldung neu. */
function newSalt(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(6))
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}

/**
 * Mit dem Navidrome-Konto anmelden. Das Passwort verlässt den Browser nie:
 * Geschickt wird nur md5(Passwort + Salt), so wie es die Subsonic-Schnittstelle
 * verlangt.
 */
export async function login(user: string, password: string): Promise<UserInfo> {
  const salt = newSalt()
  return post('/auth/login', { user, token: md5(password + salt), salt })
}

export async function logout(): Promise<void> {
  await send('/auth/logout', { method: 'POST' })
}

/** Wer ist angemeldet? null, wenn niemand (kein oder abgelaufenes Cookie). */
export async function me(): Promise<UserInfo | null> {
  try {
    return await get<UserInfo>('/auth/me')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

// ── Suche und Detailansichten ────────────────────────────────────────────────

/** So viele Treffer liefert das Backend auf einmal. Weniger heißt: Das waren alle. */
export const PAGE_SIZE = 20

export function search(type: Kind, q: string, offset = 0): Promise<SearchResults> {
  return get(`/search?${new URLSearchParams({ q, type, offset: String(offset) })}`)
}

export function searchAll(q: string): Promise<SearchResults> {
  return get(`/search/all?${new URLSearchParams({ q })}`)
}

export function resolveLink(url: string): Promise<ResolvedLink> {
  return get(`/resolve?${new URLSearchParams({ url })}`)
}

export function detail(kind: DetailKind, id: string): Promise<Detail> {
  return get(`/${kind}/${id}`)
}

/** Alle Künstler je Titel, nur wo es mehr als einer ist (höchstens 50 IDs) */
export function trackArtists(ids: string[]): Promise<Record<string, Schemas['TrackArtists']>> {
  return get(`/track-artists?ids=${ids.join(',')}`)
}

/** Alle Hauptkünstler je Album, nur bei Gemeinschaftsalben (höchstens 50 IDs) */
export function albumArtists(ids: string[]): Promise<Record<string, string[]>> {
  return get(`/album-artists?ids=${ids.join(',')}`)
}

/** Songs je Playlist, jeder einmal (höchstens 10 IDs) */
export function playlistTracks(ids: string[]): Promise<Record<string, Song[]>> {
  return get(`/playlist-tracks?ids=${ids.join(',')}`)
}

/** Ursprüngliche Erscheinungsdaten je Album (höchstens 12 IDs) */
export function albumDates(ids: string[]): Promise<Record<string, string>> {
  return get(`/album-years?ids=${ids.join(',')}`)
}

// ── Downloads ────────────────────────────────────────────────────────────────

export function downloads(): Promise<DownloadsState> {
  return get('/downloads')
}

export interface DownloadRequest {
  type: Kind
  id: string
  /** Nur diese Titel des Albums oder der Playlist */
  ids?: string[]
  /** Danach in diese Navidrome-Playlist (Name, neu, wenn es sie nicht gibt) */
  addTo?: string
}

export function startDownload({ addTo, ...rest }: DownloadRequest): Promise<DownloadStarted> {
  return post('/download', { ...rest, add_to: addTo })
}

/** Einen fehlgeschlagenen Download noch einmal versuchen */
export function retryDownload(id: number): Promise<unknown> {
  return post(`/downloads/${id}/retry`)
}

/** Eintrag entfernen, Laufendes abbrechen. Mit deleteFile auch den Song von der Festplatte. */
export function removeDownload(id: number, deleteFile: boolean): Promise<Removed> {
  return post(`/downloads/${id}?delete_file=${deleteFile}`, undefined, 'DELETE')
}

export function clearErrors(): Promise<unknown> {
  return post('/downloads', undefined, 'DELETE')
}

// ── Navidrome-Playlists ──────────────────────────────────────────────────────

/** Eigene Playlists, samt Angabe, wie viele der gefragten Songs schon drin sind */
export function navidromePlaylists(
  request: Omit<DownloadRequest, 'addTo'>,
): Promise<Schemas['NavidromePlaylists']> {
  const params = new URLSearchParams({ type: request.type, id: request.id })
  if (request.ids) params.set('ids', request.ids.join(','))
  return get(`/navidrome/playlists?${params}`)
}

// ── Probehören ───────────────────────────────────────────────────────────────

/** 30 Sekunden von Deezer */
export const previewUrl = (id: string) => `${API}/listen/${id}/preview`
/** Der ganze Song, erst nach prepareSong() */
export const songUrl = (id: string) => `${API}/listen/${id}/audio`

/** Das Backend holt den ganzen Song von YouTube. Dauert ein paar Sekunden. */
export function prepareSong(id: string): Promise<ListenInfo> {
  return post(`/listen/${id}/prepare`)
}
