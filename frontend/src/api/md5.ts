/**
 * MD5-Prüfsumme eines Textes, als 32 Hex-Zeichen.
 *
 * Navidrome (Subsonic-Schnittstelle) erwartet beim Login nicht das Passwort,
 * sondern md5(Passwort + Salt). Browser können MD5 nicht von Haus aus
 * (crypto.subtle kennt nur die sicheren SHA-Verfahren), deshalb hier selbst
 * gerechnet.
 *
 * MD5 gilt heute als unsicher. Hier ist das in Ordnung: Wir verlangen es
 * nicht, Navidrome verlangt es, und das Passwort selbst verlässt den Browser nie.
 */

// Um wie viele Bits in jedem der 64 Schritte gedreht wird
const SHIFTS = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21]

// 64 feste Konstanten aus der MD5-Beschreibung (abgeleitet von der Sinusfunktion)
const K = Array.from(
  { length: 64 },
  (_, i) => Math.floor(Math.abs(Math.sin(i + 1)) * 2 ** 32) >>> 0,
)

export function md5(text: string): string {
  const bytes = new TextEncoder().encode(text)
  const n = bytes.length

  // Nachricht in 32-Bit-Wörter packen und auf ein Vielfaches von 64 Bytes auffüllen:
  // ein 1-Bit (0x80), Nullen, am Ende die Länge in Bits.
  const words = new Uint32Array((((n + 8) >> 6) + 1) * 16)
  for (let i = 0; i < n; i++) words[i >> 2] |= bytes[i] << ((i % 4) * 8)
  words[n >> 2] |= 0x80 << ((n % 4) * 8)
  words[words.length - 2] = n * 8

  let a0 = 0x67452301
  let b0 = 0xefcdab89
  let c0 = 0x98badcfe
  let d0 = 0x10325476

  // Jeder Block von 16 Wörtern durchläuft 64 Schritte in 4 Runden.
  for (let offset = 0; offset < words.length; offset += 16) {
    let a = a0
    let b = b0
    let c = c0
    let d = d0
    for (let i = 0; i < 64; i++) {
      let f: number
      let g: number
      if (i < 16) {
        f = (b & c) | (~b & d)
        g = i
      } else if (i < 32) {
        f = (d & b) | (~d & c)
        g = (5 * i + 1) % 16
      } else if (i < 48) {
        f = b ^ c ^ d
        g = (3 * i + 5) % 16
      } else {
        f = c ^ (b | ~d)
        g = (7 * i) % 16
      }
      f = (f + a + K[i] + words[offset + g]) >>> 0
      a = d
      d = c
      c = b
      const s = SHIFTS[(i >> 4) * 4 + (i % 4)]
      b = (b + ((f << s) | (f >>> (32 - s)))) >>> 0
    }
    a0 = (a0 + a) >>> 0
    b0 = (b0 + b) >>> 0
    c0 = (c0 + c) >>> 0
    d0 = (d0 + d) >>> 0
  }

  // Ergebnis als Hex, jedes Wort mit dem niedrigsten Byte zuerst
  return [a0, b0, c0, d0]
    .map((word) =>
      [0, 1, 2, 3].map((k) => ((word >>> (k * 8)) & 0xff).toString(16).padStart(2, '0')).join(''),
    )
    .join('')
}
