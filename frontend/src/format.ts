/** Kleine Helfer für Anzeigen, ohne eigene Daten. */

/** 180000 → "3:00" */
export function duration(ms: number | null): string {
  if (!ms) return ''
  const s = Math.round(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** Ist das ein Link zu Deezer statt eines Suchworts? */
export function isDeezerLink(text: string): boolean {
  return /deezer\.com\/|deezer\.page\.link\//.test(text.trim())
}

/**
 * Deezer liefert Cover mit 1000 × 1000 Pixeln. Die Größe steht in der Adresse, für kleine
 * Bilder fragen wir eine kleinere an. Andere Adressen bleiben, wie sie sind.
 */
export function coverUrl(url: string, size: number): string {
  return url.replace(/\/\d+x\d+(-[^/]+)$/, `/${size}x${size}$1`)
}
