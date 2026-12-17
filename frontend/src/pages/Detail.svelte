<script lang="ts" module>
  import type { Detail } from '../api/client'

  // Schon geöffnete Ansichten: "Zurück" zeigt sie sofort wieder, an derselben Stelle
  // eslint-disable-next-line svelte/prefer-svelte-reactivity -- die Anzeige hängt nicht daran
  const opened = new Map<string, Detail>()
</script>

<script lang="ts">
  import { detail as loadDetail, type DetailKind } from '../api/client'
  import Cover from '../components/Cover.svelte'
  import Icon from '../components/Icon.svelte'
  import MediaCard from '../components/MediaCard.svelte'
  import ReleaseSwitch, { release } from '../components/ReleaseSwitch.svelte'
  import Spinner from '../components/Spinner.svelte'
  import TrackRow from '../components/TrackRow.svelte'
  import { openAddTo } from '../library/addto.svelte'
  import { dateOfAlbum, loadAlbumDates, loadTrackArtists } from '../library/extras.svelte'
  import { countSongs, countTracks } from '../library/have'
  import { library } from '../library/library.svelte'
  import { countReleases, filterReleases, newestFirst, RELEASE_LABEL } from '../library/releases'
  import { EMPTY, select } from '../library/selection'
  import { nav } from '../nav.svelte'
  import { messageOf } from '../toasts.svelte'

  // App.svelte baut diese Seite für jede Adresse neu auf ({#key}), kind und id ändern
  // sich hier also nie.
  let { kind, id }: { kind: DetailKind; id: string } = $props()

  // svelte-ignore state_referenced_locally
  const key = `${kind}/${id}`
  let data = $state.raw<Detail | undefined>(opened.get(key))
  let error = $state('')
  let datesLoaded = $state(false)
  let selection = $state.raw(EMPTY)
  let sending = $state(false)

  // Beim Verlassen der Seite aufhören nachzuladen
  let here = true
  $effect(() => () => {
    here = false
  })

  void load()

  async function load() {
    try {
      data ??= await loadDetail(kind, id)
      opened.set(key, data)
    } catch (e) {
      error = messageOf(e)
      return
    }
    if (!here) return
    void loadTrackArtists(data.tracks.map((t) => t.id))
    if (data.type === 'artist') {
      await loadAlbumDates(
        data.albums.map((a) => a.id),
        () => here,
      )
      // Erst sortieren, wenn alle Daten da sind, sonst springen die Karten ständig
      datesLoaded = true
    }
  }

  const trackIds = $derived(data?.tracks.map((t) => t.id) ?? [])
  // Eine Playlist kann denselben Song zweimal enthalten
  const songs = $derived(new Set(trackIds).size)
  const chosen = $derived(selection.ids.size)

  const label = $derived.by(() => {
    if (data?.type === 'album') return RELEASE_LABEL[data.release_type ?? 'album']
    return data?.type === 'playlist' ? 'Playlist' : 'Künstler'
  })
  const meta = $derived.by(() => {
    if (!data || data.type === 'artist') return ''
    const minutes = Math.round(
      data.tracks.reduce((sum, t) => sum + (t.duration_ms ?? 0), 0) / 60_000,
    )
    return [
      data.type === 'playlist' ? data.subtitle && `von ${data.subtitle}` : data.subtitle,
      data.type === 'album' && data.year,
      `${data.tracks.length} Titel`,
      minutes > 0 && `${minutes} Min.`,
    ]
      .filter(Boolean)
      .join(' · ')
  })
  const have = $derived.by(() => {
    if (data?.type === 'album') return countTracks(data.tracks, library.done)
    return data?.type === 'playlist' ? countSongs(data.tracks, library.done) : 0
  })

  const albums = $derived.by(() => {
    if (data?.type !== 'artist') return []
    return datesLoaded ? newestFirst(data.albums, dateOfAlbum) : data.albums
  })
  const shownAlbums = $derived(filterReleases(albums, release.filter))

  function choose(index: number, shift: boolean) {
    selection = select(selection, trackIds, index, shift)
  }

  /** Nur die ausgewählten Songs. undefined heißt: alle */
  function chosenIds(): string[] | undefined {
    return chosen ? [...selection.ids] : undefined
  }

  async function start() {
    sending = true
    const ids = chosenIds()
    if (await library.download({ type: kind, id, ids })) selection = EMPTY
    sending = false
  }
</script>

<svelte:window
  onkeydown={(event) => {
    // Ist ein Panel offen, schließt Esc nur das Panel
    if (event.key === 'Escape' && !document.querySelector('dialog')) selection = EMPTY
  }}
/>

