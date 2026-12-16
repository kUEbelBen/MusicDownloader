/**
 * Adressen der Seite ↔ was gezeigt wird.
 *
 * Alles steht hinter dem "#": Diesen Teil schickt der Browser nicht an den Server, der
 * braucht die Adressen also nicht zu kennen. Neuladen und Lesezeichen funktionieren trotzdem.
 */
import type { DetailKind } from './api/client'

export type Route =
  { view: 'search' | 'library' } | { view: 'detail'; kind: DetailKind; id: string }

const NAMES = { search: '#/', library: '#/bibliothek' } as const

export function toHash(route: Route): string {
  return route.view === 'detail' ? `#/${route.kind}/${route.id}` : NAMES[route.view]
}

export function parseHash(hash: string): Route {
  const detail = /^#\/(album|playlist|artist)\/(\d+)$/.exec(hash)
  if (detail) return { view: 'detail', kind: detail[1] as DetailKind, id: detail[2] }
  if (hash === NAMES.library) return { view: 'library' }
  return { view: 'search' }
}
