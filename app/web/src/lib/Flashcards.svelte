<script>
  /* Think of the correction, then turn the card over. */
  import Icon from "./Icon.svelte";
  import { buzz, rise } from "./motion.js";
  import { next } from "./review.js";
  import { say } from "./speech.js";

  let { cards, onclose = null } = $props();
  let left = $state.raw(null);
  let total = $state(0);
  let turned = $state(false);
  let round = $state(0);

  function restart() {
    left = cards;
    total = cards.length;
    turned = false;
    round += 1;
  }
  restart();

  function answer(got) {
    buzz();
    left = next(left, got);
    turned = false;
    round += 1;
  }
</script>

<div class="progress"><i style:width="{total ? ((total - left.length) * 100) / total : 0}%"></i></div>

{#if left.length}
  {@const card = left[0]}
  {#key round}
    <div class="stage" in:rise={{ y: 16 }}>
      <button class="card3d" class:turned onclick={() => { buzz(); turned = !turned; }} aria-label={turned ? "Show your sentence" : "Show the correction"}>
        <span class="face front" aria-hidden={turned}>
          <span class="soft">You said</span>
          <span class="line">“{card.quote}”</span>
          <span class="soft">How would you say it better? Tap to turn.</span>
        </span>
        <span class="face back" aria-hidden={!turned}>
          <span class="tag">{card.category}</span>
          <span class="line">{card.correction}</span>
          <span class="why">{card.reason}</span>
        </span>
      </button>
    </div>
  {/key}
  <div class="row answers">
    <button onclick={() => answer(false)}>Again</button>
    <button class="icon-button" aria-label="Hear the correction" disabled={!turned} onclick={() => say(card.correction)}><Icon name="play" size={18} /></button>
    <button class="on" onclick={() => answer(true)}>Got it</button>
  </div>
  <p class="soft centre">{left.length} to go</p>
{:else}
  <div class="done" in:rise>
    <div class="trophy"><Icon name="check" size={34} /></div>
    <h2>All {total} done</h2>
    <div class="row answers">
      <button class="on" onclick={restart}>Go again</button>
      {#if onclose}<button onclick={onclose}>Back to the list</button>{/if}
    </div>
  </div>
{/if}

<style>
  .progress { height: 6px; background: var(--line); border-radius: 3px; margin-bottom: 14px; }
  .progress i { display: block; height: 100%; background: var(--accent); border-radius: 3px; transition: width .35s; }
  .stage { perspective: 900px; }
  .card3d { display: grid; width: 100%; padding: 0; border: 0; background: none; border-radius: 22px; transform-style: preserve-3d; transition: transform .45s cubic-bezier(.3, 1.2, .5, 1); }
  .card3d:active:not(:disabled) { transform: scale(.98); }
  .card3d.turned, .card3d.turned:active { transform: rotateY(180deg); }
  .face { grid-area: 1 / 1; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 14px; min-height: 230px; padding: 22px; border-radius: 22px; background: var(--card); border: 1px solid var(--line); backface-visibility: hidden; }
  .back { transform: rotateY(180deg); background: var(--accent); border-color: var(--accent); color: var(--on); }
  .line { font-size: 21px; font-weight: 600; text-align: center; overflow-wrap: anywhere; }
  .tag { font-size: 12px; border: 1px solid currentColor; border-radius: 999px; padding: 2px 10px; text-transform: capitalize; }
  .why { font-size: 14px; text-align: center; }
  .answers { justify-content: center; gap: 14px; margin-top: 16px; }
  .centre { text-align: center; }
  .done { text-align: center; padding: 24px 0; }
  .done h2 { font-size: 20px; margin-top: 14px; }
  .trophy { width: 76px; height: 76px; margin: 0 auto; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--on); animation: pop .5s cubic-bezier(.3, 1.8, .5, 1); }
  @keyframes pop { from { transform: scale(.2); } }
</style>
