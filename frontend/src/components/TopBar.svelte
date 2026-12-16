<script lang="ts" module>
  export type View = 'search' | 'library'
</script>

<script lang="ts">
  import type { UserInfo } from '../api/client'
  import { library } from '../library/library.svelte'

  let {
    user,
    view,
    onView,
    onLogout,
  }: {
    user: UserInfo
    view: View
    onView: (view: View) => void
    onLogout: () => void
  } = $props()

  const TABS: { view: View; label: string }[] = [
    { view: 'search', label: 'Suche' },
    { view: 'library', label: 'Bibliothek' },
  ]
</script>

<header>
  <div class="inner">
    <span class="name">MusicDownloader</span>
    <nav aria-label="Bereiche">
      {#each TABS as tab (tab.view)}
        <button
          class:active={tab.view === view}
          aria-current={tab.view === view ? 'page' : undefined}
          onclick={() => onView(tab.view)}
        >
          {tab.label}
          {#if tab.view === 'library' && library.active}
            <span class="count" title="Laufende Downloads">{library.active}</span>
          {/if}
        </button>
      {/each}
    </nav>
    <div class="user">
      <span class="muted">{user.username}</span>
      <button class="btn ghost sm" onclick={onLogout}>Abmelden</button>
    </div>
  </div>
</header>

<style>
  header {
    position: sticky;
    top: 0;
    z-index: 10;
    background: color-mix(in srgb, var(--bg) 88%, transparent);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--line);
    padding-top: env(safe-area-inset-top, 0px);
  }

  /* Gleiche Breite und Ränder wie .page, damit alles bündig steht */
  .inner {
    max-width: 1100px;
    margin: 0 auto;
    padding-block: 12px;
    padding-inline: max(5vw, 16px, env(safe-area-inset-left, 0px));
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 12px 20px;
  }

  .name {
    font-family: var(--head);
    font-weight: 800;
    font-size: 17px;
    letter-spacing: -0.03em;
  }

  nav {
    display: flex;
    gap: 4px;
  }

  nav button {
    border: 0;
    border-radius: 999px;
    min-height: 44px;
    padding: 0 18px;
    background: transparent;
    color: var(--mute);
    font-weight: 800;
    font-size: 15px;
    cursor: pointer;
    transition:
      background 0.15s,
      color 0.15s;
  }

  nav button:hover {
    color: var(--ink);
  }

  nav button.active {
    background: var(--ink);
    color: #111;
  }

  .count {
    display: inline-block;
    min-width: 22px;
    margin-left: 4px;
    padding: 0 6px;
    border-radius: 999px;
    background: var(--acc);
    color: #111;
    font-size: 13px;
    line-height: 22px;
    font-variant-numeric: tabular-nums;
  }

  .user {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    font-size: 14px;
  }

  .user span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .user button {
    flex-shrink: 0;
  }

  /* Schmal: Name und Abmelden oben, die Tabs darunter über die ganze Breite */
  @media (max-width: 820px) {
    .inner {
      grid-template-columns: 1fr auto;
    }

    nav {
      grid-row: 2;
      grid-column: 1 / -1;
    }

    nav button {
      flex: 1 1 auto;
      padding: 0 10px;
    }
  }

  @media (max-width: 480px) {
    .user span {
      display: none;
    }
  }
</style>
