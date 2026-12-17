import { describe, expect, it } from 'vitest'

import { albumHave, albumKey, badge, countBusy, countTracks } from './have'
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

describe('countTracks', () => {
  it('findet Titel über die ID', () => {
    expect(countTracks([makeTrack(), makeTrack({ id: '2', title: 'B' })], [makeDownload()])).toBe(1)
  })
  it('findet dieselben Songs aus einer anderen Ausgabe des Albums', () => {
    expect(countTracks([makeTrack({ id: '99' })], [makeDownload()])).toBe(1)
  })
  it('gleichnamiges Album eines anderen Künstlers zählt nicht', () => {
    const other = makeTrack({ id: '99', artists: ['ClockClock'] })
    expect(countTracks([other], [makeDownload()])).toBe(0)
  })
  it('zählt jede Datei nur einmal', () => {
    const items = [makeDownload(), makeDownload({ id: 2, track_id: '2' })]
    expect(countTracks([makeTrack(), makeTrack({ id: '2' })], items)).toBe(1)
  })
  it('Fehler zählen nicht, auch wenn der Song früher schon geladen wurde', () => {
    const items = [makeDownload({ id: 2, status: 'error', file_path: null }), makeDownload()]
    expect(countTracks([makeTrack()], items)).toBe(1)
    expect(countTracks([makeTrack()], items.slice(0, 1))).toBe(0)
  })
})
