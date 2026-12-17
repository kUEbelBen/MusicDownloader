/**
 * Angaben, die Deezer in Listen weglässt. Sie werden nach und nach nachgeladen und für die
 * ganze Sitzung gemerkt. SvelteMap: Kommt ein Wert dazu, aktualisieren sich genau die Zeilen
 * und Karten, die ihn zeigen.
 *
 * Schlägt etwas fehl, bleibt einfach stehen, was schon da war.
 */
import { SvelteMap, SvelteSet } from 'svelte/reactivity'

import {
  albumArtists,
  albumDates,
  detail,
  playlistTracks,
  trackArtists,
  type Song,
  type Track,
} from '../api/client'

/** Titel-ID → alle Künstler (leer: nur einer, steht schon da) */
export const artistsOfTrack = new SvelteMap<string, string[]>()
/** Titel-ID → aktuelles Cover, nur wo die Adresse aus der Liste veraltet sein kann */
export const coverOfTrack = new SvelteMap<string, string>()
/** Gesperrte Titel, zu denen eine neuere Ausgabe doch eine Vorschau hat */
const previewFound = new SvelteSet<string>()
/** Album-ID → alle Hauptkünstler (leer: nur einer) */
export const artistsOfAlbum = new SvelteMap<string, string[]>()
/** Playlist-ID → ihre Songs, jeder einmal */
export const songsOfPlaylist = new SvelteMap<string, Song[]>()
/** Album-ID → ursprüngliches Datum (leer: keins gefunden) */
export const dateOfAlbum = new SvelteMap<string, string>()
/** Album-ID → Titelanzahl, wo die Liste keine nennt */
export const totalOfAlbum = new SvelteMap<string, number>()

/** Gibt es 30 Sekunden zum Reinhören? */
export const hasPreview = (track: Track) => track.preview || previewFound.has(track.id)

// Wird gerade geladen, damit nichts doppelt angefragt wird
// eslint-disable-next-line svelte/prefer-svelte-reactivity -- die Anzeige hängt nicht daran
const loading = new Set<string>()

/** Fehlende IDs in Häppchen laden, von oben nach unten. */
async function fill<T>(
  name: string,
  ids: string[],
  map: SvelteMap<string, T>,
  size: number,
  load: (ids: string[]) => Promise<void>,
  needed: () => boolean = () => true,
): Promise<void> {
  const missing = [...new Set(ids)].filter((id) => !map.has(id) && !loading.has(name + id))
  for (const id of missing) loading.add(name + id)
  try {
    for (let i = 0; i < missing.length && needed(); i += size) {
      await load(missing.slice(i, i + size)).catch(() => {})
    }
  } finally {
    for (const id of missing) loading.delete(name + id)
  }
}

/** Listen nennen pro Song nur den Hauptkünstler: die Gäste nachladen, bei gesperrten auch Cover und Vorschau. */
export function loadTrackArtists(ids: string[]): Promise<void> {
  return fill('track', ids, artistsOfTrack, 25, async (batch) => {
    const found = await trackArtists(batch)
    for (const id of batch) {
      artistsOfTrack.set(id, found[id]?.artists ?? [])
      const cover = found[id]?.cover
      if (cover) coverOfTrack.set(id, cover)
      if (found[id]?.preview) previewFound.add(id)
    }
  })
}

/** Die Suche nennt bei Gemeinschaftsalben nur den ersten Künstler. */
export function loadAlbumArtists(ids: string[]): Promise<void> {
  return fill('artists', ids, artistsOfAlbum, 50, async (batch) => {
    const found = await albumArtists(batch)
    for (const id of batch) artistsOfAlbum.set(id, found[id] ?? [])
  })
}

/** Für "3/50" auf den Karten: Welche Songs sind in diesen Playlists? */
export function loadPlaylistTracks(ids: string[], needed: () => boolean): Promise<void> {
  const load = async (batch: string[]) => {
    const found = await playlistTracks(batch)
    for (const id of batch) if (found[id]) songsOfPlaylist.set(id, found[id])
  }
  return fill('playlist', ids, songsOfPlaylist, 5, load, needed)
}

/**
 * Neu hochgeladene Alben tragen bei Deezer das Upload-Datum (2026 statt 2016). Das Backend
 * liest das ursprüngliche von der Albumseite. needed: aufhören, sobald die Seite verlassen ist.
 */
export function loadAlbumDates(ids: string[], needed: () => boolean): Promise<void> {
  const load = async (batch: string[]) => {
    const found = await albumDates(batch)
    for (const id of batch) dateOfAlbum.set(id, found[id] ?? '')
  }
  return fill('date', ids, dateOfAlbum, 12, load, needed)
}

/** Auf Künstlerseiten fehlt die Titelanzahl, ohne sie gibt es kein "3/14". */
export function loadAlbumTotal(id: string): Promise<void> {
  return fill('total', [id], totalOfAlbum, 1, async () => {
    const album = await detail('album', id)
    totalOfAlbum.set(id, ('total_tracks' in album && album.total_tracks) || album.tracks.length)
  })
}
