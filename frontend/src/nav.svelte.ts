/** Wo man gerade ist, samt Zurück-Taste und Scrollposition. */
import { tick } from 'svelte'

import { parseHash, toHash, type Route } from './route'

// Was wir dem Browser zu jedem Eintrag im Verlauf mitgeben
interface Entry {
  depth: number // wie viele eigene Seiten davor liegen
  y: number // Scrollposition beim Verlassen
}

const entry = (): Entry => ({ depth: 0, y: 0, ...(history.state as Partial<Entry> | null) })

class Nav {
  route = $state.raw<Route>(parseHash(location.hash))

  constructor() {
    // Der Browser würde scrollen, bevor die Seite wieder aufgebaut ist
    history.scrollRestoration = 'manual'
    addEventListener('popstate', () => void this.#show(entry().y))
  }

  go(route: Route): void {
    const now = entry()
    if (toHash(route) === toHash(this.route)) {
      scrollTo(0, 0)
      return
    }
    history.replaceState({ ...now, y: scrollY }, '')
    history.pushState({ depth: now.depth + 1, y: 0 }, '', toHash(route))
    void this.#show(0)
  }

  /** Eine Seite zurück. Wurde direkt diese Adresse geöffnet, zur Suche. */
  back(): void {
    if (entry().depth > 0) history.back()
    else this.go({ view: 'search' })
  }

  async #show(y: number): Promise<void> {
    this.route = parseHash(location.hash)
    await tick() // warten, bis Svelte die Seite umgebaut hat
    scrollTo(0, y)
  }
}

export const nav = new Nav()

/**
 * Für Links: Normale Klicks bleiben in der Seite. Mit Strg, Umschalt oder der mittleren
 * Taste macht der Browser wie gewohnt einen neuen Tab auf.
 */
export function followLink(event: MouseEvent, route: Route): void {
  if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  nav.go(route)
}
