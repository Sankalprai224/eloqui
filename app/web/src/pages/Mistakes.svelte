<script>
  import { mark } from "../lib/api.js";
  import { day, group, trend } from "../lib/data.js";
  import Icon from "../lib/Icon.svelte";
  import Flashcards from "../lib/Flashcards.svelte";
  import { buzz, count, rise, unfold } from "../lib/motion.js";
  import { deck } from "../lib/review.js";
  import { say } from "../lib/speech.js";
  import { useRead } from "../lib/use.svelte.js";

  let { track, first = null } = $props();
  const PAGE = 20;
  // The parent recreates this page when the track changes.
  const list = useRead(`/mistakes?track=${track}`);
  const board = useRead(`/dashboard?track=${track}`);
  let dismissed = $state(false);
  let search = $state("");
  let limits = $state({});
  let open = $state(first ? { [first]: true } : {});
  let failure = $state("");
  let only = $state(null); // category filter
  let revising = $state(null); // the cards being gone through

  const everything = $derived(list.data?.mistakes ?? []);
  const live = $derived(everything.filter((m) => m.status === "open"));
  const cards = $derived(deck(everything));
  const kinds = $derived(group(everything));
  const newest = $derived(live.filter((m) => Date.now() - new Date(m.created) < 7 * 864e5).length);
  const EXAMPLE = [{ id: 0, quote: "I am agree with you", correction: "I agree with you", category: "verb pattern", reason: "“agree” is already a verb" }];

  function practise(m) {
    sessionStorage.setItem("draft", `Help me practise this. I said "${m.quote}", better: "${m.correction}". Give me three new sentences to try.`);
    location.hash = "#/";
  }

  const matching = $derived((list.data?.mistakes ?? []).filter((m) =>
    `${m.quote} ${m.correction} ${m.reason}`.toLowerCase().includes(search.trim().toLowerCase())));
  const groups = $derived(group(only ? matching.filter((m) => m.category === only) : matching, dismissed));
  const total = $derived(groups.reduce((sum, g) => sum + g.open, 0));
  const area = (category) => board.data?.weak_areas.find((a) => a.category === category);

  async function change(m) {
    buzz();
    failure = "";
    try {
      await mark(m.id, m.status === "open" ? "dismissed" : "open");
      await Promise.all([list.reload(), board.reload()]);
    } catch (error) {
      failure = `Not saved: ${error.message}.`;
    }
  }
</script>

<div class="row between">
  <h1>Mistakes</h1>
  <button class="icon-button" aria-label="Refresh" onclick={() => { buzz(); list.reload(); board.reload(); }}><Icon name="refresh" size={18} /></button>
</div>
<div class="switch">
  <a href="#/mistakes" class:on={track === "english"}>English</a>
  <a href="#/interview" class:on={track === "interview"}>Interview</a>
