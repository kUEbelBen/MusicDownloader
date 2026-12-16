/** Kurze Meldungen am unteren Rand. Überall aufrufbar: toast('Gespeichert') */

export interface Toast {
  id: number
  text: string
  error: boolean
}

let nextId = 1
export const toasts = $state<Toast[]>([])

export function toast(text: string, error = false): void {
  const id = nextId++
  toasts.push({ id, text, error })
  // Fehler bleiben länger stehen, man will sie lesen können
  setTimeout(() => dismiss(id), error ? 6000 : 3500)
}

export function dismiss(id: number): void {
  const index = toasts.findIndex((t) => t.id === id)
  if (index >= 0) toasts.splice(index, 1)
}

/** Aus einer Ausnahme einen Text zum Anzeigen machen. */
export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : 'Das hat nicht geklappt.'
}
