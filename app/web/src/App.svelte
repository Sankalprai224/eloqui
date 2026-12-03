<script>
  import Icon from "./lib/Icon.svelte";
  import { buzz, page } from "./lib/motion.js";
  import { direction, HOLD, KEEPS_TOUCH, target } from "./lib/swipe.js";
  import { apply } from "./lib/theme.js";
  import { storedTrack, storeTrack } from "./lib/track.js";
  import Chat from "./pages/Chat.svelte";
  import Dashboard from "./pages/Dashboard.svelte";
  import History from "./pages/History.svelte";
  import Mistakes from "./pages/Mistakes.svelte";
  import Settings from "./pages/Settings.svelte";
  import Setup from "./pages/Setup.svelte";

  const TABS = [["", "Chat", "chat"], ["progress", "Progress", "progress"], ["mistakes", "Mistakes", "mistakes"], ["history", "History", "history"], ["settings", "Settings", "settings"]];
  function here() {
    const [name, query] = location.hash.replace(/^#\/?/, "").split("?");
    return { page: name, open: new URLSearchParams(query).get("open") };
  }
  const indexOf = (name) => Math.max(TABS.findIndex(([t]) => t === (name === "interview" ? "mistakes" : name)), 0);

  let route = $state(here());
  let track = $state(storedTrack());
  let from = $state(0); // side the new page enters from: 1 right, -1 left
  let drag = $state(0);
  let ready = $state(!!window.shell.server());
  let touch = null;
  const active = $derived(indexOf(route.page));
  const hrefs = $derived(TABS.map(([t]) => `#/${t === "mistakes" && track === "interview" ? "interview" : t}`));
  apply();

  function pick(next) {
    track = next;
    storeTrack(next);
  }

  function toggle(next) {
    buzz();
    from = next === "interview" ? 1 : -1;
    pick(next);
  }

  function moved() {
    const next = here();
    from = Math.sign(indexOf(next.page) - active);
    if (next.page === "mistakes") pick("english");
    else if (next.page === "interview") pick("interview");
    route = next;
    window.scrollTo(0, 0);
  }

  function start(event) {
    // A recording in progress is not left by a stray swipe.
    if (event.touches.length !== 1 || document.body.dataset.busy || event.target.closest(KEEPS_TOUCH)) return;
    const { clientX: x, clientY: y } = event.touches[0];
    touch = { x, y, at: performance.now(), way: null, chart: !!event.target.closest("svg[role=img]") };
  }

  function move(event) {
    if (!touch) return;
    const dx = event.touches[0].clientX - touch.x;
    if (touch.chart && !touch.way && performance.now() - touch.at > HOLD) { touch = null; return; }
    touch.way ??= direction(dx, event.touches[0].clientY - touch.y);
    if (touch.way === "scroll") { touch = null; return; }
    if (touch.way !== "side") return;
    const stuck = (active === 0 && dx > 0) || (active === TABS.length - 1 && dx < 0);
    drag = dx * (stuck ? 0.12 : 0.55);
  }

  function end(event) {
    if (touch?.way === "side") {
      const dx = event.changedTouches[0].clientX - touch.x;
      const next = target(active, TABS.length, dx, performance.now() - touch.at);
      if (next !== active) { buzz(); location.hash = hrefs[next]; }
    }
    touch = null;
    drag = 0;
  }
</script>

<svelte:window onhashchange={moved} />

{#if !ready}
  <Setup ondone={() => { location.hash = "#/"; ready = true; }} />
{:else}
<main ontouchstart={start} ontouchmove={move} ontouchend={end} ontouchcancel={() => { touch = null; drag = 0; }}>
  <div class="slide" class:released={!drag} style:left="{drag}px">
    {#key `${route.page} ${track}`}
      <div in:page={{ from }}>
        {#if route.page === "mistakes" || route.page === "interview"}
          <Mistakes {track} first={route.open} />
        {:else if route.page === "settings"}
          <Settings ondisconnect={() => (ready = false)} />
        {:else if route.page === "history"}
          <History {track} onpick={toggle} />
        {:else if route.page === "progress"}
          <Dashboard {track} onpick={toggle} />
        {:else}
          <Chat {track} onpick={toggle} />
        {/if}
      </div>
    {/key}
  </div>
</main>

<nav>
  <span class="slider" style:transform="translateX({active * 100}%)"><i></i></span>
  {#each TABS as [, label, icon], i}
    <a href={hrefs[i]} class:on={active === i} aria-current={active === i ? "page" : undefined} onclick={buzz}>
      <Icon name={icon} />
      <span>{label}</span>
    </a>
  {/each}
</nav>
{/if}

<style>
  main { min-height: 100vh; touch-action: pan-y; }
  .slide { position: relative; }
  .released { transition: left .22s ease-out; }
  nav { position: fixed; inset: auto 0 0 0; height: var(--nav); display: flex; background: var(--card); border-top: 1px solid var(--line); z-index: 3; }
  .slider { position: absolute; top: 7px; left: 0; width: 20%; display: flex; justify-content: center; transition: transform .3s cubic-bezier(.3, 1.3, .5, 1); }
  .slider i { width: 52px; height: 30px; border-radius: 15px; background: var(--accent); opacity: .16; }
  a { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; font-size: 11px; color: var(--soft); text-decoration: none; z-index: 1; transition: color .2s; }
  a.on { color: var(--accent); font-weight: 700; }
</style>
