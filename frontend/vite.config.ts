/// <reference types="vitest/config" />
// Die Zeile oben macht TypeScript den Abschnitt "test" (Vitest) bekannt.
import { hostname } from 'node:os'

import { svelte } from '@sveltejs/vite-plugin-svelte'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [svelte()],

  // Die Seite läuft direkt unter /.
  base: '/',

  server: {
    // Auch von anderen Geräten im Heimnetz erreichbar (nicht nur vom Pi selbst).
    host: true,
    // Vite lehnt unbekannte Rechnernamen ab. Den eigenen erlauben, sonst ginge
    // nur die IP-Adresse.
    allowedHosts: [hostname()],

    // Fester Port: Ist er belegt, lieber ein Fehler als still ein anderer.
    port: 5174,
    strictPort: true,

    // Beim Entwickeln leitet Vite Anfragen an die API an das FastAPI-Backend weiter.
    proxy: {
      '/api': 'http://127.0.0.1:8096',
    },
  },

  test: {
    // Tests liegen direkt neben dem Code: md5.ts → md5.test.ts
    include: ['src/**/*.test.ts'],
  },
})
