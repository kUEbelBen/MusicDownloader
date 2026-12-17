<script lang="ts">
  /**
   * Eine Songzeile. Mit onSelect lässt sie sich auswählen: Die ganze Zeile ist dann
   * anklickbar, für Tastatur und Vorleseprogramme ist die Nummer ein echter Knopf.
   */
  import type { Track } from '../api/client'
  import { duration } from '../format'
  import { openAddTo } from '../library/addto.svelte'
  import { artistsOfTrack } from '../library/extras.svelte'
  import DownloadButton from './DownloadButton.svelte'
  import Icon from './Icon.svelte'
  import PlayButton from './PlayButton.svelte'

  let {
    track,
    number,
    cover = true,
    selected = false,
    onSelect,
  }: {
    track: Track
    number?: number
    cover?: boolean
    selected?: boolean
    onSelect?: (shift: boolean) => void
  } = $props()

  const artists = $derived(artistsOfTrack.get(track.id) ?? [])
  const names = $derived((artists.length ? artists : track.artists).join(', '))

  function clickRow(event: MouseEvent) {
    // Knöpfe in der Zeile haben ihre eigene Aufgabe
    if (!onSelect || (event.target as Element).closest('button, a')) return
    onSelect(event.shiftKey)
  }
</script>

<!-- Der Klick auf die Zeile ist nur eine Abkürzung für den Knopf mit der Nummer -->
<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<li
  class:selected
  class:selectable={onSelect}
  class:numbered={number !== undefined}
  onclick={clickRow}
>
  {#if number !== undefined}
    {#if onSelect}
      <button
        class="n"
        aria-pressed={selected}
        aria-label="„{track.title}“ auswählen"
        onclick={(event) => onSelect(event.shiftKey)}
      >
        {#if selected}<Icon name="check" size={16} />{:else}{number}{/if}
      </button>
    {:else}
      <span class="n">{number}</span>
    {/if}
  {/if}
  <PlayButton {track} {cover} />
  <div class="tx">
    <b title={track.title}>
      {#if track.explicit}<span class="e" title="Explicit">E</span>{/if}{track.title}
    </b>
    <small>{names}</small>
  </div>
  <span class="album">{track.album ?? ''}</span>
  <span class="time">{duration(track.duration_ms)}</span>
  <div class="actions">
    <button
      class="add"
      aria-label="„{track.title}“ in eine Playlist laden"
      title="In Playlist herunterladen"
      onclick={() => openAddTo({ type: 'track', id: track.id })}
    >
      <Icon name="plus" />
    </button>
    <DownloadButton {track} />
  </div>
</li>

<style>
  li {
    display: grid;
    grid-template-columns: 48px minmax(0, 1fr) minmax(0, 220px) 44px 88px;
    align-items: center;
    gap: 12px;
    padding: 6px 8px;
    border-radius: 10px;
  }

  .numbered {
    grid-template-columns: 32px 48px minmax(0, 1fr) minmax(0, 220px) 44px 88px;
  }

  li:hover {
    background: var(--field);
  }

  .selectable {
    cursor: pointer;
    user-select: none;
    -webkit-user-select: none;
  }

  .selected,
  .selected:hover {
    background: color-mix(in srgb, var(--acc) 14%, transparent);
  }

  .n {
    display: grid;
    place-items: center;
    height: 44px;
    padding: 0;
    border: 0;
    background: none;
    color: var(--mute);
    font-size: 14px;
    font-variant-numeric: tabular-nums;
  }

  button.n {
    cursor: pointer;
  }

  .selected .n {
    color: var(--acc);
  }

  .actions {
    display: flex;
  }

  .add {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    padding: 0;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--mute);
    cursor: pointer;
    transition:
      box-shadow 0.15s,
      color 0.15s;
  }

  /* Ring statt Füllung, so groß wie der Kreis beim Herunterladen. Nur mit Maus: Am Handy
     bliebe er nach dem Antippen stehen. Schatten nach innen, damit nichts verrutscht. */
  @media (hover: hover) {
    .add:hover {
      box-shadow: inset 0 0 0 2px var(--ink);
      color: var(--ink);
    }
  }

  b,
  small,
  .album {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  b {
    font-weight: 700;
  }

  small,
  .album,
  .time {
    color: var(--mute);
    font-size: 14px;
  }

  .time {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }

  .e {
    display: inline-block;
    margin-right: 6px;
    padding: 0 4px;
    border-radius: 3px;
    background: var(--mute);
    color: #111;
    font-size: 10px;
    font-weight: 800;
    line-height: 15px;
    vertical-align: 2px;
  }

  /* Handy: Album und Dauer weg. Statt der Nummer zeigt der Streifen links die Auswahl */
  @media (max-width: 700px) {
    li,
    .numbered {
      grid-template-columns: 48px minmax(0, 1fr) 88px;
      gap: 10px;
      padding-inline: 4px;
    }

    .album,
    .time,
    .n {
      display: none;
    }

    .selected {
      box-shadow: inset 3px 0 0 var(--acc);
    }
  }
</style>
