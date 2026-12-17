<script lang="ts">
  import {
    PAGE_SIZE,
    resolveLink,
    search,
    searchAll,
    type Kind,
    type SearchResults,
  } from '../api/client'
  import MediaCard from '../components/MediaCard.svelte'
  import ReleaseSwitch, { release } from '../components/ReleaseSwitch.svelte'
  import Spinner from '../components/Spinner.svelte'
  import TrackRow from '../components/TrackRow.svelte'
  import { isDeezerLink } from '../format'
  import {
    loadAlbumArtists,
    loadAlbumDates,
    loadPlaylistTracks,
    loadTrackArtists,
  } from '../library/extras.svelte'
  import { library } from '../library/library.svelte'
  import { filterReleases } from '../library/releases'
  import { nav } from '../nav.svelte'
  import { messageOf, toast } from '../toasts.svelte'

  type Tab = Kind | 'all'

  const TABS: { value: Tab; label: string }[] = [
    { value: 'all', label: 'Alle' },
    { value: 'track', label: 'Songs' },
    { value: 'album', label: 'Alben' },
    { value: 'playlist', label: 'Playlists' },
    { value: 'artist', label: 'Künstler' },
  ]
  const NOTHING: SearchResults = { track: [], album: [], playlist: [], artist: [] }

  let text = $state('') // was im Feld steht
  let query = $state('') // wonach gesucht wurde
  let tab = $state<Tab>('all')
  let results = $state.raw<SearchResults>(NOTHING)
  let offset = 0
  let more = $state(false)
  let loading = $state<false | 'new' | 'more'>(false)
  let error = $state('')

  const albums = $derived(filterReleases(results.album ?? [], release.filter))
  const empty = $derived(Object.values(results).every((list) => list.length === 0))

  // "Alle": die Abschnitte mit Karten unter den Songs
  const sections = $derived([
    { kind: 'album' as const, title: 'Alben', items: results.album ?? [] },
    { kind: 'playlist' as const, title: 'Playlists', items: results.playlist ?? [] },
    { kind: 'artist' as const, title: 'Künstler', items: results.artist ?? [] },
  ])
  // Einzelner Reiter: Gefüllt ist immer nur die Liste, nach der gesucht wurde
  const cards = $derived([...albums, ...(results.playlist ?? []), ...(results.artist ?? [])])

  // Nummer der letzten Anfrage. Kommt eine ältere Antwort später an, wird sie verworfen,
  // sonst stünden kurz die Treffer des falschen Suchworts da.
  let latest = 0

  async function run(reset: boolean) {
    const request = ++latest
    loading = reset ? 'new' : 'more'
    error = ''
    if (reset) {
      offset = 0
      more = false
    }
    try {
      const found = tab === 'all' ? await searchAll(query) : await search(tab, query, offset)
      if (request !== latest) return
      if (tab === 'all') {
        results = found
      } else {
        const count = found[tab]?.length ?? 0
        offset += count
        more = count >= PAGE_SIZE
        results = reset ? found : append(results, found)
      }
      fillGaps()
    } catch (e) {
      if (request !== latest) return
      if (reset) {
        results = NOTHING
        error = messageOf(e)
      } else {
        toast(messageOf(e), true)
      }
    } finally {
      if (request === latest) loading = false
    }
  }

  /** Weitere Treffer anhängen. Deezer wiederholt dabei manchmal welche. */
  function append(old: SearchResults, next: SearchResults): SearchResults {
    const join = <T extends { id: string }>(a: T[] = [], b: T[] = []) => [
      ...a,
      ...b.filter((x) => !a.some((y) => y.id === x.id)),
    ]
    return {
      track: join(old.track, next.track),
      album: join(old.album, next.album),
      playlist: join(old.playlist, next.playlist),
      artist: join(old.artist, next.artist),
    }
  }

  function fillGaps() {
    const request = latest
    const ids = (list: { id: string }[] = []) => list.map((x) => x.id)
    // Unter "Alle" sind nur die ersten Treffer zu sehen, der Rest braucht nichts
    const shown = tab === 'all' ? { tracks: 5, cards: 7 } : { tracks: Infinity, cards: Infinity }
    void loadTrackArtists(ids(results.track).slice(0, shown.tracks))
    const albumIds = ids(results.album).slice(0, shown.cards)
    void loadAlbumArtists(albumIds)
    void loadAlbumDates(albumIds, () => request === latest)
    void loadPlaylistTracks(ids(results.playlist).slice(0, shown.cards), () => request === latest)
  }

  function choose(next: Tab) {
    tab = next
    if (query) void run(true)
  }

  function submit(event: SubmitEvent) {
    event.preventDefault()
    const value = text.trim()
    if (!value) return
    if (isDeezerLink(value)) {
      void openLink(value)
      return
    }
    query = value
    void run(true)
  }

  /** Ein Song-Link lädt den Song sofort, alles andere öffnet die Ansicht dazu. */
  async function openLink(url: string) {
    try {
      const { type, id } = await resolveLink(url)
      if (type === 'track') await library.download({ type, id })
      else nav.go({ view: 'detail', kind: type, id })
    } catch (e) {
      toast(messageOf(e), true)
    }
  }

  /** Mit Tastatur gleich lostippen. Am Handy würde die Bildschirmtastatur aufspringen. */
  function focusOnDesktop(input: HTMLInputElement) {
    if (matchMedia('(hover: hover)').matches) input.focus()
  }
