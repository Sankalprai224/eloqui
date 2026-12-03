/* Made-up data for looking at the screens in a desktop browser. Not in the app. */
const query = new URLSearchParams(location.search);
for (const name of ["theme", "mode", "track"]) if (query.has(name)) localStorage.setItem(name, query.get(name));

const sessions = Array.from({ length: 14 }, (_, i) => ({
  id: `s${i}`, name: `s${i}`, created: new Date(Date.now() - [30, 27, 25, 22, 20, 18, 15, 12, 10, 8, 5, 2, 1, 0][i] * 864e5).toISOString(), duration: 60,
  words: 110 + ((i * 13) % 40), wpm: 92 + i * 2 + (i % 3) * 5, speaking_wpm: 130,
  fillers: Math.max(9 - Math.floor(i / 2) + (i % 3), 0), long_pauses: Math.max(6 - Math.floor(i / 3), 0),
  mistakes: Math.max(8 - Math.floor(i / 2) + (i % 2) * 2, 1),
}));
const weak_areas = [["tense", 31, 6.1, 2.9, 4.4], ["agreement", 22, 4.3, 2.4, 2.5], ["article", 14, 2.7, 1.9, 1.1], ["plural/countable", 4, 0.8, 0.2, 0.6]]
  .map(([category, count, per_100_words, recent, before]) => ({ category, count, per_100_words, recent, before }));
const mistakes = weak_areas.flatMap((a, g) => Array.from({ length: a.count }, (_, i) => ({
  id: g * 100 + i, category: a.category, quote: i % 4 ? `Yesterday I go to place ${i}` : "he have two brothers",
  correction: "he has two brothers", reason: "made-up example", status: i === 2 ? "dismissed" : "open",
  created: sessions[13 - (i % 14)].created,
})));

const chat = { chat: 1, messages: [
  { id: 1, role: "user", state: "done", text: "Yesterday I went to the market and talked about my family." },
  { id: 2, role: "assistant", state: "done", text: "Nice work. Your biggest weak spot is **agreement**.\n\n1. Say \"he has\", not \"he have\".\n2. Yesterday needs the past: \"I went\".\n\nTry telling the story again in three sentences." },
] };
const recording = "00000000-0000-0000-0000-000000000000";

window.shell = {
  bars() {},
  server: () => (query.has("setup") ? "" : "http://100.64.0.1:8765"),
  connect(id) { setTimeout(() => window.onApi({ id, status: 200, body: "{}" }), 50); },
  disconnect() {}, setVoice() {},
  voices: () => JSON.stringify([{ name: "a", country: "India", online: true }, { name: "b", country: "United Kingdom", online: false }]),
  voiceSettings: () => JSON.stringify({ name: "a", rate: 0.92 }),
  speech() {}, speak() {}, hush() {}, forget() {}, buzz() {}, copy() {},
  record(action) {
    const level = () => String(500 + Math.round(Math.random() * 15000));
    setTimeout(() => window.onShell({ source: "record", kind: action === "level" ? "level" : "started", text: level() }), 10);
  },
  recordings: () => JSON.stringify(query.has("empty") ? [] : [{ id: recording, track: "english" }]),
  api(id, method, path) {
    const english = path.includes("english");
    const history = { chats: [{ id: 1, title: "Yesterday I went to the market and talked about my family.", messages: 2, open: true, updated: new Date().toISOString() },
        { id: 2, title: "Quiz me on articles", messages: 8, open: false, updated: new Date(Date.now() - 2 * 864e5).toISOString() }],
      recordings: [{ id: "r1", created: new Date().toISOString(), duration: 42, words: 60, wpm: 100, fillers: 2, long_pauses: 1, transcript: "Yesterday he have two brothers and I am agree with you.",
        mistakes: [{ id: 1, status: "open", quote: "he have", correction: "he has" }, { id: 2, status: "open", quote: "I am agree", correction: "I agree" }] }] };
    const body = path === "/sync" ? { configured: false }
      : path.startsWith("/history") ? (english ? history : { chats: [], recordings: [] })
      : /^\/chats\/\d/.test(path) ? chat
      : path.startsWith("/chats") ? (query.has("empty") || !english ? { chat: null, messages: [] } : chat)
      : path.startsWith("/sessions") ? { state: "ready", transcript: "he have two brothers and one sister" }
      : path.startsWith("/dashboard")
      ? { sessions: english ? sessions : [], weak_areas: english ? weak_areas : [], words: english ? 1790 : 0, sessions_needed_for_trend: 0 }
      : { mistakes: english ? mistakes : [] };
    setTimeout(() => window.onApi({ id, status: 200, body: JSON.stringify(body) }), 50);
  },
};

if (query.has("rec")) setTimeout(() => document.querySelector(".voice.practice")?.click(), 500);
