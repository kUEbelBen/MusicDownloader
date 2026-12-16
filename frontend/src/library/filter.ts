/** Regeln für die Bibliothek: filtern, zählen, Texte. */
import type { Download } from '../api/client'
import { isActive } from './have'

export type StatusFilter = 'all' | 'active' | 'done' | 'error'

/** "dup": fertig, aber nichts geladen, die Datei lag schon da. Steht bei "done" in error. */
export type Shown = Download['status'] | 'dup'

export const STATUS_LABEL: Record<Shown, string> = {
  queued: 'Wartet',
  downloading: 'Lädt',
  done: 'Fertig',
  error: 'Fehler',
  dup: 'Schon da',
}

export function shownStatus(d: Download): Shown {
  return d.status === 'done' && d.error ? 'dup' : d.status
}

function matchesStatus(d: Download, status: StatusFilter): boolean {
  if (status === 'all') return true
  return status === 'active' ? isActive(d) : d.status === status
}

/** text wird in Titel, Künstler, Album, Herkunft und Genres gesucht. */
export function filterDownloads(items: Download[], text: string, status: StatusFilter): Download[] {
  const wanted = text.trim().toLowerCase()
  return items.filter((d) => {
    if (!matchesStatus(d, status)) return false
    if (!wanted) return true
    return [d.title, d.artist, d.album, d.source, d.genre].join(' ').toLowerCase().includes(wanted)
  })
}

export function countStatus(items: Download[]): Record<StatusFilter, number> {
  const count = (status: StatusFilter) => items.filter((d) => matchesStatus(d, status)).length
  return { all: items.length, active: count('active'), done: count('done'), error: count('error') }
}

/** "Hip-Hop/Rap; Pop Rap" → ["Hip-Hop/Rap", "Pop Rap"] */
export function genres(genre: string | null): string[] {
  return (genre ?? '')
    .split(';')
    .map((g) => g.trim())
    .filter(Boolean)
}

const SOURCES: Record<string, string> = { playlist: 'Playlist', album: 'Album', artist: 'Künstler' }

/** "playlist:Mix" → "Playlist: Mix" */
export function sourceLabel(source: string | null): string {
  return (source ?? '').replace(/^(\w+):/, (_, kind: string) =>
    SOURCES[kind] ? `${SOURCES[kind]}: ` : '',
  )
}
