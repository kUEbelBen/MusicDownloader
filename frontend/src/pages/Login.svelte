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

<main class="page">
  <div class="hero">
    <div>
      <h1>Finden, laden, hören.</h1>
      <p class="muted">
        Melde dich mit deinem Navidrome-Konto an. Dein Passwort bleibt im Browser, geschickt wird
        nur eine Prüfsumme davon.
      </p>
    </div>
    <div class="tiles" aria-hidden="true">
      <div style="background:#a395ff">Songs</div>
      <div style="background:#ff8a7a">Alben</div>
      <div style="background:#c8f45a">Laden</div>
      <div style="background:#7ff0e6">Playlists</div>
      <div style="background:#ffd88a">Suche</div>
      <div style="background:#ff8ad8">Künstler</div>
    </div>
  </div>

  <form onsubmit={submit}>
    <label>
      Benutzername
      <input bind:value={name} autocomplete="username" autocapitalize="off" required />
    </label>
    <label>
      Passwort
      <input type="password" bind:value={password} autocomplete="current-password" required />
    </label>
    <button class="btn go" disabled={busy}>{busy ? 'Prüfe …' : 'Anmelden'}</button>
    <p class="error" role="alert">{error}</p>
  </form>
</main>

<style>
  .hero {
    display: grid;
    grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
    gap: clamp(20px, 4vw, 56px);
    align-items: end;
  }

  h1 {
    font-size: clamp(36px, 6vw, 68px);
  }

  .hero p {
    margin: 16px 0 0;
    max-width: 46ch;
  }

  .tiles {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    aspect-ratio: 3 / 2;
    container-type: inline-size; /* damit die Schrift unten cqw benutzen kann */
  }

  .tiles div {
    border-radius: 14px;
    display: flex;
    align-items: flex-end;
    padding: 10px;
    font-family: var(--head);
    font-weight: 800;
    /* Wächst mit der Breite der Kacheln, "Playlists" passt so immer ganz hinein */
    font-size: clamp(11px, 3.9cqw, 20px);
    line-height: 1;
    color: #111;
    overflow: hidden;
  }

  form {
    display: grid;
    gap: 14px;
    max-width: 420px;
    margin-top: clamp(28px, 4vw, 48px);
  }

  label {
    display: grid;
    gap: 6px;
    font-weight: 700;
    font-size: 14px;
  }

  input {
    background: var(--field);
    border: 1px solid #3a3940;
    color: var(--ink);
    border-radius: 10px;
    padding: 12px;
    font-size: 16px; /* ab 16px zoomt iOS beim Antippen nicht hinein */
  }

  .error {
    color: var(--bad);
    font-weight: 700;
    min-height: 1.5em;
    margin: 0;
  }

  @media (max-width: 720px) {
    .hero {
      grid-template-columns: minmax(0, 1fr);
    }
    .tiles {
      aspect-ratio: 3 / 1.4;
    }
  }
</style>
