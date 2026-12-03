<script>
  import { activity, change, day, per100, streak, trend } from "../lib/data.js";
  import Icon from "../lib/Icon.svelte";
  import Line from "../lib/Line.svelte";
  import { buzz, count, rise, unfold } from "../lib/motion.js";
  import TrackToggle from "../lib/TrackToggle.svelte";
  import { useRead } from "../lib/use.svelte.js";

  // The parent recreates this page when the track changes.
  let { track, onpick } = $props();
  const board = useRead(`/dashboard?track=${track}`);
  const list = useRead(`/mistakes?track=${track}`);
  const mistakesPage = $derived(track === "interview" ? "#/interview" : "#/mistakes");
  const METRICS = [
    { key: "mistakes", tab: "Mistakes", label: "per 100 words", value: per100, lowerIsBetter: true },
    { key: "wpm", tab: "Speed", label: "words per minute", value: (s) => s.wpm },
    { key: "fillers", tab: "Fillers", label: "fillers", value: (s) => s.fillers, lowerIsBetter: true },
    { key: "pauses", tab: "Pauses", label: "long pauses", value: (s) => s.long_pauses, lowerIsBetter: true },
  ];
  const RANGES = [[7, "Last 7"], [30, "Last 30"], [Infinity, "All"]];

  let metric = $state(METRICS[0]);
  let range = $state(30);
  let table = $state(false);
  let chosen = $state(null); // weak area opened
  let picked = $state(null); // day tapped in the calendar

  const sessions = $derived(board.data?.sessions ?? []);
  const recent = $derived(sessions.slice(-range));
  const points = $derived(recent.map((s) => ({ label: day(s.created), value: metric.value(s) })));
  const latest = $derived(sessions[sessions.length - 1]);
  const difference = $derived(change(sessions.map(metric.value)));
  const days = $derived(activity(sessions));
  const run = $derived(streak(sessions));
  const minutes = $derived(sessions.reduce((sum, s) => sum + s.duration, 0) / 60);
  const areas = $derived(board.data?.weak_areas ?? []);
  const most = $derived(Math.max(...areas.map((a) => a.count), 1));
  const examples = (category) => (list.data?.mistakes ?? []).filter((m) => m.category === category && m.status === "open").slice(0, 3);
  const level = (m) => (m === 0 ? 0 : m < 1 ? 1 : m < 3 ? 2 : 3);
  const reload = () => { buzz(); board.reload(); list.reload(); };
</script>

<div class="row between">
  <h1>Progress</h1>
  <button class="icon-button" class:spin={board.note === "Loading…"} aria-label="Refresh" onclick={reload}><Icon name="refresh" size={18} /></button>
