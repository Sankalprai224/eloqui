<script>
  let { track, labels, onpick, disabled = false } = $props();
  const NAMES = ["english", "interview"];
</script>

<div class="toggle" role="radiogroup">
  <span class="thumb" class:right={track === "interview"}></span>
  {#each NAMES as name, i}
    <button role="radio" aria-checked={track === name} class:on={track === name} {disabled} onclick={() => track !== name && onpick(name)}>{labels[i]}</button>
  {/each}
</div>

<style>
  .toggle { position: relative; display: flex; background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 3px; }
  .thumb { position: absolute; top: 3px; bottom: 3px; left: 3px; width: calc(50% - 3px); border-radius: 999px; background: var(--accent); transition: transform .28s cubic-bezier(.3, 1.2, .5, 1); }
  .thumb.right { transform: translateX(100%); }
  button { position: relative; flex: 1 1 0; border: 0; background: none; min-height: 36px; padding: 5px 14px; font-size: 14px; white-space: nowrap; color: var(--soft); }
  button.on { color: var(--on); font-weight: 600; }
  button:disabled { opacity: .6; }
</style>
