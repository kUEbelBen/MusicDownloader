/**
 * Probehören: 30 Sekunden von Deezer, oder der ganze Song von YouTube (derselbe Treffer
 * wie beim Download). Es gibt genau einen Player für die ganze Seite.
 */
import { prepareSong, previewUrl, songUrl, type ListenInfo, type Track } from '../api/client'
import { hasPreview } from '../library/extras.svelte'
import { messageOf, toast } from '../toasts.svelte'

export type Mode = 'preview' | 'full'

const VOLUME_KEY = 'md_volume' // wie im alten Downloader, die Lautstärke bleibt erhalten

class Player {
  track = $state.raw<Track | null>(null)
  mode = $state<Mode>('preview')
  /** Der ganze Song wird gerade geholt */
  loading = $state(false)
  paused = $state(true)
  time = $state(0)
  duration = $state(0)
  volume = $state(1)
  muted = $state(false)
  /** Welches YouTube-Video zu hören ist */
  info = $state.raw<ListenInfo | null>(null)

  /** iPhone und iPad lassen die Lautstärke nur über die Tasten ändern. */
  readonly volumeAdjustable: boolean

  #audio = new Audio()
  // Wird bei jedem neuen Song erhöht. Wer nach dem Laden eine alte Nummer hat, wurde
  // inzwischen überholt: Der zuletzt angetippte Song gewinnt.
  #request = 0

  constructor() {
    const audio = this.#audio
    const probe = new Audio()
    probe.volume = 0.5
    this.volumeAdjustable = probe.volume === 0.5
    audio.volume = storedVolume()
    this.volume = audio.volume

    for (const event of ['play', 'pause', 'ended']) {
      audio.addEventListener(event, () => (this.paused = audio.paused))
    }
    for (const event of ['timeupdate', 'durationchange', 'emptied']) {
      audio.addEventListener(event, () => {
        this.time = audio.currentTime
        this.duration = Number.isFinite(audio.duration) ? audio.duration : 0
      })
    }
    audio.addEventListener('volumechange', () => {
      this.volume = audio.volume
      this.muted = audio.muted
      if (!audio.muted) storeVolume(audio.volume)
    })
    audio.addEventListener('error', () => {
      // Ohne src meldet der Browser auch einen Fehler, der ist keiner
      if (!this.track || this.loading || !audio.getAttribute('src')) return
      this.paused = true
      toast(
        this.mode === 'preview'
          ? 'Vorschau ließ sich nicht abspielen'
          : 'Song ließ sich nicht abspielen',
        true,
      )
    })
  }

  /** Läuft oder lädt dieser Song gerade? Für das Symbol an der Songzeile. */
  isPlaying(id: string): boolean {
    return this.track?.id === id && (!this.paused || this.loading)
  }

  /** Knopf an der Songzeile: Vorschau starten, beim laufenden Song Pause oder weiter. */
  tap(track: Track): void {
    if (this.track?.id === track.id) this.toggle()
    else if (hasPreview(track)) this.#preview(track)
    else void this.full(track)
  }

  toggle(): void {
    if (!this.track || this.loading) return
    if (this.#audio.paused) this.#play()
    else this.#audio.pause()
  }

  /** Den ganzen Song holen und abspielen. Klappt das nicht, wieder die Vorschau. */
  async full(track: Track): Promise<void> {
    const request = this.#begin(track, 'full')
    this.loading = true
    try {
      const info = await prepareSong(track.id)
      if (request !== this.#request) return
      this.info = info
      this.loading = false
      this.#audio.src = songUrl(track.id)
      this.#play()
    } catch (error) {
      if (request !== this.#request) return
      toast(messageOf(error), true)
      if (hasPreview(track)) this.#preview(track)
      else this.stop()
    }
  }

  seek(seconds: number): void {
    if (!this.duration) return
    this.#audio.currentTime = seconds
    this.time = seconds
  }

  setVolume(volume: number): void {
    this.#audio.volume = volume
    this.#audio.muted = volume === 0
  }

  toggleMute(): void {
    const audio = this.#audio
    if (audio.muted || audio.volume === 0) {
      audio.muted = false
      if (audio.volume === 0) audio.volume = 0.5
    } else {
      audio.muted = true
    }
  }

  stop(): void {
    this.#request++
    this.#clear()
    this.track = null
  }

  #preview(track: Track): void {
    this.#begin(track, 'preview')
    this.#audio.src = previewUrl(track.id)
    this.#play()
  }

  #begin(track: Track, mode: Mode): number {
    this.#clear()
    this.track = track
    this.mode = mode
    return ++this.#request
  }

  #clear(): void {
    this.#audio.pause()
    this.#audio.removeAttribute('src')
    this.#audio.load() // wirft den alten Song aus dem Speicher
    this.info = null
    this.loading = false
    this.paused = true
    this.time = 0
    this.duration = 0
  }

  #play(): void {
    // Safari verlangt nach dem Warten manchmal einen neuen Tipp. Dann bleibt der Song
    // angehalten, und die Leiste zeigt den Abspielen-Knopf.
    this.#audio.play().catch(() => (this.paused = this.#audio.paused))
  }
}

function storedVolume(): number {
  try {
    const value = parseFloat(localStorage.getItem(VOLUME_KEY) ?? '')
    return value >= 0 && value <= 1 ? value : 1
  } catch {
    return 1 // z. B. privates Fenster
  }
}

function storeVolume(volume: number): void {
  try {
    localStorage.setItem(VOLUME_KEY, String(volume))
  } catch {
    // dann gilt sie nur bis zum Neuladen
  }
}

export const player = new Player()