<button class="btn ghost sm back" onclick={() => nav.back()}><Icon name="back" />Zurück</button>

{#if error}
  <p class="center muted">{error}</p>
{:else if !data}
  <div class="center"><Spinner size={28} /></div>
{:else}
  <header>
    <div class="cover"><Cover url={data.cover} size={260} round={data.type === 'artist'} /></div>
    <div>
      <p class="kind">{label}</p>
      <h1>{data.title}</h1>
      {#if meta}<p class="muted">{meta}</p>{/if}
      {#if data.type === 'playlist' && data.description}
        <p class="muted description">{data.description}</p>
      {/if}
      {#if have}
        <p class="have" class:all={have >= songs}>
          {#if have >= songs}
            <Icon name="check" size={15} />Komplett heruntergeladen
          {:else}
            {have} von {songs} Titeln schon heruntergeladen
          {/if}
        </p>
      {/if}
      <div class="actions">
        <button class="btn go" disabled={sending || !data.tracks.length} onclick={start}>
          {#if data.type === 'artist'}
            Top-Titel herunterladen
          {:else if chosen}
            {chosen} Titel herunterladen
          {:else}
            Alle {data.tracks.length} Titel herunterladen
          {/if}
        </button>
        <button
          class="btn ghost add"
          disabled={!data.tracks.length}
          title="Herunterladen und in eine Navidrome-Playlist packen"
          onclick={() => openAddTo({ type: kind, id, ids: chosenIds() }, () => (selection = EMPTY))}
        >
          <Icon name="plus" />In Playlist
        </button>
        {#if chosen}
          <button class="text" onclick={() => (selection = EMPTY)}>Auswahl aufheben</button>
          {#if chosen < songs}
            <button
              class="text"
              onclick={() => (selection = { ids: new Set(trackIds), last: null })}
            >
              Alle auswählen
            </button>
          {/if}
        {/if}
      </div>
      {#if data.type !== 'artist'}
        <p class="muted hint">Tipp: Songs anklicken, um nur diese zu laden</p>
      {/if}
    </div>
  </header>

  {#if data.type === 'artist'}<h2>Beliebte Titel</h2>{/if}
  <ul class="rows">
    <!-- Schlüssel ist die Position: In Playlists kann ein Song doppelt vorkommen -->
    {#each data.tracks as track, i (i)}
      <TrackRow
        {track}
        number={i + 1}
        cover={data.type !== 'album'}
        selected={selection.ids.has(track.id)}
        onSelect={data.type === 'artist' ? undefined : (shift) => choose(i, shift)}
      />
    {/each}
  </ul>

  {#if albums.length}
    <div class="heading">
      <h2>Alben & Singles</h2>
      <ReleaseSwitch counts={countReleases(albums)} />
    </div>
    <div class="cards">
      {#each shownAlbums as item (item.id)}<MediaCard {item} />{/each}
    </div>
    {#if !shownAlbums.length}
      <p class="center muted">
        Keine {release.filter === 'album' ? 'Alben' : 'Singles oder EPs'} vorhanden.
      </p>
    {/if}
  {/if}
{/if}

<style>
  .back {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 24px;
  }

  header {
    display: grid;
    grid-template-columns: 260px minmax(0, 1fr);
    gap: clamp(20px, 4vw, 40px);
    align-items: end;
    margin-bottom: 32px;
  }

  .cover {
    border-radius: 18px;
  }

  header p {
    margin: 12px 0 0;
  }

  header .kind {
    margin: 0 0 8px;
    color: var(--acc);
    font-size: 14px;
    font-weight: 800;
  }

  h1 {
    font-size: clamp(26px, 4.4vw, 48px);
    line-height: 1.05;
    overflow-wrap: break-word;
    hyphens: auto;
  }

  h2 {
    font-size: clamp(18px, 2.4vw, 24px);
    margin-bottom: 12px;
  }

  .description,
  header .hint {
    font-size: 14px;
  }

  .description {
    max-width: 65ch;
  }

  .have {
    display: flex;
    align-items: center;
    gap: 6px;
    color: var(--busy);
    font-size: 14px;
    font-weight: 700;
  }

  .have.all {
    color: var(--acc);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    margin-top: 20px;
  }

  .add {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }

  .text {
    min-height: 44px;
    padding: 0;
    border: 0;
    background: none;
    color: var(--mute);
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
  }

  .text:hover {
    color: var(--ink);
  }

  .heading {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin: 44px 0 16px;
  }

  .heading h2 {
    margin: 0;
  }

  @media (max-width: 700px) {
    header {
      grid-template-columns: minmax(0, 1fr);
      align-items: start;
    }

    .cover {
      width: min(60%, 260px);
    }
  }
</style>