</div>
<div class="side"><TrackToggle {track} {onpick} labels={["English", "Interview"]} /></div>
{#if board.note && board.note !== "Loading…"}<p class="soft">{board.note}</p>{/if}

{#if !board.data}
  <div class="card skeleton"></div><div class="card skeleton"></div>
{:else if !sessions.length}
  <div class="card" in:rise>
    <h2>No recordings yet</h2>
    <p class="soft">Send a practice recording in Chat and your progress appears here.</p>
    <a class="go" href="#/">Start practising</a>
  </div>
{:else}
  <section class="hero" in:rise>
    <div>
      <div class="flame" class:lit={run > 0}><Icon name="flame" size={30} /></div>
    </div>
    <div class="grow">
      <div class="big"><span use:count={run}></span> day{run === 1 ? "" : "s"}</div>
      <div>{run ? "streak. Keep it going." : "Record today to start a streak."}</div>
    </div>
  </section>

  <div class="tiles">
    {#each [["Recordings", sessions.length], ["Minutes", Math.round(minutes * 10) / 10], ["Words", board.data.words]] as [name, value], i}
      <div class="card" in:rise={{ delay: 60 + i * 50 }}><strong use:count={value}></strong><span class="soft">{name}</span></div>
    {/each}
  </div>

  <section class="card" in:rise={{ delay: 180 }}>
    <div class="tabs" role="tablist">
      {#each METRICS as m}
        <button role="tab" aria-selected={metric.key === m.key} class:on={metric.key === m.key} onclick={() => { buzz(); metric = m; }}>{m.tab}</button>
      {/each}
    </div>
    <Line {points} label={metric.label} />
    <div class="row between">
      <div class="ranges">
        {#each RANGES as [size, name]}
          <button class:chosen={range === size} onclick={() => (range = size)}>{name}</button>
        {/each}
      </div>
      {#if difference !== null}
        {@const better = metric.lowerIsBetter ? difference < 0 : difference > 0}
        <span class="badge">{difference === 0 ? "→ no change" : `${difference > 0 ? "↑" : "↓"} ${Math.abs(difference)}${metric.key === "wpm" ? "" : better ? " better" : " worse"}`}</span>
      {/if}
    </div>
    <p class="soft">{difference === null ? "A comparison of your latest five with the five before appears after 10 recordings." : "Latest five recordings against the five before."}</p>
  </section>

  <section class="card" in:rise={{ delay: 240 }}>
    <h2>Weak areas</h2>
    {#each areas as area (area.category)}
      {@const t = trend(area)}
      <button class="area" aria-expanded={chosen === area.category} onclick={() => { buzz(); chosen = chosen === area.category ? null : area.category; }}>
        <span class="row between"><span class="name">{area.category}</span><span class="soft">{area.count}{t ? ` · ${t.mark} ${t.label}` : ""}</span></span>
        <span class="track"><span class="bar" style:width="{(area.count * 100) / most}%"></span></span>
      </button>
      {#if chosen === area.category}
        <div class="examples" transition:unfold>
          <p class="soft">{area.per_100_words} per 100 words</p>
          {#each examples(area.category) as m (m.id)}
            <p><span class="soft">“{m.quote}”</span><br />→ <b>{m.correction}</b></p>
          {/each}
          <a class="go" href="{mistakesPage}?open={encodeURIComponent(area.category)}">See all</a>
        </div>
      {/if}
    {:else}
      <p class="soft">No mistakes found so far.</p>
    {/each}
  </section>

  <section class="card" in:rise={{ delay: 300 }}>
    <h2>Practice days</h2>
    <div class="calendar">
      {#each ["M", "T", "W", "T", "F", "S", "S"] as d}<span class="soft">{d}</span>{/each}
      {#each days as d}
        <button class="cell level{level(d.minutes)}" class:future={d.future} class:picked={picked === d} disabled={d.future}
          aria-label="{day(d.date)}: {d.minutes.toFixed(1)} minutes" onclick={() => { buzz(); picked = d; }}></button>
      {/each}
    </div>
    <p class="soft">{picked ? `${day(picked.date)}: ${picked.minutes ? `${picked.minutes.toFixed(1)} minutes spoken` : "no practice"}` : "A stronger colour means more minutes. Tap a day."}</p>
  </section>

  <p><button onclick={() => (table = !table)}>{table ? "Hide" : "Show"} numbers as a table</button></p>
  {#if table}
    <section class="card" transition:unfold>
      <table>
        <thead><tr><th>Date</th><th>Words</th><th>Per 100</th><th>WPM</th><th>Fillers</th><th>Pauses</th></tr></thead>
        <tbody>
          {#each [...recent].reverse() as s (s.id)}
            <tr><td>{day(s.created)}</td><td>{s.words}</td><td>{per100(s)}</td><td>{Math.round(s.wpm)}</td><td>{s.fillers}</td><td>{s.long_pauses}</td></tr>
          {/each}
        </tbody>
      </table>
      <p class="soft">Latest recording: {day(latest.created)}</p>
    </section>
  {/if}

  <section class="card"><h2>Drills</h2><p class="soft">Drill results will appear here once drills are built.</p></section>
{/if}

<style>
  .side { margin-bottom: 12px; }
  .hero { display: flex; gap: 16px; align-items: center; padding: 18px; margin-bottom: 12px; border-radius: 22px; background: var(--accent); color: var(--on); }
  .grow { flex: 1; }
  .big { font-size: 30px; font-weight: 700; line-height: 1.2; }
  .flame { width: 58px; height: 58px; border-radius: 50%; display: grid; place-items: center; border: 2px solid currentColor; opacity: .6; }
  .flame.lit { opacity: 1; animation: glow 2.4s ease-in-out infinite; }
  .tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 12px; }
  .tiles .card { margin: 0; padding: 12px; display: flex; flex-direction: column; }
  .tiles strong { font-size: 24px; font-variant-numeric: tabular-nums; }
  .tabs { display: flex; background: var(--bg); border-radius: 999px; padding: 3px; }
  .tabs button { flex: 1; border: 0; background: none; padding: 6px 2px; min-height: 36px; font-size: 14px; }
  .tabs button.on { background: var(--accent); }
  .ranges { display: flex; gap: 2px; }
  .ranges button { border: 0; background: none; padding: 4px 10px; min-height: 34px; font-size: 13px; color: var(--soft); }
  .ranges button.chosen { background: var(--bg); color: var(--ink); font-weight: 600; }
  .badge { font-size: 13px; border: 1px solid var(--line); border-radius: 999px; padding: 3px 10px; }
  .area { display: block; width: 100%; text-align: left; border: 0; border-radius: 8px; background: none; padding: 6px 0; }
  .area > span { display: flex; }
  .name { text-transform: capitalize; }
  .track { height: 9px; background: var(--bg); border-radius: 5px; margin-top: 4px; }
  .bar { height: 9px; border-radius: 5px; background: var(--accent); animation: grow .7s cubic-bezier(.2, .8, .2, 1); transform-origin: left; }
  .examples { border-left: 3px solid var(--accent); padding-left: 12px; margin: 4px 0 8px; }
  .examples p { margin: 0 0 8px; }
  .go { display: inline-block; color: var(--accent); font-weight: 600; text-decoration: none; padding: 6px 0; }
  .calendar { display: grid; grid-template-columns: repeat(7, 1fr); gap: 5px; text-align: center; }
  .cell { aspect-ratio: 1.6; min-height: 0; padding: 0; border: 0; border-radius: 7px; background: var(--line); }
  .cell.level1 { background: color-mix(in srgb, var(--accent) 35%, var(--card)); }
  .cell.level2 { background: color-mix(in srgb, var(--accent) 65%, var(--card)); }
  .cell.level3 { background: var(--accent); }
  .cell.future { opacity: .25; }
  .cell.picked { outline: 2px solid var(--ink); outline-offset: 1px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: right; padding: 5px 2px; border-bottom: 1px solid var(--line); }
  th:first-child, td:first-child { text-align: left; }
  .skeleton { height: 120px; animation: fade 1.2s ease-in-out infinite alternate; }
  .spin :global(svg) { animation: turn .9s linear infinite; }
  @keyframes grow { from { transform: scaleX(0); } }
  @keyframes glow { 50% { transform: scale(1.07); } }
  @keyframes fade { to { opacity: .45; } }
  @keyframes turn { to { transform: rotate(360deg); } }
</style>
