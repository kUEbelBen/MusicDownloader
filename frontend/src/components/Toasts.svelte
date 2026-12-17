<script lang="ts">
  import { dismiss, toasts } from '../toasts.svelte'
</script>

<!-- role="status": Vorleseprogramme sagen neue Meldungen an -->
<div class="stack" role="status">
  {#each toasts as t (t.id)}
    <button class="toast" class:error={t.error} title="Schließen" onclick={() => dismiss(t.id)}>
      {t.text}
    </button>
  {/each}
</div>

<style>
  .stack {
    position: fixed;
    z-index: 60;
    inset-inline: 16px;
    /* --player: Höhe der Player-Leiste, 0 wenn sie zu ist */
    bottom: calc(20px + var(--player, 0px) + env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    pointer-events: none; /* neben den Meldungen bleibt alles anklickbar */
  }

  .toast {
    pointer-events: auto;
    max-width: 520px;
    border: 1px solid var(--edge);
    background: #111;
    color: #fff;
    padding: 10px 18px;
    border-radius: 22px; /* einzeilig eine Pille, mehrzeilig trotzdem ordentlich */
    font-size: 14px;
    font-weight: 700;
    line-height: 1.4;
    text-align: center;
    overflow-wrap: anywhere;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
    cursor: pointer;
    animation: rise 0.25s cubic-bezier(0.2, 0.9, 0.2, 1);
  }

  .error {
    border-color: var(--bad);
    color: var(--bad);
  }

  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(12px);
    }
  }
</style>
