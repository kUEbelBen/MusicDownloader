<script lang="ts">
  /** Karte für Album, Playlist oder Künstler. */
  import type { Album, Artist, Playlist } from '../api/client'
  import { openAddTo } from '../library/addto.svelte'
  import {
    artistsOfAlbum,
    dateOfAlbum,
    loadAlbumTotal,
    totalOfAlbum,
    songsOfPlaylist,
  } from '../library/extras.svelte'
  import { albumHave, albumKey, badge, countSongs } from '../library/have'
  import { library } from '../library/library.svelte'
  import { RELEASE_LABEL } from '../library/releases'
  import { followLink } from '../nav.svelte'
  import { toHash, type Route } from '../route'
  import Cover from './Cover.svelte'
  import HaveBadge from './HaveBadge.svelte'
  import Icon from './Icon.svelte'
  import Spinner from './Spinner.svelte'

  let { item, small = false }: { item: Album | Playlist | Artist; small?: boolean } = $props()

  const route = $derived<Route>({ view: 'detail', kind: item.type, id: item.id })

  const subtitle = $derived.by(() => {
    if (item.type === 'playlist') {
      const count = item.total_tracks === null ? '' : `${item.total_tracks} Titel`
      return [item.subtitle, count].filter(Boolean).join(' · ')
    }
    if (item.type === 'artist') return item.subtitle
    const artists = artistsOfAlbum.get(item.id)
    return [
      item.release_type && RELEASE_LABEL[item.release_type],
      dateOfAlbum.get(item.id)?.slice(0, 4) || item.year,
      // Auf Künstlerseiten ist subtitle leer, dort steht der Name schon oben
      item.subtitle && (artists?.length ? artists.join(', ') : item.subtitle),
    ]
      .filter(Boolean)
      .join(' · ')
  })

  // Welche Songs in einer Playlist sind, lädt die Suche nach. Bis dahin: keine Zahl
  const songs = $derived(item.type === 'playlist' ? (songsOfPlaylist.get(item.id) ?? []) : [])
  const have = $derived(
    item.type === 'album'
      ? albumHave(library.albums, item.id, albumKey(item.title, item.artist_name ?? item.subtitle))
      : countSongs(songs, library.done),
  )
  const total = $derived(
    item.type === 'album'
      ? item.total_tracks || (totalOfAlbum.get(item.id) ?? null)
      : songs.length || null,
  )
  const mark = $derived(badge(library.busy.get(`${item.type}:${item.id}`) ?? 0, have, total))

  // Nur nachfragen, wenn vom Album schon etwas geladen ist und die Anzahl fehlt
  $effect(() => {
    if (item.type === 'album' && have && !total) void loadAlbumTotal(item.id)
  })

  let sending = $state(false)

  async function start() {
    sending = true
    await library.download({ type: item.type, id: item.id })
    sending = false
  }
</script>

<article class:small>
  <div class="cover" class:round={item.type === 'artist'}>
    <Cover url={item.cover} size={small ? 160 : 250} round={item.type === 'artist'} />
    {#if item.type !== 'artist'}
      <div class="mark"><HaveBadge badge={mark} /></div>
      <div class="actions">
        <button
          aria-label="„{item.title}“ in eine Playlist laden"
          title="Alles herunterladen und in eine Playlist packen"
          onclick={() => openAddTo({ type: item.type, id: item.id })}
        >
          <Icon name="plus" size={20} />
        </button>
        <button
          aria-label="„{item.title}“ komplett herunterladen"
          title="Alles herunterladen"
          disabled={sending}
          onclick={start}
        >
          {#if sending}<Spinner />{:else}<Icon name="download" size={20} />{/if}
        </button>
      </div>
    {/if}
  </div>
  <!-- Der Link dehnt sich mit ::after über die ganze Karte aus -->
  <a href={toHash(route)} title={item.title} onclick={(event) => followLink(event, route)}>
    {item.title}
  </a>
  <small>{subtitle}</small>
</article>

<style>
  article {
    position: relative;
    padding: 12px;
    border-radius: 18px;
    background: var(--field);
    transition:
      transform 0.15s,
      background 0.15s;
  }

  .small {
    padding: 8px;
    border-radius: 14px;
  }

  article:hover {
    background: var(--raised);
    transform: translateY(-3px);
  }

  .cover {
    position: relative;
    border-radius: 10px;
  }

  a,
  small {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  a {
    margin-top: 10px;
    color: inherit;
    font-weight: 700;
    text-decoration: none;
  }

  a::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
  }

  a:focus-visible {
    outline: none;
  }

  a:focus-visible::after {
    border-radius: 18px;
    outline: 2px solid var(--acc);
  }

  small {
    color: var(--mute);
    font-size: 13px;
  }

  .small a {
    margin-top: 8px;
    font-size: 14px;
  }

  .small small {
    font-size: 12px;
  }

  .mark {
    position: absolute;
    left: 8px;
    top: 8px;
  }

  .actions {
    position: absolute;
    z-index: 1; /* über dem ausgedehnten Link */
    right: 8px;
    bottom: 8px;
    display: flex;
    gap: 6px;
  }

  button {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: rgba(18, 18, 18, 0.86);
    color: var(--ink);
    cursor: pointer;
    transition:
      opacity 0.15s,
      transform 0.15s,
      background 0.15s;
  }

  button:hover {
    background: var(--acc);
    color: #111;
  }

  .small .mark {
    left: 5px;
    top: 5px;
  }

  .small .actions {
    right: 1px;
    bottom: 1px;
    gap: 0;
  }

  /* Kleiner gezeichnet, damit man das Cover noch sieht. Antippen kann man die vollen 44 px */
  .small button {
    padding: 5px;
    background-clip: content-box;
  }

  /* Mit Maus: Der Knopf erscheint erst beim Überfahren. Ohne Maus ist er immer da */
  @media (hover: hover) {
    button:not(:disabled) {
      opacity: 0;
      transform: translateY(6px);
    }

    article:hover button,
    button:focus-visible {
      opacity: 1;
      transform: none;
    }
  }
</style>
