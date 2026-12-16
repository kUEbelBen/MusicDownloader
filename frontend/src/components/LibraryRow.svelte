<script lang="ts">
  import type { Download } from '../api/client'
  import { genres, shownStatus, sourceLabel, STATUS_LABEL } from '../library/filter'
  import { isActive } from '../library/have'
  import Cover from './Cover.svelte'
  import Icon from './Icon.svelte'

  let {
    d,
    isAdmin,
    onRetry,
    onRemove,
  }: { d: Download; isAdmin: boolean; onRetry: () => void; onRemove: () => void } = $props()

  const status = $derived(shownStatus(d))
  const details = $derived.by(() => {
    if (status === 'error') return d.error ?? 'Unbekannter Fehler'
    if (status === 'dup') return `${d.error}, nicht neu geladen, nutzt dieselbe Datei`
    return [d.artist, d.album, sourceLabel(d.source)].filter(Boolean).join(' · ')
  })
  const removeLabel = $derived.by(() => {
    if (isActive(d)) return 'Download abbrechen'
    return d.status === 'done' && d.file_path
      ? 'Song löschen (auch von der Festplatte)'
      : 'Aus der Liste entfernen'
  })

  // Nach dem Klick nicht noch einmal auslösen, bis der neue Stand da ist
  let waiting = $state(false)
  function retry() {
    waiting = true
    onRetry()
    setTimeout(() => (waiting = false), 3000)
  }
</script>

<li>
  <div class="cover"><Cover url={d.cover_url} size={48} /></div>
  <div class="tx">
    <b title={d.title}>{d.title}</b>
    <small class={status} title={d.file_path}>{details}</small>
    {#if d.genre}
      <div class="genres">
        {#each genres(d.genre) as genre, i (i)}<i>{genre}</i>{/each}
      </div>
    {/if}
  </div>
  <span class="status {status}">{STATUS_LABEL[status]}</span>
  <div class="actions">
    {#if d.status === 'error'}
      <button
        aria-label="„{d.title}“ erneut versuchen"
        title="Erneut versuchen"
        disabled={waiting}
        onclick={retry}
      >
        <Icon name="retry" />
      </button>
    {/if}
    {#if isAdmin}
      <button
        class="remove"
        aria-label="„{d.title}“: {removeLabel}"
        title={removeLabel}
        onclick={onRemove}
      >
        <Icon
          name={d.status === 'error' || (d.status === 'done' && !d.file_path) ? 'x' : 'trash'}
        />
      </button>
    {/if}
  </div>
</li>

<style>
  li {
    display: grid;
    grid-template-columns: 48px minmax(0, 1fr) auto 88px;
    align-items: center;
    gap: 12px;
    padding: 8px;
    border-radius: 10px;
    /* Zeilen außerhalb des Bildschirms zeichnet der Browser nicht, bei Hunderten spürbar */
    content-visibility: auto;
    contain-intrinsic-size: auto 64px;
  }

  li:hover {
    background: var(--field);
  }

  .cover {
    border-radius: 8px;
  }

  b,
  small {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  small {
    color: var(--mute);
    font-size: 14px;
  }

  /* Den Grund eines Fehlers ganz zeigen */
  small.error,
  small.dup {
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .genres {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 4px;
  }

  i {
    padding: 0 8px;
    border: 1px solid var(--line);
    border-radius: 999px;
    color: var(--mute);
    font-size: 12px;
    font-style: normal;
    line-height: 20px;
  }

  .status {
    color: var(--mute);
    font-size: 13px;
    font-weight: 700;
  }

  .status.done {
    color: var(--acc);
  }

  .downloading.status,
  .dup {
    color: var(--busy);
  }

  .error {
    color: var(--bad);
  }

  .actions {
    display: flex;
    justify-content: flex-end;
  }

  button {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--mute);
    cursor: pointer;
  }

  button:hover {
    color: var(--ink);
  }

  .remove:hover {
    color: var(--bad);
  }

  button:disabled {
    opacity: 0.35;
  }

  @media (max-width: 700px) {
    li {
      grid-template-columns: 48px minmax(0, 1fr) auto;
      gap: 10px;
      padding-inline: 0;
    }

    /* Status unter dem Text, damit der Titel Platz hat. "Fertig" ist der Normalfall */
    .status {
      grid-area: 2 / 2;
      margin-top: -8px;
    }

    .status.done {
      display: none;
    }

    .actions {
      grid-area: 1 / 3;
    }
  }
</style>
