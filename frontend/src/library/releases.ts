/** Schalter Alben / Singles und die Reihenfolge auf der Künstlerseite. */
import type { Album } from '../api/client'

export type ReleaseFilter = 'all' | 'album' | 'single'

export const RELEASE_LABEL = { album: 'Album', single: 'Single', ep: 'EP' } as const

/** EPs zählen zu den Singles. */
const isSingle = (a: Album) => a.release_type === 'single' || a.release_type === 'ep'

export function filterReleases(albums: Album[], filter: ReleaseFilter): Album[] {
  if (filter === 'all') return albums
  return albums.filter((a) => isSingle(a) === (filter === 'single'))
}

export function countReleases(albums: Album[]): Record<ReleaseFilter, number> {
  const single = albums.filter(isSingle).length
  return { all: albums.length, album: albums.length - single, single }
}

/** Neueste zuerst, mit den nachgeladenen ursprünglichen Daten, wo es sie gibt. */
export function newestFirst(albums: Album[], dates: ReadonlyMap<string, string>): Album[] {
  const date = (a: Album) => dates.get(a.id) || a.release_date
  return [...albums].sort((x, y) => date(y).localeCompare(date(x)))
}
