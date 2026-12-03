/* Reading aloud: the text is cut into sentences with a breath after each, a longer
   one between paragraphs, and a slight lift on questions, so it sounds less flat. */
import { speakable } from "./commands.js";

export function pieces(text) {
  const out = [];
  for (const paragraph of speakable(text).split(/\n+/)) {
    const line = paragraph.replace(/^\s*(\d+[.)]|[-•])\s+/, "").trim();
    if (!line) continue;
    for (const sentence of line.match(/[^.!?]+(?:[.!?]+["”')]*(?=\s|$)|$)|[^.!?]*[.!?]+/g) ?? [line]) {
      if (sentence.trim()) out.push({ text: sentence.trim(), pause: 280, pitch: /\?["”')]*$/.test(sentence.trim()) ? 1.05 : 1 });
    }
    if (out.length) out[out.length - 1].pause = 600;
  }
  return out;
}

export function say(text) {
  const list = pieces(text);
  if (list.length) window.shell.speak(JSON.stringify(list));
}
