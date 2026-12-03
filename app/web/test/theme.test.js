import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const css = readFileSync(new URL("../src/lib/theme.css", import.meta.url), "utf8");
const names = readFileSync(new URL("../src/lib/theme.js", import.meta.url), "utf8")
  .match(/THEMES = (\[[^\]]+\])/)[1];

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contrast = (a, b) => {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
};

test("every theme is readable in light and dark", () => {
  const weak = [];
  for (const theme of JSON.parse(names)) {
    for (const mode of ["light", "dark"]) {
      const block = css.match(new RegExp(`\\[data-theme="${theme}"\\]\\[data-mode="${mode}"\\] \\{([^}]+)\\}`));
      assert.ok(block, `${theme} ${mode} is missing`);
      const v = Object.fromEntries([...block[1].matchAll(/--(\w+):(#[0-9a-f]{6})/g)].map((m) => [m[1], m[2]]));
      for (const [front, back, least] of [["ink", "bg", 7], ["ink", "card", 7], ["soft", "bg", 4.5], ["soft", "card", 4.5], ["accent", "card", 4], ["accent", "bg", 3.8], ["on", "accent", 4.5]]) {
        const got = contrast(v[front], v[back]);
        if (got < least) weak.push(`${theme} ${mode}: ${front} on ${back} ${got.toFixed(2)} < ${least}`);
      }
    }
  }
  assert.deepEqual(weak, []);
});
