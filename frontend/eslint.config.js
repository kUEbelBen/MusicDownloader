// ESLint prüft den Code auf typische Fehler. Jeder Block unten ist eine
// Schicht Regeln; spätere Blöcke ergänzen oder überschreiben frühere.
import js from '@eslint/js'
import prettier from 'eslint-config-prettier'
import { defineConfig } from 'eslint/config'
import svelte from 'eslint-plugin-svelte'
import globals from 'globals'
import ts from 'typescript-eslint'

import svelteConfig from './svelte.config.js'

export default defineConfig(
  // Nicht prüfen: gebaute Seite und die erzeugten API-Typen
  { ignores: ['dist/', 'src/api/schema.d.ts'] },

  js.configs.recommended, // Grundregeln für JavaScript
  ts.configs.recommended, // dasselbe für TypeScript
  svelte.configs.recommended, // dasselbe für .svelte-Dateien

  // Regeln zur Formatierung abschalten, das übernimmt Prettier
  prettier,
  svelte.configs.prettier,

  // Namen, die es im Browser einfach gibt (window, document, fetch …)
  { languageOptions: { globals: globals.browser } },

  // In .svelte-Dateien steht TypeScript im <script lang="ts">-Teil
  {
    files: ['**/*.svelte', '**/*.svelte.ts'],
    languageOptions: { parserOptions: { parser: ts.parser, svelteConfig } },
  },
)
