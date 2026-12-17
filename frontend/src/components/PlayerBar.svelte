<script lang="ts">
  /** Leiste am unteren Rand, solange etwas zu hören ist. */
  import { player } from '../audio/player.svelte'
  import { duration } from '../format'
  import { artistsOfTrack, coverOfTrack } from '../library/extras.svelte'
  import Cover from './Cover.svelte'
  import Icon from './Icon.svelte'
  import Range from './Range.svelte'
  import Spinner from './Spinner.svelte'

  const track = $derived(player.track)
  const artists = $derived.by(() => {
    if (!track) return ''
    const all = artistsOfTrack.get(track.id)
    return (all?.length ? all : track.artists).join(', ')
  })
  const what = $derived.by(() => {
    if (player.loading) return 'ganzer Song wird geladen …'
    if (player.mode === 'preview') return 'Vorschau (30 s)'
    return player.info ? `YouTube: ${player.info.youtube_title ?? player.info.youtube_id}` : ''
  })
  const loudness = $derived(player.muted ? 0 : player.volume)

  // Meldungen und Seitenende rücken um die Höhe der Leiste nach oben
  let height = $state(0)
  $effect(() => {
    const root = document.documentElement
    root.style.setProperty('--player', `${track ? height : 0}px`)
    return () => root.style.removeProperty('--player')
  })

  function keydown(event: KeyboardEvent) {
    const busy = (event.target as Element).closest?.('input, textarea, select, button, a, dialog')
    if (event.code !== 'Space' || !track || busy) return
    event.preventDefault() // sonst scrollt die Seite
    player.toggle()
  }
</script>

<svelte:window onkeydown={keydown} />

{#if track}
  <section aria-label="Probehören" bind:clientHeight={height}>
    <div class="top">
      <div class="cover"><Cover url={coverOfTrack.get(track.id) ?? track.cover} size={48} /></div>
      <div class="tx">
        <b>{track.title}</b>
        <small title={what}>{artists} · {what}</small>
      </div>
      {#if player.mode === 'preview' || player.loading}
        <button
          class="btn ghost sm full"
          disabled={player.loading}
          title="Den ganzen Song anhören (von YouTube, wie beim Download)"
          onclick={() => player.full(track)}
        >
          <Icon name="headphones" />Ganzer Song
        </button>
      {/if}
      <button
        class="round play"
        aria-label={player.paused ? 'Abspielen' : 'Pause'}
        disabled={player.loading}
        onclick={() => player.toggle()}
      >
        {#if player.loading}
          <Spinner size={18} />
        {:else}
          <Icon name={player.paused ? 'play' : 'pause'} size={20} />
        {/if}
      </button>
      <button class="round" aria-label="Schließen" onclick={() => player.stop()}>
        <Icon name="x" />
      </button>
    </div>
    <div class="bottom">
      <span>{duration(player.time * 1000) || '0:00'}</span>
      <Range
        label="Position"
        max={player.duration || 1}
        step={0.1}
        value={player.time}
        onInput={(value) => player.seek(value)}
      />
      <span>{duration(player.duration * 1000) || '0:00'}</span>
      {#if player.volumeAdjustable}
        <div class="volume">
          <button
            class="round"
            aria-label={player.muted ? 'Ton an' : 'Stumm'}
            onclick={() => player.toggleMute()}
          >
            <Icon name={loudness === 0 ? 'mute' : loudness < 0.5 ? 'volumeLow' : 'volume'} />
          </button>
          <Range
            label="Lautstärke"
            max={1}
            step={0.01}
            value={loudness}
            onInput={(value) => player.setVolume(value)}
          />
        </div>
      {/if}
    </div>
  </section>
{/if}

<style>
  section {
    position: fixed;
    z-index: 40;
    inset: auto 0 0;
    padding: 10px max(5vw, 16px, env(safe-area-inset-left, 0px))
      calc(4px + env(safe-area-inset-bottom, 0px));
    background: var(--raised);
    border-radius: 18px 18px 0 0;
    box-shadow: 0 -10px 40px rgba(0, 0, 0, 0.5);
    animation: rise 0.45s cubic-bezier(0.2, 0.9, 0.2, 1);
  }

  @keyframes rise {
    from {
      transform: translateY(100%);
    }
  }

  .top,
  .bottom {
    max-width: calc(1100px - 2 * max(5vw, 16px)); /* bündig mit .page */
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .cover {
    width: 48px;
    flex-shrink: 0;
    border-radius: 8px;
  }

  .tx {
    flex: 1;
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
    font-size: 13px;
  }

  .full {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
    white-space: nowrap;
  }

  .round {
    width: 44px;
    height: 44px;
    flex-shrink: 0;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: transparent;
    color: var(--mute);
    cursor: pointer;
  }

  .round:hover {
    color: var(--ink);
  }

  .play,
  .play:hover {
    background: var(--ink);
    color: #111;
  }

  .play:disabled {
    cursor: default;
  }

  .bottom span {
    min-width: 34px;
    color: var(--mute);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }

  .volume {
    width: 150px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
  }

  @media (max-width: 700px) {
    .top {
      gap: 8px;
    }

    .full {
      padding: 10px 12px;
      font-size: 13px;
    }

    /* Der Titel braucht den Platz nötiger */
    .cover,
    .full :global(svg) {
      display: none;
    }

    .volume {
      width: 110px;
    }
  }
</style>
