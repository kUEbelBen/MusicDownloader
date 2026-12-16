import { expect, it } from 'vitest'

import { parseHash, toHash, type Route } from './route'

it.each<Route>([
  { view: 'search' },
  { view: 'library' },
  { view: 'detail', kind: 'artist', id: '1419381' },
])('hin und zurück: %j', (route) => {
  expect(parseHash(toHash(route))).toEqual(route)
})

it.each(['', '#', '#/quatsch', '#/einstellungen', '#/album/abc', '#/track/1'])(
  '%j führt zur Suche',
  (hash) => {
    expect(parseHash(hash)).toEqual({ view: 'search' })
  },
)
