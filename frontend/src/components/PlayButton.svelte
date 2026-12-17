<script lang="ts">
  /** Anhören an der Songzeile: über dem Cover, oder als runder Knopf, wo es keins gibt. */
  import type { Track } from '../api/client'
  import { player } from '../audio/player.svelte'
  import { coverOfTrack, hasPreview } from '../library/extras.svelte'
  import Cover from './Cover.svelte'
  import Icon from './Icon.svelte'

  let { track, cover }: { track: Track; cover: boolean } = $props()

  const current = $derived(player.track?.id === track.id)
  const playing = $derived(player.isPlaying(track.id))
</script>

<button
  class:cover
  class:current
  aria-label="„{track.title}“ {playing ? 'anhalten' : 'anhören'}"
  title={hasPreview(track)
    ? 'Reinhören (30 s Vorschau)'
    : 'Anhören (ganzer Song, lädt ein paar Sekunden)'}
  onclick={() => player.tap(track)}
>
  {#if cover}<Cover url={coverOfTrack.get(track.id) ?? track.cover} size={48} />{/if}
  <span><Icon name={playing ? 'pause' : 'play'} size={cover ? 22 : 18} /></span>
</button>

<style>
  button {
    position: relative;
    width: 44px;
    height: 44px;
    padding: 0;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--ink);
    cursor: pointer;
  }

  .cover {
    width: 48px;
    height: 48px;
    border-radius: 8px;
  }

  span {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    border-radius: inherit;
  }

  .cover span {
    background: rgba(0, 0, 0, 0.35);
  }

  .current,
  button:not(.cover):hover {
    color: var(--acc);
  }

  /* Mit Maus: Auf dem Cover erscheint das Symbol erst, wenn man über der Zeile ist */
  @media (hover: hover) {
    .cover span {
      background: rgba(0, 0, 0, 0.55);
      opacity: 0;
      transition: opacity 0.12s;
    }

    :global(li:hover) > .cover span,
    .cover.current span,
    .cover:focus-visible span {
      opacity: 1;
    }
  }
</style>
