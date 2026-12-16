import { expect, it } from 'vitest'

import { countReleases, filterReleases, newestFirst } from './releases'
import { makeAlbum } from './testdata'

const list = [
  makeAlbum({ id: 'a', release_type: 'album', release_date: '2026-05-01' }),
  makeAlbum({ id: 's', release_type: 'single', release_date: '2024-01-01' }),
  makeAlbum({ id: 'e', release_type: 'ep', release_date: '2025-01-01' }),
  makeAlbum({ id: 'x', release_type: null, release_date: '' }),
]
const ids = (albums: typeof list) => albums.map((a) => a.id).join('')

it('EPs zählen zu den Singles, Unbekanntes zu den Alben', () => {
  expect(ids(filterReleases(list, 'all'))).toBe('asex')
  expect(ids(filterReleases(list, 'album'))).toBe('ax')
  expect(ids(filterReleases(list, 'single'))).toBe('se')
  expect(countReleases(list)).toEqual({ all: 4, album: 2, single: 2 })
})

it('sortiert nach dem ursprünglichen Datum', () => {
  expect(ids(newestFirst(list, new Map()))).toBe('aesx')
  // "a" wurde 2026 neu hochgeladen, ist aber von 2016. Leer heißt: keins gefunden.
  const dates = new Map([
    ['a', '2016-01-01'],
    ['e', ''],
  ])
  expect(ids(newestFirst(list, dates))).toBe('esax')
})
