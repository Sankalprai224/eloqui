/* Requests to read aloud are handled on the phone and cost no Claude tokens. */
const ASK = /\b(read|say|speak)\s+(it|that|this|the (reply|answer))?\s*(out\s*loud|aloud|to me)\b|\b(and|then|please) read (it|that|this)( out)?\b/i;
const ONLY = /^\s*(please\s+|can you\s+|could you\s+)?((read|say|speak)\s+(it|that|this|the (reply|answer))?(\s*(out\s*loud|aloud|out|to me))?)(\s+please)?\s*[.?!]*\s*$/i;

/** "replay": only asks to hear the last reply. "aloud": also read the next one. */
export function readRequest(text) {
  if (ONLY.test(text)) return "replay";
  return ASK.test(text) ? "aloud" : null;
}

/** Marks such as ** and ` sound bad when spoken. */
export const speakable = (text) =>
  text.replace(/```[\s\S]*?```/g, " (code left out) ").replace(/[*_`#|>]/g, "").trim();
