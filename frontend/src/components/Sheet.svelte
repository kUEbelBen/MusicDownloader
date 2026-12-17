<script lang="ts">
  /**
   * Panel, das von unten hochfährt. Schließen: Kreuz, Esc, Klick daneben oder am Kopf nach
   * unten ziehen. <dialog> hält die Tastatur im Panel und gibt sie danach zurück.
   */
  import type { Snippet } from 'svelte'

  import Icon from './Icon.svelte'

  let { title, onClose, children }: { title: string; onClose: () => void; children: Snippet } =
    $props()

  let closing = $state(false)
  let drag = $state(0)
  let startY = $state<number | null>(null)

  function open(dialog: HTMLDialogElement) {
    dialog.showModal()
    // Am Handy nicht: Dort würde sofort die Bildschirmtastatur aufspringen
    if (matchMedia('(hover: hover)').matches) dialog.querySelector('input')?.focus()
  }

  function close() {
    if (closing) return
    closing = true
    setTimeout(onClose, 200) // erst herunterfahren, siehe CSS
  }

  function down(event: PointerEvent) {
    if ((event.target as Element).closest('button')) return
    startY = event.clientY
    ;(event.currentTarget as Element).setPointerCapture(event.pointerId)
  }

  function move(event: PointerEvent) {
    if (startY !== null) drag = Math.max(0, event.clientY - startY)
  }

  function up() {
    if (startY === null) return
    startY = null
    if (drag > 80) close()
    else drag = 0
  }
</script>

<!-- Der Klick daneben trifft das <dialog> selbst, alles andere liegt im Panel -->
<dialog
  {@attach open}
  aria-label={title}
  class:closing
  class:dragging={startY !== null}
  style:--drag="{drag}px"
  oncancel={(event) => {
    event.preventDefault()
    close()
  }}
  onclick={(event) => {
    if (event.target === event.currentTarget) close()
  }}
>
  <div class="panel">
    <header
      role="presentation"
      onpointerdown={down}
      onpointermove={move}
      onpointerup={up}
      onpointercancel={up}
    >
      <i></i>
      <h2>{title}</h2>
      <button aria-label="Schließen" onclick={close}><Icon name="x" /></button>
    </header>
    {@render children()}
  </div>
</dialog>

<style>
  dialog {
    width: 100%;
    max-width: 560px;
    max-height: min(80dvh, 640px);
    margin: auto auto 0;
    padding: 0;
    border: 0;
    border-radius: 26px 26px 0 0;
    background: var(--raised);
    color: var(--ink);
    transform: translateY(var(--drag));
    transition: transform 0.2s;
    animation: rise 0.45s cubic-bezier(0.2, 0.9, 0.2, 1);
  }

  dialog::backdrop {
    background: rgba(0, 0, 0, 0.6);
    animation: fade 0.25s;
    transition: opacity 0.2s;
  }

  .dragging {
    transition: none;
  }

  .closing {
    transform: translateY(100%);
  }

  .closing::backdrop {
    opacity: 0;
  }

  @keyframes rise {
    from {
      transform: translateY(100%);
    }
  }

  @keyframes fade {
    from {
      opacity: 0;
    }
  }

  .panel {
    display: flex;
    flex-direction: column;
    max-height: inherit;
    padding: 0 20px calc(20px + env(safe-area-inset-bottom, 0px));
  }

  header {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 44px;
    align-items: center;
    gap: 4px 12px;
    padding: 10px 0 12px;
    touch-action: none; /* sonst scrollt der Browser statt zu ziehen */
    cursor: grab;
  }

  i {
    grid-column: 1 / -1;
    justify-self: center;
    width: 44px;
    height: 5px;
    border-radius: 999px;
    background: #5e5e5e;
  }

  h2 {
    font-size: 18px;
    line-height: 1.2;
  }

  button {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--mute);
    cursor: pointer;
  }

  button:hover {
    color: var(--ink);
  }
</style>
