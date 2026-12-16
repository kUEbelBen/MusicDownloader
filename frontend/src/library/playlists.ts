/** Regeln für das Panel "In Playlist herunterladen". */
import type { DownloadRequest, NavidromePlaylist } from '../api/client'

/** Passende Playlists. isNew: Unter diesem Namen gibt es noch keine. */
export function findPlaylists(
  list: NavidromePlaylist[],
  text: string,
): { hits: NavidromePlaylist[]; isNew: boolean } {
  const wanted = text.trim().toLowerCase()
  return {
    hits: list.filter((p) => p.name.toLowerCase().includes(wanted)),
    isNew: wanted !== '' && !list.some((p) => p.name.toLowerCase() === wanted),
  }
}

/** Was da geladen wird, für die Überschrift: "Album", "3 Songs" … */
export function describe({ type, ids }: DownloadRequest): string {
  if (ids) return ids.length === 1 ? '1 Song' : `${ids.length} Songs`
  if (type === 'track') return 'Song'
  return type === 'album' ? 'Album' : 'Alle Titel'
}

/**
 * Kleiner Text neben der Playlist. inside: Songs sind schon drin, dann mit Haken.
 * of: So viele der gefragten Songs sind überhaupt schon geladen.
 */
export function containsLabel(
  playlist: NavidromePlaylist,
  of: number,
  { type, ids }: DownloadRequest,
): { text: string; inside: boolean } {
  const inside = playlist.contains ?? 0
  if (!inside) {
    return { text: playlist.songs === 1 ? '1 Song' : `${playlist.songs} Songs`, inside: false }
  }
  if (type === 'track' && !ids) return { text: 'Schon drin', inside: true }
  const all = inside >= (ids ? ids.length : of)
  return { text: all ? 'Alle schon drin' : `${inside} schon drin`, inside: true }
}
