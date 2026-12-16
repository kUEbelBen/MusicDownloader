import { expect, it } from 'vitest'

import { EMPTY, select } from './selection'

const rows = ['a', 'b', 'c', 'd', 'e']
const ids = (s: { ids: ReadonlySet<string> }) => [...s.ids].sort().join('')

it('Klick wählt aus und wieder ab', () => {
  const one = select(EMPTY, rows, 1, false)
  expect(ids(one)).toBe('b')
  expect(ids(select(one, rows, 1, false))).toBe('')
  expect(ids(EMPTY)).toBe('') // das Original bleibt unverändert
})

it('Umschalt-Klick wählt den Bereich, in beide Richtungen', () => {
  const start = select(EMPTY, rows, 3, false)
  expect(ids(select(start, rows, 1, true))).toBe('bcd')
  expect(ids(select(start, rows, 4, true))).toBe('de')
})

it('Umschalt-Klick auf eine gewählte Zeile wählt den Bereich ab', () => {
  let s = select(EMPTY, rows, 0, false)
  s = select(s, rows, 4, true)
  s = select(s, rows, 2, true)
  expect(ids(s)).toBe('ab')
})

it('Umschalt-Klick ohne vorherigen Klick wählt nur die Zeile', () => {
  expect(ids(select(EMPTY, rows, 2, true))).toBe('c')
})
