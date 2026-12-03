<script>
  /* One series over sessions. Drag across the plot to read any point. */
  import { ceiling } from "./data.js";
  import { buzz } from "./motion.js";
  import { HOLD } from "./swipe.js";

  let { points, label } = $props();
  const W = 320, H = 160, L = 30, R = 10, T = 12, B = 22;
  const id = $props.id();
  let picked = $state(null);

  const at = $derived(picked !== null && picked < points.length ? picked : points.length - 1);
  const top = $derived(ceiling(Math.max(...points.map((p) => p.value), 1)));
  const x = (i) => (points.length < 2 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (points.length - 1));
  const y = (v) => T + (1 - v / top) * (H - T - B);
  const path = $derived(points.map((p, i) => `${i ? "L" : "M"}${x(i)} ${y(p.value)}`).join(" "));
  const shown = $derived(points[at]);
  const round = (v) => Math.round(v * 10) / 10;

  let down = null;
  function press(event) {
    down = { x: event.clientX, y: event.clientY, at: performance.now() };
  }
  function drag(event) {
    if (down && performance.now() - down.at > HOLD) pick(event);
  }
  function release(event) {
    if (down && Math.hypot(event.clientX - down.x, event.clientY - down.y) < 10) pick(event);
    down = null;
  }

  function pick(event) {
    const box = event.currentTarget.getBoundingClientRect();
    const tap = ((event.clientX - box.left) / box.width) * W;
    let best = 0;
    points.forEach((_, i) => { if (Math.abs(x(i) - tap) < Math.abs(x(best) - tap)) best = i; });
    if (best !== at) buzz();
    picked = best;
  }
</script>

<div class="readout"><strong>{round(shown.value)}</strong><span class="soft">{label} · {shown.label}</span></div>
<svg viewBox="0 0 {W} {H}" role="img" aria-label="{label}, latest {round(points[points.length - 1].value)}"
  onpointerdown={press} onpointermove={drag} onpointerup={release} onpointercancel={() => (down = null)}>
  <defs>
    <linearGradient id="{id}-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" style="stop-color: var(--accent); stop-opacity: .28" />
      <stop offset="1" style="stop-color: var(--accent); stop-opacity: 0" />
    </linearGradient>
  </defs>
  {#each [0, top / 2, top] as tick}
    <line class="grid" x1={L} x2={W - R} y1={y(tick)} y2={y(tick)} />
    <text x={L - 6} y={y(tick) + 3} text-anchor="end">{round(tick)}</text>
  {/each}
  {#key path}
    {#if points.length > 1}<path class="area" d="{path} L{x(points.length - 1)} {y(0)} L{x(0)} {y(0)} Z" fill="url(#{id}-fill)" />{/if}
    <path class="series" d={path} pathLength="1" />
  {/key}
  <line class="cursor" x1={x(at)} x2={x(at)} y1={T} y2={y(0)} />
  <circle cx={x(at)} cy={y(shown.value)} r="5" />
  <text x={L} y={H - 6}>{points[0].label}</text>
  {#if points.length > 1}<text x={W - R} y={H - 6} text-anchor="end">{points[points.length - 1].label}</text>{/if}
</svg>

<style>
  .readout { display: flex; align-items: baseline; gap: 8px; margin: 8px 0 2px; }
  strong { font-size: 30px; font-variant-numeric: tabular-nums; }
  svg { width: 100%; display: block; touch-action: pan-y; }
  .grid { stroke: var(--line); stroke-width: 1; }
  .cursor { stroke: var(--soft); stroke-width: 1; stroke-dasharray: 3 3; opacity: .6; }
  text { fill: var(--soft); font-size: 10px; }
  .series { fill: none; stroke: var(--accent); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; stroke-dasharray: 1; animation: draw .7s ease-out; }
  .area { animation: appear .9s ease-out; }
  circle { fill: var(--accent); stroke: var(--card); stroke-width: 2; transition: cx .12s, cy .12s; }
  @keyframes draw { from { stroke-dashoffset: 1; } }
  @keyframes appear { from { opacity: 0; } }
</style>
