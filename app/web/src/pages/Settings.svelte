<script>
  import { disconnect, post } from "../lib/api.js";
  import Icon from "../lib/Icon.svelte";
  import { buzz, rise } from "../lib/motion.js";
  import { say } from "../lib/speech.js";
  import { choose, current, isDark, MODES, THEMES } from "../lib/theme.js";
  import { useRead } from "../lib/use.svelte.js";

  const server = useRead("/dashboard?track=english");
  const backup = useRead("/sync");
  let asked = $state("");
  let { ondisconnect } = $props();
  const address = window.shell.server();

  function change() {
    buzz();
    disconnect();
    ondisconnect();
  }
  let voices = $state.raw([]);
  let voice = $state({ name: "", rate: 0.92 });
  const SAMPLE = "Nice work today. You told that story clearly. Shall we try one more sentence, a little slower?";

  function loadVoices() {
    voices = JSON.parse(window.shell.voices?.() ?? "[]");
    voice = JSON.parse(window.shell.voiceSettings?.() ?? '{"name":"","rate":0.92}');
  }
  loadVoices();
  // the voice engine may still be starting when this page opens
  $effect(() => {
    if (voices.length) return;
    const timer = setTimeout(loadVoices, 800);
    return () => clearTimeout(timer);
  });

  function setVoice(change) {
    voice = { ...voice, ...change };
    window.shell.setVoice(voice.name, Number(voice.rate));
  }

  function preview() {
    buzz();
    window.shell.setVoice(voice.name, Number(voice.rate));
    setTimeout(() => say(SAMPLE), 150);
  }

  const label = (v, i) => `${v.country || "English"} · voice ${i + 1}${v.online ? " · online, more natural" : ""}`;
  let settings = $state(current());
  const set = (change) => { buzz(); settings = { ...settings, ...change }; choose(settings); };

  async function backUp() {
    buzz();
    try {
      await post("/sync");
      asked = "Started. Check again in a minute.";
    } catch (error) {
      asked = `Not started: ${error.message}.`;
    }
  }
</script>

<h1>Settings</h1>
<section class="card" in:rise>
  <h2>Appearance</h2>
  <div class="modes">
    {#each MODES as mode}
      <button class:on={settings.mode === mode} onclick={() => set({ mode })}>{mode}</button>
    {/each}
  </div>
  <div class="themes">
    {#each THEMES as theme}
      <button class="theme" class:picked={settings.theme === theme} aria-pressed={settings.theme === theme}
        data-theme={theme} data-mode={isDark(settings.mode) ? "dark" : "light"} onclick={() => set({ theme })}>
        <span class="preview"><i></i><i></i>{#if settings.theme === theme}<span class="tick"><Icon name="check" size={14} /></span>{/if}</span>
        <span class="label">{theme}</span>
      </button>
    {/each}
  </div>
</section>
<section class="card" in:rise={{ delay: 40 }}>
  <h2>Reading voice</h2>
  {#if voices.length}
    <select value={voice.name} onchange={(e) => { setVoice({ name: e.currentTarget.value }); preview(); }}>
      {#each voices as v, i (v.name)}<option value={v.name}>{label(v, i)}</option>{/each}
    </select>
    <label class="soft">Speed: {Number(voice.rate).toFixed(2)}
      <input type="range" min="0.75" max="1.15" step="0.01" value={voice.rate} oninput={(e) => setVoice({ rate: Number(e.currentTarget.value) })} />
    </label>
    <div class="row"><button class="on" onclick={preview}>Preview</button><button onclick={() => window.shell.hush()}>Stop</button></div>
    <p class="soft">Try a few; “online” voices usually sound smoother and send the text to Google.</p>
  {:else}
    <p class="soft">Looking for voices…</p>
  {/if}
</section>
<section class="card" in:rise={{ delay: 60 }}>
  <h2>Server</h2>
  <p><span class="status" class:ok={!server.note}></span>{server.note || "Connected."}</p>
  <p class="soft">{address}</p>
  <div class="row">
    <button onclick={() => { buzz(); server.reload(); }}>Check again</button>
    <button onclick={change}>Change server</button>
  </div>
</section>
<section class="card" in:rise={{ delay: 120 }}>
  <h2>GitHub backup</h2>
  {#if backup.note && backup.note !== "Loading…"}<p class="soft">{backup.note}</p>{/if}
  {#if backup.data && !backup.data.configured}
    <p>Not set up yet.</p>
  {:else if backup.data}
    <p><span class="status" class:ok={backup.data.pushed && !backup.data.error}></span>{backup.data.pushed ? `Last backup: ${new Date(backup.data.pushed).toLocaleString()}` : "No backup since the server started."}</p>
    {#if backup.data.error}<p class="soft">Problem: {backup.data.error}</p>{/if}
    <div class="row"><button class="on" onclick={backUp}>Back up now</button><button onclick={backup.reload}>Check</button></div>
    {#if asked}<p class="soft">{asked}</p>{/if}
  {/if}
</section>

<style>
  select { width: 100%; font: inherit; color: var(--ink); background: var(--bg); border: 1px solid var(--line); border-radius: 12px; padding: 11px; margin-bottom: 10px; }
  label { display: block; margin-bottom: 10px; }
  input[type="range"] { width: 100%; accent-color: var(--accent); }
  .modes { display: flex; background: var(--bg); border-radius: 999px; padding: 3px; margin-bottom: 14px; }
  .modes button { flex: 1; border: 0; background: none; text-transform: capitalize; min-height: 38px; }
  .modes button.on { background: var(--accent); }
  .themes { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .theme { border-radius: 14px; padding: 6px; background: var(--bg); color: var(--ink); border: 2px solid var(--line); }
  .theme.picked { border-color: var(--accent); }
  .preview { position: relative; display: block; height: 42px; border-radius: 9px; background: var(--card); border: 1px solid var(--line); }
  .preview i { position: absolute; left: 8px; height: 6px; border-radius: 3px; }
  .preview i:first-child { top: 10px; width: 55%; background: var(--ink); opacity: .75; }
  .preview i:nth-child(2) { top: 24px; width: 35%; background: var(--accent); }
  .tick { position: absolute; right: 5px; bottom: 5px; width: 20px; height: 20px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--on); }
  .label { display: block; font-size: 12px; text-transform: capitalize; margin-top: 4px; }
  .status { display: inline-block; width: 9px; height: 9px; border-radius: 50%; border: 2px solid var(--soft); margin-right: 8px; }
  .status.ok { background: var(--accent); border-color: var(--accent); }
</style>
