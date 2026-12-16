import { mount } from 'svelte'

// Schriften (nur die Stärken, die wir benutzen)
import '@fontsource/inter-tight/400.css'
import '@fontsource/inter-tight/500.css'
import '@fontsource/inter-tight/700.css'
import '@fontsource/inter-tight/800.css'
import '@fontsource/inter-tight/900.css'
import '@fontsource/unbounded/600.css'
import '@fontsource/unbounded/800.css'

import './app.css'
import App from './App.svelte'

const app = mount(App, {
  target: document.getElementById('app')!,
})

export default app
