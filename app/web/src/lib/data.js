/* Plain logic for the screens, kept apart so it can be tested. */

export const per100 = (session) =>
  session.words ? Math.round((session.mistakes * 10000) / session.words) / 100 : 0;

const key = (quote) => quote.toLowerCase().replace(/[^\w' ]/g, "").replace(/\s+/g, " ").trim();

/** Groups by category, most frequent first; "times" counts a repeated quote. */
export function group(mistakes, showDismissed = false) {
  const times = new Map();
  for (const m of mistakes) {
    if (m.status === "open") times.set(key(m.quote), (times.get(key(m.quote)) ?? 0) + 1);
  }
  const groups = new Map();
  for (const m of mistakes) {
    if (m.status !== "open" && !showDismissed) continue;
    if (!groups.has(m.category)) groups.set(m.category, { category: m.category, open: 0, items: [] });
    const g = groups.get(m.category);
    if (m.status === "open") g.open += 1;
    g.items.push({ ...m, times: times.get(key(m.quote)) ?? 0 });
  }
  return [...groups.values()].sort((a, b) => b.open - a.open || a.category.localeCompare(b.category));
}

/** A trend needs both halves; changes under 10% count as steady. */
export function trend(area) {
  if (!area || area.recent === null || area.before === null) return null;
  const change = area.recent - area.before;
  if (Math.abs(change) <= area.before * 0.1) return { mark: "→", label: "steady" };
  return change < 0 ? { mark: "↓", label: "improving" } : { mark: "↑", label: "more often" };
}

export const day = (iso) =>
  new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });

/** The next round number at or above value, for the top of a chart. */
export function ceiling(value) {
  const step = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 4, 6, 8, 10].find((n) => n * step >= value) * step;
}

const dateKey = (date) => `${date.getFullYear()}-${date.getMonth() + 1}-${date.getDate()}`;
const back = (date, days) => new Date(date.getFullYear(), date.getMonth(), date.getDate() - days);

/** Days in a row with a recording, ending today or yesterday. */
export function streak(sessions, today = new Date()) {
  const days = new Set(sessions.map((s) => dateKey(new Date(s.created))));
  let from = days.has(dateKey(today)) ? 0 : 1, length = 0;
  while (days.has(dateKey(back(today, from + length)))) length += 1;
  return length;
}

/** The last `weeks` weeks, Monday first, with minutes spoken on each day. */
export function activity(sessions, weeks = 6, today = new Date()) {
  const minutes = new Map();
  for (const s of sessions) {
    const key = dateKey(new Date(s.created));
    minutes.set(key, (minutes.get(key) ?? 0) + s.duration / 60);
  }
  const monday = back(today, (today.getDay() + 6) % 7 + 7 * (weeks - 1));
  const now = back(today, 0);
  return Array.from({ length: weeks * 7 }, (_, i) => {
    const date = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i);
    return { date, minutes: minutes.get(dateKey(date)) ?? 0, future: date > now };
  });
}

/** How the average of the latest five compares with the five before, or null. */
export function change(values) {
  if (values.length < 10) return null;
  const mean = (list) => list.reduce((a, b) => a + b, 0) / list.length;
  return Math.round((mean(values.slice(-5)) - mean(values.slice(-10, -5))) * 10) / 10;
}
