<script lang="ts">
  /** Rückfrage vor etwas, das sich nicht rückgängig machen lässt. */
  import Sheet from './Sheet.svelte'

  let {
    title,
    text,
    action,
    onConfirm,
    onClose,
  }: {
    title: string
    text: string
    action: string
    onConfirm: () => void
    onClose: () => void
  } = $props()
</script>

<Sheet {title} {onClose}>
  <p class="muted">{text}</p>
  <div>
    <button class="btn ghost" onclick={onClose}>Abbrechen</button>
    <button
      class="btn bad"
      onclick={() => {
        onConfirm()
        onClose()
      }}
    >
      {action}
    </button>
  </div>
</Sheet>

<style>
  p {
    margin: 0 0 20px;
    overflow-wrap: anywhere;
  }

  div {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }

  .bad {
    background: var(--bad);
  }
</style>
