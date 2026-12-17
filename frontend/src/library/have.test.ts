import { describe, expect, it } from 'vitest'

import {
  albumHave,
  albumKey,
  badge,
  countBusy,
  countSongs,
  countTracks,
  findDone,
  indexDone,
} from './have'
import { makeDownload, makeTrack } from './testdata'

describe('badge', () => {
  it('Laden hat Vorrang', () => {
    expect(badge(2, 12, 12)).toEqual({ kind: 'busy', count: 2 })
  })
  it('komplett, teilweise, nichts', () => {
    expect(badge(0, 12, 12)).toEqual({ kind: 'all' })
    expect(badge(0, 3, 14)).toEqual({ kind: 'part', have: 3, total: 14 })
    expect(badge(0, 0, 14)).toBeNull()
  })
  it('ohne bekannte Titelanzahl keine Aussage', () => {
    expect(badge(0, 3, null)).toBeNull()
  })
})

describe('albumHave', () => {
  it('zählt nach ID oder nach Name und erstem Künstler', () => {
    const counts = { ids: { '70': 2 }, names: { 'zukunft|huebi': 5 } }
    expect(albumHave(counts, '70', albumKey('Zukunft', 'Huebi, RAF Camora'))).toBe(5)
    expect(albumHave(counts, '70', 'anders|x')).toBe(2)
    expect(albumHave(counts, '1', 'anders|x')).toBe(0)
  })
})

describe('countBusy', () => {
  it('zählt wartende und laufende je Album und Playlist', () => {
    const busy = countBusy([
      makeDownload({ status: 'queued', source: 'playlist:Mix', source_id: '5' }),
      makeDownload({
        status: 'downloading',
        album_id: '71',
        source: 'playlist:Mix',
        source_id: '5',
      }),
      makeDownload({ status: 'done' }),
    ])
    expect(busy.get('album:70')).toBe(1)
    expect(busy.get('album:71')).toBe(1)
    expect(busy.get('playlist:5')).toBe(2)
  })
  it('trennt Playlists mit gleichem Namen', () => {
    const busy = countBusy([
      makeDownload({ status: 'queued', source: 'playlist:Mix', source_id: '5' }),
    ])
    expect(busy.has('playlist:6')).toBe(false)
  })
})

describe('findDone', () => {
  const done = indexDone([makeDownload({ artist: 'Huebi, RAF Camora' })])
  it('findet eine andere Ausgabe mit anderer ID', () => {
    expect(findDone(makeTrack({ id: '99' }), done)).toBeDefined()
  })
  it('auch wenn die Gäste einmal im Namen stehen', () => {
    const other = { id: '99', title: 'DNA (feat. RAF Camora)', album: 'Zukunft (feat. RAF Camora)' }
    expect(findDone(makeTrack(other), done)).toBeDefined()
  })
  it('anderes Album, anderer Künstler oder andere Länge: nicht derselbe', () => {
    expect(findDone(makeTrack({ id: '99', album: 'Best Of' }), done)).toBeUndefined()
    expect(findDone(makeTrack({ id: '99', artists: ['ClockClock'] }), done)).toBeUndefined()
    expect(findDone(makeTrack({ id: '99', duration_ms: 240_000 }), done)).toBeUndefined()
  })
})

describe('countSongs', () => {
  it('zählt nur fertige und doppelte nur einmal', () => {
    const done = indexDone([
      makeDownload(),
      makeDownload({ track_id: '2', title: 'B', status: 'queued' }),
    ])
    const songs = [makeTrack(), makeTrack(), makeTrack({ id: '2', title: 'B' })]
    expect(countSongs(songs, done)).toBe(1)
  })
})

describe('countTracks', () => {
  it('findet Titel über die ID', () => {
    expect(
      countTracks([makeTrack(), makeTrack({ id: '2', title: 'B' })], indexDone([makeDownload()])),
    ).toBe(1)
  })
  it('findet dieselben Songs aus einer anderen Ausgabe des Albums', () => {
    expect(countTracks([makeTrack({ id: '99' })], indexDone([makeDownload()]))).toBe(1)
  })
  it('gleichnamiges Album eines anderen Künstlers zählt nicht', () => {
    const other = makeTrack({ id: '99', artists: ['ClockClock'] })
    expect(countTracks([other], indexDone([makeDownload()]))).toBe(0)
  })
  it('zählt jede Datei nur einmal', () => {
    const items = [makeDownload(), makeDownload({ id: 2, track_id: '2' })]
    expect(countTracks([makeTrack(), makeTrack({ id: '2' })], indexDone(items))).toBe(1)
  })
  it('Fehler zählen nicht, auch wenn der Song früher schon geladen wurde', () => {
    const items = [makeDownload({ id: 2, status: 'error', file_path: null }), makeDownload()]
    expect(countTracks([makeTrack()], indexDone(items))).toBe(1)
    expect(countTracks([makeTrack()], indexDone(items.slice(0, 1)))).toBe(0)
  })
})
