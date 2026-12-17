<script lang="ts">
  import { clearErrors, removeDownload, retryDownload, type Download } from '../api/client'
  import ConfirmSheet from '../components/ConfirmSheet.svelte'
  import LibraryRow from '../components/LibraryRow.svelte'
  import { countStatus, filterDownloads, type StatusFilter } from '../library/filter'
  import { library } from '../library/library.svelte'
  import { messageOf, toast } from '../toasts.svelte'

  // Löschen dürfen nur Admins, die Bibliothek gehört allen
  let { isAdmin }: { isAdmin: boolean } = $props()

  const FILTERS: { value: StatusFilter; label: string }[] = [
    { value: 'all', label: 'Alle' },
    { value: 'active', label: 'Laufend' },
    { value: 'done', label: 'Fertig' },
    { value: 'error', label: 'Fehler' },
  ]

  let text = $state('')
  let status = $state<StatusFilter>('all')
  let asking = $state.raw<Download | null>(null)

  const counts = $derived(countStatus(library.items))
  const shown = $derived(filterDownloads(library.items, text, status))

  /** Anfrage schicken, Fehler melden, danach den neuen Stand holen */
  async function run(action: () => Promise<unknown>) {
    try {
      await action()
    } catch (error) {
      toast(messageOf(error), true)
    }
    await library.refresh()
  }

  function remove(d: Download) {
    // Nur wenn eine Datei auf der Festplatte verschwindet, vorher fragen
    if (d.status === 'done' && d.file_path) asking = d
    else void run(() => reallyRemove(d, false))
  }

  async function reallyRemove(d: Download, deleteFile: boolean) {
    const result = await removeDownload(d.id, deleteFile)
    if (result.cancelled) toast(`„${d.title}“ abgebrochen`)
    else if (deleteFile) {
      toast(result.files ? 'Song gelöscht' : 'Eintrag entfernt. Die Datei war schon nicht mehr da.')
    }
  }
</script>

<h1>Bibliothek</h1>

<input
  bind:value={text}
  type="search"
  autocomplete="off"
  aria-label="Bibliothek durchsuchen"
  placeholder="Titel, Künstler, Album oder Genre"
/>

<div class="filters">
  <div class="tabs" role="group" aria-label="Status">
    {#each FILTERS as { value, label } (value)}
      <button class="chip" aria-pressed={status === value} onclick={() => (status = value)}>
        {label} <small>{counts[value]}</small>
      </button>
    {/each}
  </div>
  {#if isAdmin && counts.error}
    <button class="btn ghost sm" onclick={() => run(clearErrors)}>Fehler entfernen</button>
  {/if}
</div>

{#if shown.length}
  <ul class="rows">
    {#each shown as d (d.id)}
      <LibraryRow
        {d}
        {isAdmin}
        onRetry={() => run(() => retryDownload(d.id))}
        onRemove={() => remove(d)}
      />
    {/each}
  </ul>
{:else}
  <p class="center muted">
    {library.items.length ? 'Keine Treffer.' : 'Noch nichts heruntergeladen.'}
  </p>
{/if}

{#if asking}
  {@const d = asking}
  <ConfirmSheet
    title="Song löschen?"
    text="„{d.title}“ von {d.artist} wird von der Festplatte gelöscht, samt Songtext und leeren Ordnern. Das lässt sich nicht rückgängig machen."
    action="Löschen"
    onConfirm={() => run(() => reallyRemove(d, true))}
    onClose={() => (asking = null)}
  />
{/if}

<style>
  input {
    width: 100%;
    height: 52px;
    margin-top: 24px;
    padding: 0 22px;
    border: 1px solid var(--edge);
    border-radius: 999px;
    background: var(--field);
    color: var(--ink);
    font-size: 16px;
    appearance: none;
  }

  input::placeholder {
    color: var(--mute);
  }

  input:focus {
    outline: none;
    border-color: var(--acc);
  }

  .filters {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 12px;
    margin: 14px 0 20px;
  }

  .tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  small {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    opacity: 0.7;
  }
</style>
