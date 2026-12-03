<script>
  import { onMount, tick } from "svelte";
  import { get, post, upload } from "../lib/api.js";
  import { readRequest } from "../lib/commands.js";
  import { say } from "../lib/speech.js";
  import Icon from "../lib/Icon.svelte";
  import Markdown from "../lib/Markdown.svelte";
  import { buzz, rise, unfold } from "../lib/motion.js";
  import TrackToggle from "../lib/TrackToggle.svelte";

  // The parent recreates this page when the track changes.
  let { track, onpick } = $props();
  const SIDES = {
    english: {
      title: "What shall we practise?",
      box: "Message your coach",
      starters: ["What should I practise today?", "Ask me a speaking question", "Explain my most common mistake", "Quiz me on articles"],
    },
    interview: {
      title: "Ready for your mock interview?",
      box: "Answer the interviewer",
      starters: ["Start a mock interview", "Ask me about myself", "Help me prepare an introduction", "What should I work on?"],
    },
  };
  const side = $derived(SIDES[track]);
  let messages = $state([]);
  let held = $state([]); // practice recordings waiting: {id, name, state, text, edited, note}
  let draft = $state("");
  let note = $state("");
  let mode = $state(null); // null, "record" or "speech"
  let paused = $state(false);
  let seconds = $state(0);
  let levels = $state(Array(28).fill(0));
  let words = $state({ done: "", partial: "" });
  let sending = $state(false);
  let loaded = $state(false);
  let away = $state(false); // scrolled up from the latest message
  let playing = $state(null);
  let copied = $state(null);
  let box = $state();
  let composer = $state(0);
  let readNext = null;
  let alive = true;
  let timers = [];

  const waiting = $derived(messages.some((m) => m.state === "pending"));
  const replies = () => messages.filter((m) => m.role === "assistant" && m.state === "done");
  const quiet = $derived(mode === "record" && !paused && seconds > 3 && Math.max(...levels) < 500);

  function every(milliseconds, work) {
    let busy = false;
    timers.push(setInterval(async () => {
      if (busy) return;
      busy = true;
      try { await work(); } finally { busy = false; }
    }, milliseconds));
  }

  const nearEnd = () => window.innerHeight + window.scrollY > document.body.scrollHeight - 220;

  async function toEnd(smooth = true) {
    await tick();
    window.scrollTo({ top: document.body.scrollHeight, behavior: smooth ? "smooth" : "auto" });
  }

  async function refresh() {
    try {
      const view = await get(`/chats?track=${track}`);
      if (!alive) return;
      const follows = nearEnd();
      messages = view.messages;
      loaded = true;
      note = "";
      if (readNext) {
        const found = messages.find((m) => m.id === readNext && m.state === "done");
        if (found) { readNext = null; play(found); }
      }
      if (follows) toEnd();
    } catch (error) {
      loaded = true;
      note = `Not updated: ${error.message}.`;
    }
  }

  /* Each recording on the phone is uploaded, waits for its transcript, and is
     removed once the server has checked or discarded it. */
  async function follow() {
    const here = JSON.parse(window.shell.recordings()).filter((r) => r.track === track);
    const next = [];
    for (const r of here) {
      const name = `${r.id}.${r.track}.m4a`;
      const old = held.find((h) => h.id === r.id);
      const item = { id: r.id, name, state: old?.state ?? "uploading", text: old?.text ?? "", edited: old?.edited ?? "", note: "" };
      try {
        const status = await get(`/sessions/${r.id}`);
        item.state = status.state;
        if (status.state === "done") { window.shell.forget(name); continue; }
        if (status.state === "ready" && !item.text) item.text = item.edited = status.transcript;
        if (status.state === "failed") item.note = status.error;
      } catch (error) {
        if (error.status === 404) {
          item.state = "uploading";
          try { await upload(name); } catch (failure) { item.note = failure.message; }
        } else item.note = error.message;
      }
      next.push(item);
    }
    if (!alive) return;
    // keep what was typed while the server was being asked
    for (const item of next) item.edited = held.find((h) => h.id === item.id)?.edited || item.edited;
    held = next;
  }

  function play(message) {
    if (playing === message.id) { window.shell.hush(); playing = null; return; }
    playing = message.id;
    say(message.text);
  }

  function copy(message) {
    window.shell.copy?.(message.text);
    copied = message.id;
    setTimeout(() => (copied = null), 1500);
  }

  async function send(text, recording) {
    const asked = recording ? null : readRequest(text);
    if (asked === "replay") {
      const last = replies().at(-1);
      if (last) { playing = null; play(last); }
      return true;
    }
    sending = true;
    buzz();
    try {
      const result = await post("/chats/message", { track, text, ...(recording && { recording }) });
      if (asked === "aloud") readNext = result.reply;
      await refresh();
      toEnd();
      return true;
    } catch (error) {
      note = `Not sent: ${error.message}.`;
      return false;
    } finally {
      sending = false;
    }
  }

  async function sendDraft(text = draft.trim()) {
    if (text && !waiting && !sending && (await send(text))) {
      if (text === draft.trim()) draft = "";
    }
  }

  async function sendHeld(item) {
    const text = item.edited.trim() || item.text || "(no speech recognised)";
    if (await send(text, item.id)) held = held.filter((h) => h.id !== item.id);
  }

  async function discardHeld(item) {
    try {
      await post(`/sessions/${item.id}/discard`);
    } catch (error) {
      if (error.status !== 404) { note = `Not discarded: ${error.message}.`; return; }
    }
    window.shell.forget(item.name);
    held = held.filter((h) => h.id !== item.id);
  }

  async function newChat() {
    buzz();
    try {
      await post("/chats/new", { track });
      window.shell.hush();
      await refresh();
    } catch (error) {
      note = `Not ended: ${error.message}.`;
    }
  }

  function begin(kind) {
    buzz();
    note = "";
    words = { done: "", partial: "" };
    seconds = 0;
    levels = Array(28).fill(0);
    paused = false;
    playing = null;
    if (kind === "record") window.shell.record("start", track);
    else { mode = "speech"; window.shell.speech("start"); }
  }

  function pause() {
    buzz();
    if (mode === "record") window.shell.record(paused ? "resume" : "pause", track);
    else if (paused) { paused = false; window.shell.speech("start"); }
    else { paused = true; window.shell.speech("stop"); }
  }

  let finishing = false;
  function stop() {
    buzz();
    if (mode === "record") return window.shell.record("stop", track);
    if (paused) return keepWords();
    finishing = true;
    window.shell.speech("stop");
  }

  function keepWords() {
    const said = `${words.done} ${words.partial}`.trim();
    if (said) draft = `${draft} ${said}`.trim();
    mode = null;
    finishing = false;
  }

  function discard() {
    buzz();
    if (mode === "record") window.shell.record("discard", track);
    else window.shell.speech("cancel");
    mode = null;
    finishing = false;
  }

  function heard({ source, kind, text }) {
    if (source === "record") {
      if (kind === "started") { mode = "record"; paused = false; }
      else if (kind === "paused") paused = true;
      else if (kind === "level") levels = [...levels.slice(1), Number(text)];
      else if (kind === "saved") { mode = null; follow().then(() => toEnd()); }
      else if (kind === "discarded") mode = null;
      else if (kind === "error") { mode = null; note = text; }
    } else if (source === "speech" && mode === "speech") {
      if (kind === "partial") words.partial = text;
      else if (kind === "final") words = { done: `${words.done} ${text}`.trim(), partial: "" };
      else if (kind === "end") {
        words = { done: `${words.done} ${words.partial}`.trim(), partial: "" };
        if (finishing) keepWords();
        else paused = true;
      } else if (kind === "error") { note = text; keepWords(); }
    } else if (source === "voice") {
      if (kind === "done") playing = null;
      else if (kind === "error") { playing = null; note = text; }
    }
  }

  // Swiping to another page is held off while the microphone is on.
  $effect(() => {
    if (mode) document.body.dataset.busy = "1";
    else delete document.body.dataset.busy;
  });

  // The message box grows with its text, up to a few lines.
  $effect(() => {
    draft;
    if (!box) return;
    box.style.height = "auto";
    box.style.height = `${Math.min(box.scrollHeight, 130)}px`;
  });

  onMount(() => {
    // another page may have left a message to start with
    draft = sessionStorage.getItem("draft") ?? "";
    sessionStorage.removeItem("draft");
    window.onShell = heard;
    refresh().then(() => toEnd(false));
    follow();
    every(800, async () => { if (waiting) await refresh(); });
    every(4000, async () => { if (held.length) await follow(); });
    let ticks = 0;
    every(150, async () => {
      if (!mode || paused) return;
      if (mode === "record") window.shell.record("level", track);
      ticks += 1;
      if (ticks % 7 === 0) seconds += 1;
    });
    return () => {
      alive = false;
      delete document.body.dataset.busy;
      timers.forEach(clearInterval);
      if (mode === "record") window.shell.record("stop", track);
      if (mode === "speech") window.shell.speech("cancel");
      window.onShell = null;
      window.shell.hush();
    };
  });

  const clock = $derived(`${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`);
  const WORKING = { uploading: "Uploading", queued: "Waiting in line", transcribing: "Transcribing, this can take a few minutes", checking: "Checking" };
