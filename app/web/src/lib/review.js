/* Logic for going back over what was said. */

/** The transcript cut so that each mistaken quote can be marked. */
export function highlight(text, quotes) {
  const spans = [];
  for (const quote of quotes) {
    const at = quote ? text.indexOf(quote) : -1;
    if (at >= 0) spans.push([at, at + quote.length]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  const out = [];
  let done = 0;
  for (const [from, to] of spans) {
    if (to <= done) continue;
    if (from > done) out.push({ text: text.slice(done, from), hit: false });
    out.push({ text: text.slice(Math.max(from, done), to), hit: true });
    done = to;
  }
  if (done < text.length) out.push({ text: text.slice(done), hit: false });
  return out;
}

/** Cards to revise: open mistakes, one per quote, the most repeated first. */
export function deck(mistakes, size = 10) {
  const cards = new Map();
  for (const m of mistakes) {
    if (m.status !== "open") continue;
    const key = m.quote.toLowerCase();
    cards.set(key, { ...(cards.get(key) ?? m), times: (cards.get(key)?.times ?? 0) + 1 });
  }
  return [...cards.values()].sort((a, b) => b.times - a.times).slice(0, size);
}

/** After an answer: "got" drops the front card, otherwise it goes to the back. */
export const next = (cards, got) => (got ? cards.slice(1) : [...cards.slice(1), cards[0]]);
