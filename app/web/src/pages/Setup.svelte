<script>
  import { connect } from "../lib/api.js";
  import Icon from "../lib/Icon.svelte";
  import { buzz, rise } from "../lib/motion.js";

  let { ondone } = $props();
  let address = $state("");
  let key = $state("");
  let failure = $state("");
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    buzz();
    busy = true;
    failure = "";
    try {
      await connect(address, key);
      ondone();
    } catch (error) {
      failure = error.message;
    } finally {
      busy = false;
    }
  }
</script>

<main>
  <div class="orb" in:rise><Icon name="wave" size={34} /></div>
  <h1>Welcome to Eloqui</h1>
  <p class="soft">Eloqui works with your own server. Turn Tailscale on, then enter what the server's installer printed.</p>
  <form class="card" onsubmit={submit} in:rise={{ delay: 80 }}>
    <label>Server address<input bind:value={address} placeholder="100.x.y.z:8765" autocapitalize="off" autocomplete="off" spellcheck="false" required /></label>
    <label>Server key<input type="password" bind:value={key} placeholder="from ~/.eng-key on the server" autocapitalize="off" autocomplete="off" spellcheck="false" required /></label>
    <button class="on" disabled={busy}>{busy ? "Connecting…" : "Connect"}</button>
    {#if failure}<p class="soft">Not connected: {failure}</p>{/if}
  </form>
  <p class="soft">No server yet? Follow the setup guide in the project's README.</p>
</main>

<style>
  main { text-align: center; padding-top: 8vh; }
  .orb { width: 76px; height: 76px; margin: 0 auto 16px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--on); }
  form { text-align: left; margin-top: 18px; }
  label { display: block; font-size: 14px; margin-bottom: 12px; }
  input { display: block; width: 100%; margin-top: 4px; font: inherit; color: var(--ink); background: var(--bg); border: 1px solid var(--line); border-radius: 12px; padding: 11px 12px; outline-color: var(--accent); }
  button { width: 100%; }
</style>
