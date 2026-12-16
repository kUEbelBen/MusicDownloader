import { expect, it } from 'vitest'

import { containsLabel, describe, findPlaylists } from './playlists'

const list = [
  { id: '1', name: 'Party', songs: 12 },
  { id: '2', name: 'Party 2026', songs: 1, contains: 3 },
]

it('sucht und erkennt neue Namen', () => {
  expect(findPlaylists(list, '').hits).toHaveLength(2)
  expect(findPlaylists(list, '').isNew).toBe(false)
  expect(findPlaylists(list, ' party ')).toEqual({ hits: list, isNew: false })
  expect(findPlaylists(list, 'part').isNew).toBe(true)
})

it('beschreibt, was geladen wird', () => {
  expect(describe({ type: 'track', id: '1' })).toBe('Song')
  expect(describe({ type: 'playlist', id: '1' })).toBe('Alle Titel')
  expect(describe({ type: 'album', id: '1', ids: ['1'] })).toBe('1 Song')
  expect(describe({ type: 'album', id: '1', ids: ['1', '2'] })).toBe('2 Songs')
})

it('sagt, wie viel schon drin ist', () => {
  const label = (i: number, of: number, request: Parameters<typeof containsLabel>[2]) =>
    containsLabel(list[i], of, request).text
  expect(label(0, 3, { type: 'album', id: '1' })).toBe('12 Songs')
  expect(label(1, 1, { type: 'track', id: '1' })).toBe('Schon drin')
  expect(label(1, 3, { type: 'album', id: '1' })).toBe('Alle schon drin')
  expect(label(1, 5, { type: 'album', id: '1' })).toBe('3 schon drin')
  // Bei einer Auswahl zählt, was ausgewählt ist, nicht was davon geladen ist
  expect(label(1, 3, { type: 'album', id: '1', ids: ['1', '2', '3', '4'] })).toBe('3 schon drin')
})
