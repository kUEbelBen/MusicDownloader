import { expect, it } from 'vitest'

import { coverUrl, duration, isDeezerLink } from './format'

it('duration', () => {
  expect(duration(178_000)).toBe('2:58')
  expect(duration(3_605_000)).toBe('60:05')
  expect(duration(null)).toBe('')
})

it.each([
  ['https://www.deezer.com/de/album/123', true],
  ['https://link.deezer.com/s/abc', true],
  ['https://deezer.page.link/abc', true],
  ['deezer', false],
  ['RAF Camora', false],
])('isDeezerLink(%j) = %s', (text, expected) => {
  expect(isDeezerLink(text)).toBe(expected)
})

it('coverUrl ändert nur die Größe in Deezer-Adressen', () => {
  const base = 'https://cdn-images.dzcdn.net/images/cover/abc'
  expect(coverUrl(`${base}/1000x1000-000000-80-0-0.jpg`, 120)).toBe(
    `${base}/120x120-000000-80-0-0.jpg`,
  )
  expect(coverUrl('https://anders.test/bild.jpg', 120)).toBe('https://anders.test/bild.jpg')
})
