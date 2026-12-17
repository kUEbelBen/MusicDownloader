<script lang="ts">
  import { ApiError, login, type UserInfo } from '../api/client'

  // Props: was die Elternkomponente (App) hereingibt
  let { onLogin }: { onLogin: (user: UserInfo) => void } = $props()

  // $state: Ändert sich der Wert, aktualisiert Svelte die Anzeige von selbst.
  let name = $state('')
  let password = $state('')
  let error = $state('')
  let busy = $state(false)

  async function submit(event: SubmitEvent) {
    event.preventDefault() // sonst würde der Browser die Seite neu laden
    busy = true
    error = ''
    try {
      onLogin(await login(name.trim(), password))
    } catch (e) {
      error = e instanceof ApiError ? e.message : 'Anmeldung fehlgeschlagen.'
    } finally {
      busy = false
    }
  }
</script>

<main>
  <form onsubmit={submit}>
    <img src="/icon.svg" alt="" width="72" height="72" />
    <h1>MusicDownloader</h1>
    <p class="muted">Melde dich mit deinem Navidrome-Konto an</p>

    <label>
      Benutzername
      <input
        bind:value={name}
        autocomplete="username"
        autocapitalize="off"
        autocorrect="off"
        spellcheck="false"
        required
      />
    </label>
    <label>
      Passwort
      <input type="password" bind:value={password} autocomplete="current-password" required />
    </label>
    <p class="error" role="alert">{error}</p>
    <button class="btn go" disabled={busy}>{busy ? 'Prüfe …' : 'Anmelden'}</button>

    <p class="note">Dein Passwort bleibt im Browser. Geschickt wird nur eine Prüfsumme davon.</p>
  </form>
</main>

<style>
  main {
    min-height: 100dvh; /* dvh: sichtbare Höhe, auch wenn am Handy Leisten im Weg sind */
    display: grid;
    place-items: center;
    padding: max(32px, env(safe-area-inset-top, 0px)) 24px
      max(32px, env(safe-area-inset-bottom, 0px));
    background: radial-gradient(
        ellipse 900px 520px at 50% -120px,
        color-mix(in srgb, var(--acc) 26%, transparent),
        transparent
      )
      no-repeat;
  }

  form {
    display: grid;
    gap: 16px;
    width: 100%;
    max-width: 360px;
  }

  img {
    justify-self: center;
    border-radius: 17px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.4);
  }

  h1 {
    margin-top: 8px;
    font-size: clamp(24px, 7vw, 30px);
    text-align: center;
  }

  .muted {
    margin: -6px 0 16px;
    text-align: center;
  }

  label {
    display: grid;
    gap: 8px;
    font-weight: 700;
    font-size: 14px;
  }

  input {
    min-height: 50px;
    padding: 0 14px;
    border: 1px solid var(--edge);
    border-radius: 8px;
    background: var(--bg);
    color: var(--ink);
    font-size: 16px; /* ab 16px zoomt iOS beim Antippen nicht hinein */
  }

  input:hover {
    border-color: var(--mute);
  }

  input:focus-visible {
    outline: 2px solid var(--acc);
    outline-offset: -1px;
    border-color: transparent;
  }

  .btn {
    min-height: 50px;
    font-size: 16px;
  }

  .error {
    margin: 0;
    color: var(--bad);
    font-size: 14px;
    font-weight: 700;
  }

  /* Ohne Fehler keine Lücke. Das Element bleibt da, damit Vorleseprogramme Neues melden. */
  .error:empty {
    margin-top: -16px;
  }

  .note {
    margin: 8px 0 0;
    color: var(--mute);
    font-size: 13px;
    text-align: center;
  }
</style>