</script>

<h1>Suche</h1>

<form onsubmit={submit} role="search">
  <input
    {@attach focusOnDesktop}
    bind:value={text}
    type="search"
    enterkeyhint="search"
    autocomplete="off"
    aria-label="Suchen"
    placeholder="Titel, Album, Playlist oder Deezer-Link"
  />
  <button class="btn go">Los</button>
</form>

<div class="filters">
  <div class="tabs" role="group" aria-label="Wonach suchen">
    {#each TABS as { value, label } (value)}
      <button class="chip" aria-pressed={tab === value} onclick={() => choose(value)}>
        {label}
      </button>
    {/each}
  </div>
  {#if tab === 'album'}<ReleaseSwitch />{/if}
</div>

{#snippet heading(kind: Kind, title: string)}
  <div class="heading">
    <h2>{title}</h2>
    <button class="more" onclick={() => choose(kind)}>Alle anzeigen</button>
  </div>
{/snippet}

{#if loading === 'new'}
  <div class="center"><Spinner size={28} /></div>
{:else if error}
  <p class="center muted">{error}</p>
{:else if query && empty}
  <p class="center muted">Nichts gefunden.</p>
{:else if tab === 'all'}
  {#if results.track?.length}
    <section>
      {@render heading('track', 'Songs')}
      <ul class="rows">
        {#each results.track.slice(0, 5) as track (track.id)}<TrackRow {track} />{/each}
      </ul>
    </section>
  {/if}
  {#each sections as section (section.kind)}
    {#if section.items.length}
      <section>
        {@render heading(section.kind, section.title)}
        <div class="small-cards">
          {#each section.items.slice(0, 7) as item (item.id)}<MediaCard {item} small />{/each}
        </div>
      </section>
    {/if}
  {/each}
{:else if tab === 'track'}
  <ul class="rows">
    {#each results.track ?? [] as track (track.id)}<TrackRow {track} />{/each}
  </ul>
{:else}
  <div class="cards">
    {#each cards as item (item.id)}
      <MediaCard {item} />
    {/each}
  </div>
  {#if tab === 'album' && query && !albums.length}
    <p class="center muted">
      Unter den bisherigen Treffern sind keine {release.filter === 'album'
        ? 'Alben'
        : 'Singles oder EPs'}.
    </p>
  {/if}
{/if}

{#if more && loading !== 'new'}
  <div class="center">
    <button class="btn ghost" disabled={loading === 'more'} onclick={() => run(false)}>
      {loading === 'more' ? 'Lädt …' : 'Mehr laden'}
    </button>
  </div>
{/if}

<style>
  form {
    position: relative;
    margin-top: 24px;
  }

  input {
    width: 100%;
    height: 60px;
    padding: 0 92px 0 24px;
    border: 1px solid var(--edge);
    border-radius: 999px;
    background: var(--field);
    color: var(--ink);
    font-size: 17px;
    text-overflow: ellipsis;
    appearance: none;
  }

  input::placeholder {
    color: var(--mute);
  }

  input:focus {
    outline: none;
    border-color: var(--acc);
  }

  /* Das Löschkreuz des Browsers passt nicht neben den Knopf */
  input::-webkit-search-cancel-button {
    display: none;
  }

  form button {
    position: absolute;
    right: 7px;
    top: 7px;
    height: 46px;
    padding: 0 22px;
    font-size: 16px;
  }

  .filters {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 12px;
    margin: 14px 0 28px;
  }

  .tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 8px;
  }

  h2 {
    font-size: clamp(18px, 2.4vw, 24px);
  }

  .more {
    min-height: 44px;
    padding: 0;
    border: 0;
    background: none;
    color: var(--mute);
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
  }

  .more:hover {
    color: var(--ink);
  }

  @media (max-width: 480px) {
    .tabs {
      gap: 4px;
    }
  }

  section + section {
    margin-top: 32px;
  }

  /* Sieben kleine Karten in einer Reihe, auf schmalen Bildschirmen umbrechen */
  .small-cards {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 10px;
  }

  @media (max-width: 900px) {
    .small-cards {
      grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
    }
  }
</style>
