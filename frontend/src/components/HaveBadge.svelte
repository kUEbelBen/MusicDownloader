<script lang="ts">
  import type { Badge } from '../library/have'
  import Icon from './Icon.svelte'
  import Spinner from './Spinner.svelte'

  let { badge }: { badge: Badge } = $props()
</script>

{#if badge?.kind === 'busy'}
  <span class="busy" title="{badge.count} Titel noch in der Warteschlange">
    <Spinner size={11} />Lädt
  </span>
{:else if badge?.kind === 'all'}
  <span class="all" title="Komplett heruntergeladen"><Icon name="check" size={13} />Vorhanden</span>
{:else if badge?.kind === 'part'}
  <span class="part" title="{badge.have} von {badge.total} Titeln heruntergeladen">
    {badge.have}/{badge.total}
  </span>
{/if}

<style>
  span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 800;
    line-height: 1.4;
    background: rgba(18, 18, 18, 0.86);
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4);
  }

  .all {
    background: var(--acc);
    color: #111;
  }

  .part,
  .busy {
    color: var(--busy);
  }
</style>
