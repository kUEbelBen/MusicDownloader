<script lang="ts" module>
  import type { NavidromePlaylist } from '../api/client'

  // Zuletzt gesehene Playlists: Das Panel zeigt sie sofort und fragt im Hintergrund nach
  let remembered: NavidromePlaylist[] | undefined

  /** Beim Abmelden: Die nächste Person hat andere Playlists. */
  export function forgetPlaylists(): void {
    remembered = undefined
  }
</script>

<script lang="ts">
  import { navidromePlaylists, type DownloadRequest } from '../api/client'
  import { library } from '../library/library.svelte'
  import { containsLabel, describe, findPlaylists } from '../library/playlists'
  import { messageOf } from '../toasts.svelte'
  import Icon from './Icon.svelte'
  import Sheet from './Sheet.svelte'
  import Spinner from './Spinner.svelte'

  let {
    request,
    onClose,
    onDone,
  }: { request: DownloadRequest; onClose: () => void; onDone?: () => void } = $props()

  let text = $state('')
  let list = $state.raw(remembered)
  let of = $state(0)
  let error = $state('')

  const found = $derived(findPlaylists(list ?? [], text))

  $effect(() => {
    void load(request)
  })

  async function load({ type, id, ids }: DownloadRequest) {
    try {
      const answer = await navidromePlaylists({ type, id, ids })
      list = answer.playlists
      of = answer.of
      // Die Zahlen "schon drin" gelten nur für diese Songs
      remembered = list.map((p) => ({ ...p, contains: null }))
    } catch (e) {
      error = messageOf(e)
    }
  }

  function choose(name: string) {
    const done = onDone
    void library.download({ ...request, addTo: name }).then((ok) => {
      if (ok) done?.()
    })
    onClose()
  }

  /** Eingabetaste: der oberste Eintrag */
  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (!list) return
    if (found.isNew) choose(text.trim())
    else if (text.trim() && found.hits.length) choose(found.hits[0].name)
  }
</script>

<Sheet title="{describe(request)} laden und hinzufügen zu" {onClose}>
  <form onsubmit={submit}>
    <input
      bind:value={text}
      type="search"
      autocomplete="off"
      enterkeyhint="done"
      aria-label="Playlist suchen oder neue anlegen"
      placeholder="Playlist suchen oder neue anlegen …"
    />
  </form>
  <div class="list">
    {#if error}
      <p class="muted">{error}</p>
    {:else if !list}
      <p class="wait"><Spinner size={24} /></p>
    {:else}
      {#if found.isNew}
        <button onclick={() => choose(text.trim())}>
          <Icon name="plus" /><b>Neue Playlist „{text.trim()}“</b>
        </button>
      {/if}
      {#each found.hits as playlist (playlist.id)}
        {@const label = containsLabel(playlist, of, request)}
        <button onclick={() => choose(playlist.name)}>
          <b>{playlist.name}</b>
          <small class:inside={label.inside}>
            {#if label.inside}<Icon name="check" size={14} />{/if}{label.text}
          </small>
        </button>
      {/each}
      {#if !list.length && !text.trim()}
        <p class="muted">Noch keine Playlists. Tippe einen Namen ein, um eine anzulegen.</p>
      {/if}
    {/if}
  </div>
</Sheet>

<style>
  input {
    width: 100%;
    height: 48px;
    padding: 0 18px;
    border: 1px solid var(--edge);
    border-radius: 999px;
    background: var(--field);
    color: var(--ink);
    font-size: 16px;
    appearance: none;
  }

  input:focus {
    outline: none;
    border-color: var(--acc);
  }

  .list {
    /* Feste Höhe, damit das Panel beim Tippen nicht springt */
    height: 360px;
    margin-top: 10px;
    overflow-y: auto;
    overscroll-behavior: contain;
  }

  button {
    width: 100%;
    min-height: 48px;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 12px;
    border: 0;
    border-radius: 10px;
    background: none;
    color: var(--ink);
    text-align: left;
    cursor: pointer;
  }

  button:hover {
    background: #3a3a3a;
  }

  b {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  small {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
    color: var(--mute);
    font-size: 13px;
  }

  .inside {
    color: var(--acc);
  }

  .wait {
    display: grid;
    place-items: center;
  }
</style>
