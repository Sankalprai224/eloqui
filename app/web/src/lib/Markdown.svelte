<script>
  import { blocks } from "./markdown.js";
  let { source } = $props();
</script>

{#snippet spans(parts)}{#each parts as part}{#if part.kind === "bold"}<strong>{part.text}</strong>{:else if part.kind === "code"}<code>{part.text}</code>{:else}{part.text}{/if}{/each}{/snippet}

<div class="md">
  {#each blocks(source) as block}
    {#if block.kind === "p"}<p>{@render spans(block.parts)}</p>
    {:else if block.kind === "heading"}<h3>{@render spans(block.parts)}</h3>
    {:else if block.kind === "pre"}<pre>{block.text}</pre>
    {:else if block.kind === "ul"}<ul>{#each block.items as item}<li>{@render spans(item)}</li>{/each}</ul>
    {:else}<ol start={block.start}>{#each block.items as item}<li>{@render spans(item)}</li>{/each}</ol>{/if}
  {/each}
</div>

<style>
  .md { overflow-wrap: anywhere; user-select: text; }
  p, ul, ol, pre { margin: 0 0 10px; }
  .md > :last-child { margin-bottom: 0; }
  p { white-space: pre-line; }
  h3 { font-size: 16px; margin: 6px 0; }
  ul, ol { padding-left: 22px; }
  li { margin-bottom: 4px; }
  code, pre { background: var(--card); border: 1px solid var(--line); border-radius: 8px; font-size: 14px; }
  code { padding: 1px 5px; }
  pre { padding: 10px; overflow-x: auto; }
</style>
