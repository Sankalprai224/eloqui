import assert from "node:assert/strict";
import test from "node:test";
import { ceiling, group, per100, trend } from "../src/lib/data.js";

const m = (id, quote, category = "tense", status = "open") => ({ id, quote, category, status });

test("groups by open count, counts repeats, hides dismissed", () => {
  const all = [m(1, "I go"), m(2, "he have", "agreement"), m(3, "He have.", "agreement"), m(4, "a informations", "article", "dismissed")];
  const groups = group(all);
  assert.deepEqual(groups.map((g) => g.category), ["agreement", "tense"]);
  assert.equal(groups[0].items[0].times, 2);
  assert.equal(group(all, true).length, 3);
});

test("rates and trends", () => {
  assert.equal(per100({ mistakes: 3, words: 120 }), 2.5);
  assert.equal(per100({ mistakes: 0, words: 0 }), 0);
  assert.equal(trend({ recent: null, before: null }), null);
  assert.equal(trend({ recent: 1, before: 2 }).label, "improving");
  assert.equal(trend({ recent: 2.1, before: 2 }).label, "steady");
  assert.equal(trend({ recent: 1, before: 0 }).label, "more often");
});

test("chart tops are round", () => {
  assert.deepEqual([1, 8.1, 11, 123].map(ceiling), [1, 10, 20, 200]);
});

test("read-aloud requests", async () => {
  const { readRequest, speakable } = await import("../src/lib/commands.js");
  for (const text of ["read it", "Read that aloud.", "can you read it out loud please", "say it aloud"]) {
    assert.equal(readRequest(text), "replay", text);
  }
  assert.equal(readRequest("explain articles and read it aloud"), "aloud");
  assert.equal(readRequest("I read this book yesterday and liked it"), null);
  assert.equal(readRequest("how do I say hello in an interview"), null);
  assert.equal(speakable("**went**, not `go`"), "went, not go");
});

test("streak, calendar and change", async () => {
  const { activity, change, streak } = await import("../src/lib/data.js");
  const today = new Date(2026, 11, 3, 12);
  const on = (d) => ({ created: new Date(2026, 11, d, 9).toISOString(), duration: 90 });
  assert.equal(streak([on(1), on(2), on(3)], today), 3);
  assert.equal(streak([on(1), on(2)], today), 2); // today still to come
  assert.equal(streak([on(1)], today), 0);
  const days = activity([on(3), on(3)], 2, today);
  assert.equal(days.length, 14);
  assert.equal(days[0].date.getDay(), 1);
  assert.equal(days.find((d) => d.minutes).minutes, 3);
  assert.equal(days.filter((d) => d.future).length, 3); // Friday to Sunday
  assert.equal(change([1, 2, 3]), null);
  assert.equal(change([4, 4, 4, 4, 4, 2, 2, 2, 2, 2]), -2);
});

test("replies are formatted without any HTML", async () => {
  const { blocks, inline } = await import("../src/lib/markdown.js");
  assert.deepEqual(inline("say **went** not `go`").map((p) => p.kind), ["text", "bold", "text", "code"]);
  const out = blocks("Hi\n\n1. one\n2. two\n\n- a\n<img src=x>\n```\ncode\n```");
  assert.deepEqual(out.map((b) => b.kind), ["p", "ol", "ul", "p", "pre"]);
  assert.equal(out[1].items.length, 2);
  assert.equal(out[3].parts[0].text, "<img src=x>");
});

test("swipes move one tab, scrolling does not", async () => {
  const { direction, target } = await import("../src/lib/swipe.js");
  assert.equal(direction(40, 5), "side");
  assert.equal(direction(20, 30), "scroll");
  assert.equal(direction(22, 18), "side"); // a thumb's arc
  assert.equal(direction(5, 5), null);
  assert.equal(target(1, 4, -120, 400), 2);
  assert.equal(target(1, 4, 120, 400), 0);
  assert.equal(target(1, 4, -50, 60), 2); // short but quick
  assert.equal(target(1, 4, -50, 600), 1);
  assert.equal(target(0, 4, 200, 100), 0);
  assert.equal(target(3, 4, -200, 100), 3);
});

test("long colours for Android", async () => {
  globalThis.window = { matchMedia: () => ({ matches: false, addEventListener() {} }) };
  const { longHex } = await import("../src/lib/theme.js");
  assert.equal(longHex("#fff"), "#ffffff");
  assert.equal(longHex("#000"), "#000000");
  assert.equal(longHex("#1a2b3c"), "#1a2b3c");
});

test("marking quotes and revising cards", async () => {
  const { deck, highlight, next } = await import("../src/lib/review.js");
  const parts = highlight("so he have two and I go", ["I go", "he have", "have two", "absent"]);
  assert.equal(parts.map((p) => p.text).join(""), "so he have two and I go");
  assert.deepEqual(parts.filter((p) => p.hit).map((p) => p.text), ["he have", " two", "I go"]);
  const cards = deck([{ quote: "a", status: "open" }, { quote: "b", status: "open" }, { quote: "B", status: "open" }, { quote: "c", status: "dismissed" }]);
  assert.deepEqual(cards.map((c) => [c.quote, c.times]), [["b", 2], ["a", 1]]);
  assert.deepEqual(next([1, 2, 3], true), [2, 3]);
  assert.deepEqual(next([1, 2, 3], false), [2, 3, 1]);
});

test("speech is cut into sentences with breaths", async () => {
  const { pieces } = await import("../src/lib/speech.js");
  const out = pieces("**Nice** work. Ready?\n\n1. Say it again");
  assert.deepEqual(out.map((p) => p.text), ["Nice work.", "Ready?", "Say it again"]);
  assert.ok(out[1].pause > out[0].pause && out[1].pitch > 1);
});
