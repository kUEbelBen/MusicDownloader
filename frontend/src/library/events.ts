/** Welche Meldungen aus dem Hintergrund sind neu? */
import type { Download, DownloadsState } from '../api/client'
import { isActive } from './have'

type Event = DownloadsState['events'][number]

/**
 * last ist die Nummer der zuletzt gezeigten Meldung, null beim ersten Laden: Dann wird nur
 * gemerkt, sonst käme beim Öffnen der Seite alles Alte noch einmal.
 *
 * Nach einem Neustart zählt der Server wieder ab 1. Sind alle Nummern kleiner als die
 * gemerkte, gelten sie deshalb als neu.
 */
export function newEvents(events: Event[], last: number | null): { show: Event[]; last: number } {
  const highest = Math.max(0, ...events.map((e) => e.id))
  if (last === null) return { show: [], last: highest }
  const since = highest < last ? 0 : last
  return { show: events.filter((e) => e.id > since), last: highest }
}

/**
 * Downloads, die seit dem letzten Abruf als "Datei war schon da" geendet sind. Das geht oft
 * so schnell, dass man sie nie laufen sieht, deshalb zählen auch ganz neue Einträge.
 * before ist null beim ersten Laden, dann ist nichts davon eine Neuigkeit.
 */
export function alreadyThere(before: Download[] | null, now: Download[]): Download[] {
  if (!before) return []
  const finished = new Set(before.filter((d) => !isActive(d)).map((d) => d.id))
  return now.filter((d) => !finished.has(d.id) && d.status === 'done' && d.error)
}
