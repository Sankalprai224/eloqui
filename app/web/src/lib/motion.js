/* Short Svelte transitions, switched off when the phone asks for less motion. */
import { cubicOut } from "svelte/easing";
import { fly, slide } from "svelte/transition";

const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export const rise = (node, { delay = 0, y = 10, duration = 220 } = {}) =>
  fly(node, still() ? { duration: 0 } : { y, delay, duration, easing: cubicOut });

/** A new page comes in from the side it lives on. It moves with `left`, not
    `transform`, so the fixed message box keeps its place on the screen. */
export const page = (node, { from = 0 } = {}) => ({
  duration: still() ? 0 : 260,
  easing: cubicOut,
  css: (t, u) => `position: relative; left: ${from * u * 45}%; opacity: ${0.25 + 0.75 * t}`,
});

export const unfold = (node) => slide(node, { duration: still() ? 0 : 200, easing: cubicOut });

export const buzz = () => window.shell?.buzz?.();

/** Counts a number up to its value when it appears or changes. */
export function count(node, value) {
  let shown = 0, frame;
  const decimals = (v) => (Number.isInteger(v) ? 0 : 1);
  function run(target) {
    cancelAnimationFrame(frame);
    const from = shown, start = performance.now(), length = still() ? 0 : 600;
    const step = (now) => {
      const t = length ? Math.min((now - start) / length, 1) : 1;
      shown = from + (target - from) * (1 - (1 - t) ** 3);
      node.textContent = shown.toFixed(decimals(target));
      if (t < 1) frame = requestAnimationFrame(step);
    };
    step(start);
  }
  run(value);
  return { update: run, destroy: () => cancelAnimationFrame(frame) };
}
