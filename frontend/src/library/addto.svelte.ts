/** Welches "In Playlist"-Panel gerade offen ist. Songzeilen öffnen es, App.svelte zeigt es. */
import type { DownloadRequest } from '../api/client'

export const addTo = $state<{ request: DownloadRequest | null; onDone?: () => void }>({
  request: null,
})

/** onDone: wenn der Auftrag angenommen ist, z. B. um die Auswahl aufzuheben */
export function openAddTo(request: DownloadRequest, onDone?: () => void): void {
  addTo.request = request
  addTo.onDone = onDone
}

export function closeAddTo(): void {
  addTo.request = null
  addTo.onDone = undefined
}
