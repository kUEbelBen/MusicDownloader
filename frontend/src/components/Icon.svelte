<script lang="ts" module>
  // Eigene Symbole statt Emojis, die sehen auf jedem Gerät anders aus.
  // Jeder Eintrag ist eine Liste von SVG-Pfaden in einem Feld von 24 × 24.
  const PATHS = {
    download: ['M12 4v11', 'm6.5 10.5 5.5 5.5 5.5-5.5', 'M5 20h14'],
    check: ['m5 12.5 4.5 4.5L19 7.5'],
    x: ['M6.5 6.5l11 11', 'M17.5 6.5l-11 11'],
    plus: ['M12 5v14', 'M5 12h14'],
    trash: ['M4 7h16', 'M9.5 7V4.5h5V7', 'M6.5 7l1 12.5h9l1-12.5', 'M10 11v5', 'M14 11v5'],
    retry: ['M4.5 12a7.5 7.5 0 1 0 2.3-5.4', 'M4.5 4.5v4.5H9'],
    play: ['M8 5.5v13l10.5-6.5z'],
    pause: ['M8.5 5.5v13', 'M15.5 5.5v13'],
    volume: [
      'M4 9.5h3.5L12 5.5v13l-4.5-4H4z',
      'M15.5 9a4 4 0 0 1 0 6',
      'M18 6.5a7.5 7.5 0 0 1 0 11',
    ],
    volumeLow: ['M4 9.5h3.5L12 5.5v13l-4.5-4H4z', 'M15.5 9a4 4 0 0 1 0 6'],
    mute: ['M4 9.5h3.5L12 5.5v13l-4.5-4H4z', 'm16 9.5 5 5', 'm21 9.5-5 5'],
    headphones: [
      'M4 14v-2a8 8 0 0 1 16 0v2',
      'M5 14h1a1.5 1.5 0 0 1 1.5 1.5v3A1.5 1.5 0 0 1 6 20H5a1.5 1.5 0 0 1-1.5-1.5v-3A1.5 1.5 0 0 1 5 14z',
      'M18 14h1a1.5 1.5 0 0 1 1.5 1.5v3A1.5 1.5 0 0 1 19 20h-1a1.5 1.5 0 0 1-1.5-1.5v-3A1.5 1.5 0 0 1 18 14z',
    ],
    back: ['M19 12H5', 'm11 6-6 6 6 6'],
  }
  export type IconName = keyof typeof PATHS
</script>

<script lang="ts">
  let { name, size = 18 }: { name: IconName; size?: number } = $props()
</script>

<svg
  viewBox="0 0 24 24"
  width={size}
  height={size}
  fill={name === 'play' ? 'currentColor' : 'none'}
  stroke="currentColor"
  stroke-width="2.4"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
>
  {#each PATHS[name] as d (d)}
    <path {d} />
  {/each}
</svg>

<style>
  svg {
    display: block;
    flex-shrink: 0;
  }
</style>
