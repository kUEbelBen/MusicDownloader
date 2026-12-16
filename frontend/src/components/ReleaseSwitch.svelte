<script lang="ts" module>
  import type { ReleaseFilter } from '../library/releases'

  const KEY = 'md_relf' // derselbe Name wie im alten Downloader, die Auswahl bleibt erhalten

  function stored(): ReleaseFilter {
    try {
      const value = localStorage.getItem(KEY)
      return value === 'album' || value === 'single' ? value : 'all'
    } catch {
      return 'all' // z. B. privates Fenster
    }
  }

  // Im Modul-Teil: gilt gemeinsam für Suche und Künstlerseite
  export const release = $state<{ filter: ReleaseFilter }>({ filter: stored() })
</script>

<script lang="ts">
  let { counts }: { counts?: Record<ReleaseFilter, number> } = $props()

  const OPTIONS: { value: ReleaseFilter; label: string }[] = [
    { value: 'all', label: 'Beides' },
    { value: 'album', label: 'Alben' },
    { value: 'single', label: 'Singles & EPs' },
  ]

  function choose(value: ReleaseFilter) {
    release.filter = value
    try {
      localStorage.setItem(KEY, value)
    } catch {
      // dann gilt es nur bis zum Neuladen
    }
  }
</script>

<div role="group" aria-label="Alben oder Singles zeigen">
  {#each OPTIONS as { value, label } (value)}
    <button aria-pressed={release.filter === value} onclick={() => choose(value)}>
      {label}{#if counts}<small>{counts[value]}</small>{/if}
    </button>
  {/each}
</div>

<style>
  div {
    display: inline-flex;
    padding: 3px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: var(--field);
  }

  button {
    min-height: 38px; /* mit dem Rahmen 46 px hoch */
    padding: 0 14px;
    border: 0;
    border-radius: 999px;
    background: none;
    color: var(--mute);
    font-size: 14px;
    font-weight: 800;
    white-space: nowrap;
    cursor: pointer;
  }

  button:hover {
    color: var(--ink);
  }

  button[aria-pressed='true'] {
    background: var(--ink);
    color: #111;
  }

  small {
    margin-left: 5px;
    font-weight: 500;
    opacity: 0.7;
  }

  @media (max-width: 480px) {
    button {
      padding: 0 11px;
    }
  }
</style>
