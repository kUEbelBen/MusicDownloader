/**
 * Regeln für "Was ist schon da?": die Marken auf den Karten ("Vorhanden", "3/14",
 * "Lädt") und die Zählung in der Album-Ansicht.
 */
import type { Download, DownloadsState, Song } from '../api/client'

/** Marke auf einer Karte. null = nichts anzeigen. */
export type Badge =
  | { kind: 'busy'; count: number }
  | { kind: 'all' }
  | { kind: 'part'; have: number; total: number }
  | null

export const isActive = (d: Download) => d.status === 'queued' || d.status === 'downloading'

/**
 * "albumname|erster künstler", so zählt auch das Backend. Damit werden ältere
 * Downloads ohne Album-ID und andere Ausgaben desselben Albums gefunden.
 */
export function albumKey(title: string, artists: string): string {
  return `${title.toLowerCase()}|${artists.split(', ')[0].toLowerCase()}`
}

/** Wie viele Titel dieses Albums sind geladen? */
export function albumHave(counts: DownloadsState['albums'], id: string, key: string): number {
  return Math.max(counts.ids[id] ?? 0, counts.names[key] ?? 0)
}

/**
 * Laufende Downloads je Album ("album:12") und je Playlist ("playlist:34"). Immer nach der
 * Deezer-ID, nicht nach dem Namen: Viele Playlists heißen gleich, z. B. "Frenchcore Top 50".
 */
export function countBusy(items: Download[]): Map<string, number> {
  const busy = new Map<string, number>()
  const add = (key: string) => busy.set(key, (busy.get(key) ?? 0) + 1)
  for (const d of items) {
    if (!isActive(d)) continue
    if (d.album_id) add(`album:${d.album_id}`)
    if (d.source_id && d.source?.startsWith('playlist:')) add(`playlist:${d.source_id}`)
  }
  return busy
}

/** Laden hat Vorrang vor "Vorhanden" und "3/14". */
export function badge(busy: number, have: number, total: number | null): Badge {
  if (busy) return { kind: 'busy', count: busy }
  if (!have || !total) return null
  return have >= total ? { kind: 'all' } : { kind: 'part', have, total }
}

// Gäste im Namen, z. B. "Song (feat. X)". Mal nennt Deezer sie dort, mal nicht
const FEAT = /\s*[([](?:feat\.?|ft\.?|featuring|with)\s[^)\]]*[)\]]/gi
const plain = (text: string | null) => (text ?? '').replace(FEAT, '').trim().toLowerCase()

/** Fertige Songs, schnell zu finden: nach Deezer-ID und nach Album, Titel und Künstler. */
export interface DoneSongs {
  ids: Map<string, Download>
  names: Map<string, Download[]>
}

/**
 * Denselben Song gibt es bei Deezer oft mehrmals mit verschiedenen IDs, z. B. eine alte,
 * gesperrte und eine neue Ausgabe. Gleiches Album, gleicher Titel UND gleicher Künstler
 * gilt deshalb auch als derselbe, er bekäme auch dieselbe Datei. (Ohne den Künstler zählte
 * "Out Of The Dark" von RAF Camora für ClockClocks gleichnamige EP.) Auch die Länge muss
 * passen: "Song" und "Song (feat. X)" können auf einem Album zwei verschiedene sein.
 * Auf einem anderen Album entsteht eine eigene Datei, das zählt nicht.
 */
function nameKeys(album: string | null, title: string, artists: string[]): string[] {
  const start = `${plain(album)}|${plain(title)}|`
  return artists.map((artist) => start + artist.toLowerCase())
}

/** Unbekannte Längen (ältere Einträge) gelten als passend. */
const sameLength = (a: number | null, b: number | null) => !a || !b || Math.abs(a - b) <= 5000

/** Die Liste kommt mit dem neuesten Eintrag zuerst, der neueste gewinnt. */
export function indexDone(items: Download[]): DoneSongs {
  const done: DoneSongs = { ids: new Map(), names: new Map() }
  for (const d of items) {
    if (d.status !== 'done' || !d.file_path) continue
    if (!done.ids.has(d.track_id)) done.ids.set(d.track_id, d)
    for (const key of nameKeys(d.album, d.title, d.artist.split(', '))) {
      const same = done.names.get(key)
      if (same) same.push(d)
      else done.names.set(key, [d])
    }
  }
  return done
}

/** Der Eintrag zu diesem Song, wenn er schon geladen ist, auch in einer anderen Ausgabe. */
export function findDone(song: Song, done: DoneSongs): Download | undefined {
  const byId = done.ids.get(song.id)
  if (byId) return byId
  for (const key of nameKeys(song.album, song.title, song.artists)) {
    const found = done.names.get(key)?.find((d) => sameLength(d.duration_ms, song.duration_ms))
    if (found) return found
  }
  return undefined
}

/** Wie viele Songs dieser Playlist sind da? So viele Häkchen zeigt auch die Songliste. */
export function countSongs(songs: Song[], done: DoneSongs): number {
  const found = songs.filter((song) => findDone(song, done))
  return new Set(found.map((song) => song.id)).size
}

/**
 * Wie viele Titel dieses Albums sind da? Jede Datei zählt nur einmal, auch wenn zwei
 * Titel auf sie zeigen.
 */
export function countTracks(tracks: Song[], done: DoneSongs): number {
  return new Set(tracks.map((t) => findDone(t, done)?.file_path).filter(Boolean)).size
}
