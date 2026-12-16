<script lang="ts">
  import { onMount } from 'svelte'

  import { logout, me, onSessionExpired, type UserInfo } from './api/client'
  import { player } from './audio/player.svelte'
  import PlayerBar from './components/PlayerBar.svelte'
  import PlaylistSheet, { forgetPlaylists } from './components/PlaylistSheet.svelte'
  import Toasts from './components/Toasts.svelte'
  import TopBar, { type View } from './components/TopBar.svelte'
  import { addTo, closeAddTo } from './library/addto.svelte'
  import { library } from './library/library.svelte'
  import { nav } from './nav.svelte'
  import Detail from './pages/Detail.svelte'
  import Library from './pages/Library.svelte'
  import Login from './pages/Login.svelte'
  import Search from './pages/Search.svelte'

  // undefined = wird noch geprüft, null = nicht angemeldet
  let user = $state<UserInfo | null | undefined>(undefined)

  // Die Detailansicht gehört zur Suche
  const view = $derived<View>(nav.route.view === 'detail' ? 'search' : nav.route.view)

  onSessionExpired(signedOut)

  // Beim Laden der Seite: Gibt es schon ein gültiges Sitzungs-Cookie?
  onMount(async () => {
    try {
      const info = await me()
      if (info) signedIn(info)
      else user = null
    } catch {
      user = null
    }
  })

  function signedIn(info: UserInfo) {
    user = info
    library.start()
  }

  function signedOut() {
    user = null
    library.stop()
    player.stop()
    closeAddTo()
    forgetPlaylists()
  }

  // Zurück-Taste bei offenem Panel: Die Seite wechselt, das Panel gehört nicht mehr dazu
  $effect(() => {
    void nav.route
    closeAddTo()
  })

  async function signOut() {
    try {
      await logout()
    } catch {
      // Server nicht erreichbar: Die Anmeldung trotzdem zeigen
    }
    signedOut()
    nav.go({ view: 'search' })
  }
</script>

{#if user === undefined}
  <!-- kurz beim Laden, meist nicht zu sehen -->
{:else if user === null}
  <Login onLogin={signedIn} />
{:else}
  <TopBar {user} {view} onView={(next) => nav.go({ view: next })} onLogout={signOut} />
  <main class="page">
    <!-- Die Suche bleibt immer bestehen und wird nur versteckt. So sind die Treffer noch
         da, wenn man aus einem Album zurückkommt. -->
    <div hidden={nav.route.view !== 'search'}><Search /></div>

    {#if nav.route.view === 'detail'}
      {#key nav.route}
        <Detail kind={nav.route.kind} id={nav.route.id} />
      {/key}
    {:else if nav.route.view === 'library'}
      <Library isAdmin={user.is_admin} />
    {/if}
  </main>
  <PlayerBar />
  {#if addTo.request}
    <PlaylistSheet request={addTo.request} onDone={addTo.onDone} onClose={closeAddTo} />
  {/if}
{/if}

<Toasts />

<style>
  main {
    padding-block: clamp(24px, 4vw, 48px) calc(80px + var(--player, 0px));
  }
</style>
