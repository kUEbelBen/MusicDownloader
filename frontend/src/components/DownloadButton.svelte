<script lang="ts">
  /** Runder Knopf an der Songzeile: laden, lädt gerade, schon da. */
  import { library } from '../library/library.svelte'
  import type { Track } from '../api/client'
  import { findDone, isActive } from '../library/have'
  import Icon from './Icon.svelte'
  import Spinner from './Spinner.svelte'

  let { track }: { track: Track } = $props()

  let sending = $state(false)
  const entry = $derived(library.byTrack.get(track.id))
  const done = $derived(findDone(track, library.done))

  async function start() {
    sending = true
    await library.download({ type: 'track', id: track.id })
    sending = false
  }
</script>

{#if done}
  <span class="round done" role="img" aria-label="Schon heruntergeladen" title="Bereits geladen">
    <Icon name="check" />
  </span>
{:else if sending || (entry && isActive(entry))}
  <span class="round busy" role="img" aria-label="Wird geladen" title="Wird geladen">
    <Spinner />
  </span>
{:else}
  <button
    class="round"
    aria-label="„{track.title}“ herunterladen"
    title="Herunterladen"
    onclick={start}
  >
    <Icon name="download" />
  </button>
{/if}

<style>
  .round {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: transparent;
    color: var(--ink);
  }

  button {
    cursor: pointer;
    transition:
      background 0.15s,
      color 0.15s;
  }

  button:hover {
    background: var(--acc);
    color: #111;
  }

  .done {
    color: var(--acc);
  }

  .busy {
    color: var(--busy);
  }
</style>