</script>

<svelte:window onscroll={() => (away = !nearEnd())} />

<header>
  <TrackToggle {track} {onpick} labels={["English coach", "Interviewer"]} disabled={!!mode || sending} />
  <button class="icon-button" aria-label="New chat" onclick={newChat} disabled={!messages.length || waiting}><Icon name="plus" /></button>
</header>

{#if loaded && !messages.length && !held.length}
  <div class="empty" in:rise>
    <div class="orb"><Icon name="wave" size={30} /></div>
    <h2>{side.title}</h2>
    <p class="soft"><b>Practice</b> checks your speech and counts for progress.<br /><b>Quick talk</b> is fast dictation and does not count.</p>
    <div class="starters">
      {#each side.starters as starter, i}
        <button in:rise={{ delay: 80 + i * 60 }} onclick={() => sendDraft(starter)}>{starter}</button>
      {/each}
    </div>
  </div>
{/if}

<div class="thread">
  {#each messages as m (m.id)}
    <article class={m.role} in:rise>
      {#if m.role === "user"}
        <div class="bubble">{m.text}</div>
      {:else}
        <div class="avatar" class:busy={m.state === "pending"}><Icon name="wave" size={16} /></div>
        <div class="answer">
          {#if m.text}<Markdown source={m.text} />{/if}
          {#if m.state === "pending"}<div class="dots" aria-label="Claude is replying"><i></i><i></i><i></i></div>{/if}
          {#if m.state === "failed"}<p class="soft">That reply failed: {m.error}</p>{/if}
          {#if m.state === "done"}
            <div class="actions">
              <button aria-label={playing === m.id ? "Stop reading" : "Read aloud"} class:live={playing === m.id} onclick={() => play(m)}><Icon name={playing === m.id ? "stop" : "play"} size={16} /></button>
              <button aria-label="Copy" onclick={() => copy(m)}><Icon name={copied === m.id ? "check" : "copy"} size={16} /></button>
            </div>
          {/if}
        </div>
      {/if}
    </article>
  {/each}

  {#each held as item (item.id)}
    <section class="card held" in:rise out:unfold>
      <div class="row"><Icon name="mic" size={18} /><h2>Practice recording</h2></div>
      {#if item.state === "ready"}
        <p class="soft">The server heard</p>
        <blockquote>{item.text || "No speech was recognised."}</blockquote>
        {#if item.text}
          <p class="soft">Message to Claude. Edit if you like; the check uses what was heard.</p>
          <textarea rows="4" bind:value={item.edited}></textarea>
        {/if}
        <div class="row">
          {#if item.text}<button class="on" disabled={sending || waiting} onclick={() => sendHeld(item)}>Send for checking</button>{/if}
          <button onclick={() => discardHeld(item)}>Discard</button>
        </div>
      {:else if item.state === "failed"}
        <p>Transcription failed.</p>
        <p class="soft">{item.note}</p>
        <div class="row">
          <button class="on" onclick={() => upload(item.name).then(follow, (e) => (note = e.message))}>Retry</button>
          <button onclick={() => discardHeld(item)}>Discard</button>
        </div>
      {:else}
        <p class="soft">{WORKING[item.state] ?? item.state}…</p>
        <div class="shimmer"></div>
        {#if item.note}<p class="soft">{item.note}</p>{/if}
      {/if}
    </section>
  {/each}
</div>

{#if note}<p class="soft" transition:unfold>{note}</p>{/if}
<div style:height="{composer + 12}px"></div>

<div class="dock" bind:clientHeight={composer}>
  {#if away && messages.length}
    <button class="icon-button jump" aria-label="Latest message" transition:rise onclick={() => toEnd()}><Icon name="down" size={18} /></button>
  {/if}
  {#if mode}
    <div class="panel" in:rise={{ y: 24 }}>
      <div class="row between">
        <span class="row"><span class="dot" class:paused></span><b>{mode === "record" ? "Practice" : "Quick talk"}</b><span class="soft">{paused ? "paused" : "listening"}</span></span>
        <span class="clock">{clock}</span>
      </div>
      {#if mode === "record"}
        <div class="bars" aria-hidden="true">
          {#each levels as level}<i style:height="{Math.max(Math.min(Math.sqrt(level / 20000), 1) * 100, 6)}%"></i>{/each}
        </div>
        {#if quiet}<p class="soft" transition:unfold>Very quiet. Is the microphone covered?</p>{/if}
      {:else}
        <p class="transcript">{words.done} <i>{words.partial}</i>{#if !words.done && !words.partial}<span class="soft">Start speaking…</span>{/if}</p>
      {/if}
      <div class="controls">
        <button class="round" aria-label="Discard" onclick={discard}><Icon name="close" /></button>
        <button class="round main" class:pulse={!paused} aria-label="Stop and keep" onclick={stop}><Icon name="check" size={30} /></button>
        <button class="round" aria-label={paused ? "Resume" : "Pause"} onclick={pause}><Icon name={paused ? "mic" : "pause"} /></button>
      </div>
    </div>
  {:else}
    <div class="pill" in:rise={{ y: 12 }}>
      <textarea bind:this={box} rows="1" placeholder={side.box} bind:value={draft}></textarea>
      <div class="row between">
        <div class="row">
          <button class="voice practice" onclick={() => begin("record")}><Icon name="mic" size={18} />Practice</button>
          <button class="voice" onclick={() => begin("speech")}><Icon name="wave" size={18} />Quick talk</button>
        </div>
        <button class="icon-button on" aria-label="Send" disabled={!draft.trim() || sending || waiting} onclick={() => sendDraft()}><Icon name="send" /></button>
      </div>
    </div>
  {/if}
</div>

<style>
  header { position: sticky; top: 0; z-index: 2; display: flex; justify-content: space-between; align-items: center; gap: 10px; background: var(--bg); margin: -16px -16px 12px; padding: 10px 16px; }
  .empty { text-align: center; padding: 6vh 0 0; }
  .empty h2 { font-size: 22px; margin: 16px 0 6px; }
  .orb { width: 68px; height: 68px; margin: 0 auto; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--on); animation: breathe 3s ease-in-out infinite; }
  .starters { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 20px; }
  .starters button { border-radius: 16px; text-align: left; font-size: 14px; line-height: 1.35; padding: 12px; }
  article { margin-bottom: 18px; }
  article.user { display: flex; justify-content: flex-end; }
  .bubble { max-width: 84%; background: var(--card); border: 1px solid var(--line); border-radius: 22px 22px 6px 22px; padding: 11px 16px; white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; }
  article.assistant { display: flex; gap: 10px; }
  .avatar { flex: none; width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--on); }
  .avatar.busy { animation: breathe 1.4s ease-in-out infinite; }
  .answer { flex: 1; min-width: 0; padding-top: 2px; }
  .actions { display: flex; gap: 2px; margin: 4px 0 0 -9px; }
  .actions button { width: 36px; height: 36px; min-height: 0; padding: 0; display: grid; place-items: center; background: none; border: 0; color: var(--soft); }
  .actions button.live { color: var(--accent); animation: breathe 1.2s ease-in-out infinite; }
  .dots { display: flex; gap: 5px; padding: 8px 0; }
  .dots i { width: 7px; height: 7px; border-radius: 50%; background: var(--soft); animation: hop 1.1s infinite; }
  .dots i:nth-child(2) { animation-delay: .15s; }
  .dots i:nth-child(3) { animation-delay: .3s; }
  .held { border-color: var(--accent); }
  .held h2 { margin: 0; }
  blockquote { margin: 0 0 10px; padding-left: 12px; border-left: 3px solid var(--accent); user-select: text; }
  .held textarea { width: 100%; font: inherit; color: var(--ink); background: var(--bg); border: 1px solid var(--line); border-radius: 12px; padding: 10px; margin-bottom: 10px; }
  .shimmer { height: 6px; border-radius: 3px; background: linear-gradient(90deg, var(--line) 25%, var(--accent) 50%, var(--line) 75%) 0 0 / 300% 100%; animation: sweep 1.8s linear infinite; }
  .dock { position: fixed; left: 0; right: 0; bottom: var(--nav); padding: 6px 12px 10px; background: linear-gradient(transparent, var(--bg) 18px); max-width: 664px; margin: 0 auto; }
  .jump { position: absolute; top: -48px; left: calc(50% - 22px); box-shadow: 0 4px 14px #0003; }
  .pill, .panel { background: var(--card); border: 1px solid var(--line); border-radius: 26px; box-shadow: 0 6px 24px #0000001f; }
  .pill { padding: 8px 8px 8px; transition: border-color .2s; }
  .pill:focus-within { border-color: var(--accent); }
  .pill textarea { display: block; width: 100%; resize: none; border: 0; outline: 0; background: none; color: var(--ink); font: inherit; padding: 6px 10px 10px; }
  .voice { display: inline-flex; align-items: center; gap: 6px; min-height: 40px; padding: 6px 13px; font-size: 14px; background: none; }
  .voice.practice { color: var(--accent); border-color: var(--accent); font-weight: 600; }
  .panel { padding: 14px 16px 16px; border-radius: 28px; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--accent); animation: breathe 1s ease-in-out infinite; }
  .dot.paused { animation: none; opacity: .4; }
  .clock { font-variant-numeric: tabular-nums; font-size: 18px; }
  .bars { height: 54px; display: flex; align-items: center; gap: 3px; margin: 10px 0; }
  .bars i { flex: 1; border-radius: 3px; background: var(--accent); transition: height .15s ease-out; }
  .transcript { min-height: 54px; max-height: 7.5em; overflow: auto; margin: 10px 0; }
  .controls { display: flex; justify-content: center; align-items: center; gap: 28px; }
  .round { width: 54px; height: 54px; padding: 0; display: grid; place-items: center; }
  .round.main { width: 70px; height: 70px; background: var(--accent); border-color: var(--accent); color: var(--on); }
  .pulse { animation: ring 1.6s ease-out infinite; }
  @keyframes breathe { 50% { transform: scale(1.08); opacity: .75; } }
  @keyframes hop { 30% { transform: translateY(-5px); } }
  @keyframes sweep { to { background-position: -300% 0; } }
  @keyframes ring { from { box-shadow: 0 0 0 0 var(--accent); } to { box-shadow: 0 0 0 16px transparent; } }
</style>