</div>
{#if list.note && list.note !== "Loading…"}<p class="soft">{list.note}</p>{/if}
{#if failure}<p class="soft">{failure}</p>{/if}

{#if revising}
  <div in:rise>
    <p><button onclick={() => (revising = null)}>← Back to the list</button></p>
    <Flashcards cards={revising} onclose={() => (revising = null)} />
  </div>
{:else}
{#if everything.length}
  <section class="hero" in:rise>
    <div><strong use:count={live.length}></strong><span>open mistakes</span></div>
    <div><strong use:count={newest}></strong><span>this week</span></div>
    <div><strong use:count={everything.length - live.length}></strong><span>dismissed</span></div>
    {#if cards.length}<button class="revise" onclick={() => { buzz(); revising = cards; }}><Icon name="flame" size={18} />Revise {cards.length} card{cards.length === 1 ? "" : "s"}</button>{/if}
  </section>
  <div class="chips" data-noswipe>
    <button class:on={!only} onclick={() => { buzz(); only = null; }}>All</button>
    {#each kinds as k (k.category)}
      <button class:on={only === k.category} onclick={() => { buzz(); only = only === k.category ? null : k.category; open[k.category] = true; }}>{k.category} <b>{k.open}</b></button>
    {/each}
  </div>
  <input type="search" placeholder="Search your mistakes" bind:value={search} />
  <div class="row between tools">
    <span class="soft">{total} open</span>
    <button class:on={dismissed} onclick={() => (dismissed = !dismissed)}>Show dismissed</button>
  </div>
{/if}

{#if list.data}
  {#each groups as g, i (g.category)}
    {@const t = trend(area(g.category))}
    <section class="card" in:rise={{ delay: i * 40 }}>
      <button class="head" aria-expanded={!!open[g.category]} onclick={() => { buzz(); open[g.category] = !open[g.category]; }}>
        <span class="badge">{g.open}</span>
        <b>{g.category}</b>
        <span class="soft">{t ? `${t.mark} ${t.label}` : ""}</span>
        <span class="turn" class:up={open[g.category]}><Icon name="chevron" size={18} /></span>
      </button>
      {#if open[g.category]}
        <div transition:unfold>
          {#each g.items.slice(0, limits[g.category] ?? PAGE) as m (m.id)}
            <article class:gone={m.status !== "open"} transition:unfold>
              <div class="said">{m.quote}</div>
              <div class="better">{m.correction}</div>
              <div class="soft">{m.reason} · {day(m.created)}{m.times > 1 ? ` · said ${m.times} times` : ""}</div>
              <div class="row">
                <button onclick={() => say(m.correction)}><Icon name="play" size={14} /> Hear it</button>
                <button onclick={() => practise(m)}><Icon name="chat" size={14} /> Practise</button>
                <button onclick={() => change(m)}>{m.status === "open" ? "Not a mistake" : "Restore"}</button>
              </div>
            </article>
          {/each}
          {#if g.items.length > (limits[g.category] ?? PAGE)}
            <button onclick={() => (limits[g.category] = (limits[g.category] ?? PAGE) + PAGE)}>Show more</button>
          {/if}
        </div>
      {/if}
    </section>
  {:else}
    {#if everything.length}
      <div class="card" in:rise>{search ? `Nothing matches “${search}”.` : "Nothing open here."}</div>
    {:else}
      <div class="empty" in:rise>
        <h2>{track === "english" ? "A clean sheet" : "No interview mistakes yet"}</h2>
        <p class="soft">After your next checked recording, your mistakes land here as cards you can revise. Try this example:</p>
        <Flashcards cards={EXAMPLE} />
        <p><a class="go" href="#/"><Icon name="mic" size={18} />Record a practice</a></p>
      </div>
    {/if}
  {/each}
{:else}
  <div class="card soft">Loading…</div>
{/if}
{/if}

<style>
  .hero { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; text-align: center; background: var(--card); border: 1px solid var(--line); border-radius: 22px; padding: 16px; margin-bottom: 12px; }
  .hero div { display: flex; flex-direction: column; font-size: 12px; color: var(--soft); }
  .hero strong { font-size: 30px; color: var(--ink); }
  .revise { grid-column: 1 / -1; display: flex; justify-content: center; align-items: center; gap: 8px; margin-top: 12px; background: var(--accent); border-color: var(--accent); color: var(--on); font-weight: 600; }
  .chips { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 10px; scrollbar-width: none; }
  .chips button { flex: none; font-size: 13px; min-height: 36px; padding: 5px 13px; text-transform: capitalize; }
  .empty { text-align: center; }
  .empty h2 { font-size: 21px; margin: 8px 0; }
  .go { display: inline-flex; align-items: center; gap: 8px; margin-top: 8px; padding: 12px 20px; border-radius: 999px; background: var(--accent); color: var(--on); text-decoration: none; font-weight: 600; }
  .switch { display: flex; background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 3px; margin-bottom: 12px; }
  .switch a { flex: 1; text-align: center; padding: 9px; border-radius: 999px; color: var(--soft); text-decoration: none; transition: background-color .2s, color .2s; }
  .switch a.on { background: var(--accent); color: var(--on); font-weight: 600; }
  input { width: 100%; font: inherit; color: var(--ink); background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 11px 16px; outline-color: var(--accent); }
  .tools { margin: 8px 2px 12px; }
  .tools button { font-size: 13px; min-height: 36px; padding: 5px 12px; }
  .head { display: flex; align-items: center; gap: 10px; width: 100%; border: 0; border-radius: 10px; padding: 0; background: none; text-align: left; }
  .head b { flex: 1; text-transform: capitalize; }
  .badge { min-width: 34px; height: 34px; padding: 0 6px; border-radius: 12px; display: grid; place-items: center; background: var(--accent); color: var(--on); font-weight: 700; }
  .turn { display: grid; transition: transform .25s; }
  .turn.up { transform: rotate(180deg); }
  article { border-top: 1px solid var(--line); padding: 12px 0 6px; margin-top: 10px; }
  article button { display: inline-flex; align-items: center; gap: 5px; margin-top: 8px; font-size: 13px; min-height: 36px; padding: 5px 12px; }
  .said { color: var(--soft); text-decoration: line-through; text-decoration-thickness: 1px; }
  .better { font-weight: 600; margin: 2px 0; }
  .gone { opacity: .5; }
</style>
