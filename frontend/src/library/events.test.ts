import { describe, expect, it } from 'vitest'

import { alreadyThere, newEvents } from './events'
import { makeDownload } from './testdata'

const event = (id: number) => ({ id, msg: `Meldung ${id}`, error: false })

describe('newEvents', () => {
  it('merkt sich beim ersten Laden nur, was da ist', () => {
    expect(newEvents([event(3), event(4)], null)).toEqual({ show: [], last: 4 })
  })
  it('zeigt danach nur Neues', () => {
    expect(newEvents([event(4), event(5)], 4)).toEqual({ show: [event(5)], last: 5 })
    expect(newEvents([event(4), event(5)], 5)).toEqual({ show: [], last: 5 })
  })
  it('zeigt nach einem Neustart des Servers auch kleine Nummern', () => {
    expect(newEvents([event(1)], 5)).toEqual({ show: [event(1)], last: 1 })
  })
})

describe('alreadyThere', () => {
  it('meldet nur Downloads, die eben noch liefen', () => {
    const before = [makeDownload({ status: 'downloading' }), makeDownload({ id: 2 })]
    const now = [
      makeDownload({ error: 'Datei war bereits vorhanden' }),
      makeDownload({ id: 2, error: 'Datei war bereits vorhanden' }),
    ]
    expect(alreadyThere(before, now).map((d) => d.id)).toEqual([1])
  })
  it('meldet auch, was zwischen zwei Abrufen angefangen und geendet hat', () => {
    const now = [makeDownload({ id: 7, error: 'Datei war bereits vorhanden' })]
    expect(alreadyThere([], now)).toHaveLength(1)
    expect(alreadyThere(null, now)).toEqual([])
  })
})
