/**
 * Regeln für "Was ist schon da?": die Marken auf den Karten ("Vorhanden", "3/14",
 * "Lädt") und die Zählung in der Album-Ansicht.
 */
import type { Download, DownloadsState, Track } from '../api/client'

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

/**
 * In der Album-Ansicht genau zählen: Wie viele dieser Titel sind schon da?
 *
 * Ein Titel zählt, wenn seine ID geladen ist, oder wenn es ihn in einer anderen Ausgabe
 * desselben Albums gibt: gleicher Albumname, gleicher Titel UND gleicher Künstler. (Ohne
 * den Künstler zählte "Out Of The Dark" von RAF Camora für ClockClocks gleichnamige EP.)
 * Jede Datei zählt nur einmal, auch wenn zwei Titel auf sie zeigen.
 */
export function countTracks(tracks: Track[], items: Download[]): number {
  const key = (album: string | null, title: string, artist: string) =>
    `${album ?? ''}|${title}|${artist}`.toLowerCase()

  const byId = new Map<string, string>()
  const byName = new Map<string, string>()
  for (const d of items) {
    if (d.status !== 'done' || !d.file_path) continue
    if (!byId.has(d.track_id)) byId.set(d.track_id, d.file_path)
    for (const artist of d.artist.split(', '))
      byName.set(key(d.album, d.title, artist), d.file_path)
  }

  const files = new Set<string>()
  for (const t of tracks) {
    const path =
      byId.get(t.id) ??
      t.artists.map((artist) => byName.get(key(t.album, t.title, artist))).find(Boolean)
    if (path) files.add(path)
  }
  return files.size
}
