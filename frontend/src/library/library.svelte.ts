/**
 * Live-Stand der Downloads: Was ist da, was lädt gerade? Fragt das Backend regelmäßig
 * und gibt Änderungen an alle Karten und Songzeilen weiter.
 */
import {
  downloads,
  startDownload,
  type Download,
  type DownloadRequest,
  type DownloadsState,
} from '../api/client'
import { messageOf, toast } from '../toasts.svelte'
import { alreadyThere, newEvents } from './events'
import { countBusy, indexDone } from './have'

const FAST = 1500 // solange etwas lädt
const SLOW = 10_000

class Library {
  // $state.raw: Die Liste wird immer als Ganzes ersetzt. Svelte muss deshalb nicht jeden
  // der vielen Einträge einzeln überwachen.
  items = $state.raw<Download[]>([])
  albums = $state.raw<DownloadsState['albums']>({ ids: {}, names: {} })
  active = $state(0)

  /** Neuester Eintrag je Titel. Die Liste kommt schon mit dem neuesten zuerst. */
  byTrack = $derived.by(() => {
    // eslint-disable-next-line svelte/prefer-svelte-reactivity -- wird jedes Mal neu gebaut
    const map = new Map<string, Download>()
    for (const d of this.items) if (!map.has(d.track_id)) map.set(d.track_id, d)
    return map
  })
  busy = $derived(countBusy(this.items))
  done = $derived(indexDone(this.items))

  #timer: ReturnType<typeof setTimeout> | undefined
  #lastEvent: number | null = null
  // Wird bei jedem Start, Stopp und Abruf erhöht. Eine ältere Antwort erkennt daran, dass
  // sie überholt ist, z. B. wenn man sich inzwischen abgemeldet hat.
  #run = 0

  start(): void {
    void this.refresh()
  }

  stop(): void {
    this.#run++
    clearTimeout(this.#timer)
    this.items = []
    this.albums = { ids: {}, names: {} }
    this.active = 0
    this.#lastEvent = null
  }

  async refresh(): Promise<void> {
    const run = ++this.#run
    clearTimeout(this.#timer)
    try {
      const state = await downloads()
      if (run !== this.#run) return
      this.#announce(state)
      this.items = state.items
      this.albums = state.albums
      this.active = state.active
    } catch {
      // Server kurz weg: beim nächsten Mal wieder
    }
    if (run !== this.#run) return
    this.#timer = setTimeout(() => void this.refresh(), this.active ? FAST : SLOW)
  }

  #announce(state: DownloadsState): void {
    const before = this.#lastEvent === null ? null : this.items
    const { show, last } = newEvents(state.events, this.#lastEvent)
    this.#lastEvent = last
    for (const event of show) toast(event.msg, event.error)
    for (const d of alreadyThere(before, state.items)) {
      toast(`„${d.title}“ nicht neu geladen: ${d.error}`, true)
    }
  }

  /** Herunterladen. true, wenn der Server den Auftrag angenommen hat. */
  async download(request: DownloadRequest): Promise<boolean> {
    try {
      const r = await startDownload(request)
      const what = r.type === 'track' ? `„${r.title}“` : `${r.queued} Titel aus „${r.title}“`
      if (r.add_to) {
        toast(
          r.queued
            ? `${what} in der Warteschlange – kommt danach in „${r.add_to}“`
            : `Schon heruntergeladen – wird zu „${r.add_to}“ hinzugefügt`,
        )
      } else {
        if (r.queued) toast(`${what} in der Warteschlange`)
        if (r.skipped) toast(`${r.skipped} Titel bereits vorhanden – übersprungen`)
      }
      await this.refresh()
      return true
    } catch (error) {
      toast(messageOf(error), true)
      return false
    }
  }
}

export const library = new Library()
