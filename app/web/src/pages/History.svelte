<script>
  import { get, post } from "../lib/api.js";
  import { day } from "../lib/data.js";
  import { highlight } from "../lib/review.js";
  import Icon from "../lib/Icon.svelte";
  import Markdown from "../lib/Markdown.svelte";
  import { buzz, rise, unfold } from "../lib/motion.js";
  import { say } from "../lib/speech.js";
  import TrackToggle from "../lib/TrackToggle.svelte";
  import { useRead } from "../lib/use.svelte.js";

  // The parent recreates this page when the track changes.
  let { track, onpick } = $props();
  const history = useRead(`/history?track=${track}`);
  let kind = $state("chats");
  let search = $state("");
  let open = $state(null);
  let shown = $state.raw({});
  let failure = $state("");
  let limit = $state(20);

  const matches = (text) => text.toLowerCase().includes(search.trim().toLowerCase());
  const chats = $derived((history.data?.chats ?? []).filter((c) => matches(c.title)));
  const recordings = $derived((history.data?.recordings ?? []).filter((r) => matches(r.transcript)));
  const when = (iso) => `${day(iso)}, ${new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}`;

  async function expand(key, chat) {
    buzz();
    open = open === key ? null : key;
    if (open && chat && !shown[chat]) {
      try {
        shown = { ...shown, [chat]: (await get(`/chats/${chat}`)).messages };
      } catch (error) {
        failure = `Could not open it: ${error.message}.`;
      }
    }
  }

  async function resume(chat) {
    buzz();
    failure = "";
    try {
      await post("/chats/open", { track, chat });
      location.hash = "#/";
    } catch (error) {
      failure = error.status === 409 ? "Wait for the current reply to finish first." : `Could not load it: ${error.message}.`;
    }
  }

  function discuss(recording) {
    sessionStorage.setItem("draft", `Let's go over what I said on ${day(recording.created)}: "${recording.transcript.slice(0, 600)}"`);
    location.hash = "#/";
  }
</script>

<div class="row between">
  <h1>History</h1>
  <button class="icon-button" aria-label="Refresh" onclick={() => { buzz(); history.reload(); }}><Icon name="refresh" size={18} /></button>
</div>
<div class="gap"><TrackToggle {track} {onpick} labels={["English", "Interview"]} /></div>
<div class="gap"><TrackToggle track={kind === "chats" ? "english" : "interview"} labels={["Chats", "Recordings"]} onpick={(k) => { buzz(); kind = k === "english" ? "chats" : "recordings"; open = null; limit = 20; }} /></div>
<input type="search" placeholder="Search {kind}" bind:value={search} />
{#if history.note && history.note !== "Loading…"}<p class="soft">{history.note}</p>{/if}
{#if failure}<p class="soft">{failure}</p>{/if}

{#if !history.data}
  <div class="card soft">Loading…</div>
{:else if kind === "chats"}
  {#each chats.slice(0, limit) as c, i (c.id)}
    <section class="card" in:rise={{ delay: Math.min(i, 8) * 35 }}>
      <button class="head" aria-expanded={open === `c${c.id}`} onclick={() => expand(`c${c.id}`, c.id)}>
        <span class="mark"><Icon name="chat" size={18} /></span>
        <span class="text"><b>{c.title || "Chat"}</b><span class="soft">{when(c.updated)} · {c.messages} messages{c.open ? " · current" : ""}</span></span>
        <span class="turn" class:up={open === `c${c.id}`}><Icon name="chevron" size={18} /></span>
      </button>
      {#if open === `c${c.id}`}
        <div transition:unfold>
          <div class="preview">
            {#each shown[c.id] ?? [] as m (m.id)}
              <div class={m.role}>{#if m.role === "user"}{m.text}{:else}<Markdown source={m.text || "(no reply)"} />{/if}</div>
            {:else}<p class="soft">Loading…</p>{/each}
          </div>
          <button class="on" onclick={() => (c.open ? (location.hash = "#/") : resume(c.id))}>{c.open ? "Go to chat" : "Continue this chat"}</button>
        </div>
      {/if}
    </section>
  {:else}
    <div class="card" in:rise>{search ? "Nothing matches." : "No chats yet. They appear here once you start one."}</div>
  {/each}
  {#if chats.length > limit}<button onclick={() => (limit += 20)}>Show more</button>{/if}
{:else}
  {#each recordings.slice(0, limit) as r, i (r.id)}
    {@const wrong = r.mistakes.filter((m) => m.status === "open")}
    <section class="card" in:rise={{ delay: Math.min(i, 8) * 35 }}>
      <button class="head" aria-expanded={open === r.id} onclick={() => expand(r.id)}>
        <span class="mark"><Icon name="mic" size={18} /></span>
        <span class="text"><b>{r.transcript}</b><span class="soft">{when(r.created)} · {Math.round(r.duration)} s · {wrong.length} mistake{wrong.length === 1 ? "" : "s"}</span></span>
        <span class="turn" class:up={open === r.id}><Icon name="chevron" size={18} /></span>
      </button>
      {#if open === r.id}
        <div transition:unfold>
          <p class="said">{#each highlight(r.transcript, wrong.map((m) => m.quote)) as part}{#if part.hit}<mark>{part.text}</mark>{:else}{part.text}{/if}{/each}</p>
          {#each wrong as m (m.id)}<p><span class="soft">“{m.quote}”</span><br />→ <b>{m.correction}</b></p>{/each}
          <p class="soft">{r.words} words · {Math.round(r.wpm)} wpm · {r.fillers} fillers · {r.long_pauses} long pauses</p>
          <div class="row">
            <button class="on" onclick={() => discuss(r)}>Discuss in chat</button>
            <button onclick={() => say(r.transcript)}>Read it</button>
          </div>
        </div>
      {/if}
    </section>
  {:else}
    <div class="card" in:rise>{search ? "Nothing matches." : "No checked recordings yet."}</div>
  {/each}
  {#if recordings.length > limit}<button onclick={() => (limit += 20)}>Show more</button>{/if}
{/if}

<style>
  .gap { margin-bottom: 10px; }
  input { width: 100%; font: inherit; color: var(--ink); background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 11px 16px; margin-bottom: 12px; outline-color: var(--accent); }
  .head { display: flex; align-items: center; gap: 12px; width: 100%; border: 0; border-radius: 10px; padding: 0; background: none; text-align: left; }
  .mark { flex: none; width: 36px; height: 36px; border-radius: 12px; display: grid; place-items: center; background: var(--accent); color: var(--on); }
  .text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .text b { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-weight: 600; }
  .turn { display: grid; transition: transform .25s; }
  .turn.up { transform: rotate(180deg); }
  .preview { max-height: 46vh; overflow: auto; margin: 12px 0; border-top: 1px solid var(--line); padding-top: 10px; }
  .preview > div { margin-bottom: 10px; }
  .preview .user { margin-left: 32px; background: var(--bg); border-radius: 16px; padding: 8px 12px; white-space: pre-wrap; }
  .said { border-top: 1px solid var(--line); margin-top: 12px; padding-top: 12px; user-select: text; }
  mark { background: color-mix(in srgb, var(--accent) 28%, transparent); color: inherit; border-radius: 4px; padding: 0 2px; }
</style>
