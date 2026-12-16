import { expect, it } from 'vitest'

import { countStatus, filterDownloads, genres, shownStatus, sourceLabel } from './filter'
import { makeDownload } from './testdata'

const items = [
  makeDownload({ id: 1, title: 'DNA', genre: 'Hip-Hop/Rap' }),
  makeDownload({ id: 2, title: '2CB', artist: 'RAF Camora', status: 'queued' }),
  makeDownload({ id: 3, title: 'Weg', status: 'error', source: 'playlist:Party' }),
  makeDownload({ id: 4, title: 'Da', album: null, error: 'Datei war bereits vorhanden' }),
]
const ids = (text: string, status: Parameters<typeof filterDownloads>[2] = 'all') =>
  filterDownloads(items, text, status).map((d) => d.id)

it('filtert nach Status', () => {
  expect(ids('')).toEqual([1, 2, 3, 4])
  expect(ids('', 'active')).toEqual([2])
  expect(ids('', 'done')).toEqual([1, 4])
  expect(ids('', 'error')).toEqual([3])
  expect(countStatus(items)).toEqual({ all: 4, active: 1, done: 2, error: 1 })
})

it('sucht in Künstler, Herkunft und Genre, ohne Groß und Klein', () => {
  expect(ids(' raf ')).toEqual([2])
  expect(ids('party')).toEqual([3])
  expect(ids('hip-hop')).toEqual([1])
  expect(ids('raf', 'done')).toEqual([])
})

it('leere Felder werden nicht als "null" gefunden', () => {
  expect(ids('null')).toEqual([])
})

it('"Schon da" ist ein eigener Status', () => {
  expect(items.map(shownStatus)).toEqual(['done', 'queued', 'error', 'dup'])
})

it('Texte', () => {
  expect(genres('Hip-Hop/Rap; Pop Rap')).toEqual(['Hip-Hop/Rap', 'Pop Rap'])
  expect(genres('')).toEqual([])
  expect(genres(null)).toEqual([])
  expect(sourceLabel('playlist:Mix: Teil 2')).toBe('Playlist: Mix: Teil 2')
  expect(sourceLabel(null)).toBe('')
})
