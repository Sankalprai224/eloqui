/* Sideways swipes move between the tabs; up and down stays ordinary scrolling. */

/** "side" once the finger clearly goes sideways, "scroll" once it goes up or down. */
export function direction(dx, dy) {
  // A thumb moves in an arc, so "mostly sideways" is enough.
  if (Math.abs(dx) > 12 && Math.abs(dx) > Math.abs(dy) * 1.1) return "side";
  return Math.abs(dy) > 16 && Math.abs(dy) >= Math.abs(dx) ? "scroll" : null;
}

/** The tab to show after letting go: a long enough or quick enough swipe moves one. */
export function target(index, count, dx, milliseconds) {
  const far = Math.abs(dx) > 80 || (Math.abs(dx) > 35 && Math.abs(dx) / milliseconds > 0.45);
  const next = far ? index + (dx < 0 ? 1 : -1) : index;
  return Math.min(Math.max(next, 0), count - 1);
}

/** Places where a sideways drag means something else. */
export const KEEPS_TOUCH = "input:focus, textarea:focus, input[type=range], pre, table, [data-noswipe]";

/** On a chart, a quick swipe changes page; holding first and then dragging reads points. */
export const HOLD = 220;
