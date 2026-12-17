<script lang="ts">
  /** Schieberegler: dünne Linie, links in Limette gefüllt. */
  let {
    label,
    value,
    max,
    step,
    onInput,
  }: {
    label: string
    value: number
    max: number
    step: number
    onInput: (value: number) => void
  } = $props()
</script>

<input
  type="range"
  aria-label={label}
  min="0"
  {max}
  {step}
  {value}
  style="--p:{(value / max) * 100}%"
  oninput={(event) => onInput(Number(event.currentTarget.value))}
/>

<style>
  input {
    flex: 1;
    width: 100%;
    height: 44px; /* große Fläche zum Greifen, sichtbar ist nur die Linie */
    margin: 0;
    appearance: none;
    background: none;
    cursor: pointer;
  }

  input::-webkit-slider-runnable-track {
    height: 4px;
    border-radius: 999px;
    background: linear-gradient(to right, var(--acc) var(--p), var(--edge) var(--p));
  }

  input::-moz-range-track {
    height: 4px;
    border-radius: 999px;
    background: var(--edge);
  }

  input::-moz-range-progress {
    height: 4px;
    border-radius: 999px;
    background: var(--acc);
  }

  input::-webkit-slider-thumb {
    appearance: none;
    width: 14px;
    height: 14px;
    margin-top: -5px;
    border-radius: 50%;
    background: var(--ink);
  }

  input::-moz-range-thumb {
    width: 14px;
    height: 14px;
    border: 0;
    border-radius: 50%;
    background: var(--ink);
  }
</style>
