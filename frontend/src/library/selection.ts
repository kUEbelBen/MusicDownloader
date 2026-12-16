/** Auswahl von Songs in Album und Playlist. */

export interface Selection {
  ids: ReadonlySet<string>
  /** Zeile des letzten Klicks, Ausgangspunkt für den Umschalt-Klick */
  last: number | null
}

export const EMPTY: Selection = { ids: new Set(), last: null }

/**
 * Klick auf Zeile index. Mit Umschalt-Taste bekommen alle Zeilen zwischen dem letzten Klick
 * und dieser denselben Zustand, den die angeklickte Zeile dabei bekommt.
 */
export function select(
  selection: Selection,
  rows: string[],
  index: number,
  shift: boolean,
): Selection {
  const ids = new Set(selection.ids)
  const on = !ids.has(rows[index])
  const from = shift && selection.last !== null ? selection.last : index
  const [start, end] = [Math.min(from, index), Math.max(from, index)]
  for (const id of rows.slice(start, end + 1)) {
    if (on) ids.add(id)
    else ids.delete(id)
  }
  return { ids, last: index }
}
