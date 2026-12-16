<script lang="ts">
  import { coverUrl } from '../format'

  // size: angezeigte Breite in Pixeln. Geladen wird das Doppelte, für scharfe Bildschirme.
  let { url, size, round = false }: { url: string | null; size: number; round?: boolean } = $props()

  // Für manche Künstler nennt Deezer eine Adresse, unter der es kein Bild gibt
  let broken = $state<string | null>(null)
</script>

{#if url && url !== broken}
  <img
    src={coverUrl(url, size * 2)}
    alt=""
    loading="lazy"
    class:round
    onerror={() => (broken = url)}
  />
{:else}
  <div class:round></div>
{/if}

<style>
  img,
  div {
    display: block;
    width: 100%;
    aspect-ratio: 1;
    object-fit: cover;
    background: var(--line);
    border-radius: inherit;
  }

  .round {
    border-radius: 50%;
  }
</style>
