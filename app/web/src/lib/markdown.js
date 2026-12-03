/* The little formatting Claude replies use, turned into plain data. Nothing is
   ever inserted as HTML. */

export function inline(text) {
  return text
    .split(/(\*\*[^*]+\*\*|`[^`]+`)/)
    .filter(Boolean)
    .map((part) => {
      if (part.startsWith("**") && part.endsWith("**") && part.length > 4) return { kind: "bold", text: part.slice(2, -2) };
      if (part.startsWith("`") && part.endsWith("`") && part.length > 2) return { kind: "code", text: part.slice(1, -1) };
      return { kind: "text", text: part };
    });
}

export function blocks(source) {
  const out = [];
  let code = null, open = null;
  for (const line of source.split("\n")) {
    if (line.trim().startsWith("```")) {
      if (code) { out.push({ kind: "pre", text: code.join("\n") }); code = null; }
      else { code = []; open = null; }
      continue;
    }
    if (code) { code.push(line); continue; }
    const item = line.match(/^\s*(?:([-*•])|(\d+)[.)])\s+(.*)$/);
    const heading = line.match(/^#{1,4}\s+(.*)$/);
    if (item) {
      const kind = item[1] ? "ul" : "ol";
      if (open?.kind !== kind) out.push((open = { kind, start: Number(item[2] ?? 1), items: [] }));
      open.items.push(inline(item[3]));
    } else if (heading) {
      out.push({ kind: "heading", parts: inline(heading[1]) });
      open = null;
    } else if (!line.trim()) {
      open = null;
    } else if (open?.kind === "p") {
      open.parts.push(...inline(`\n${line}`));
    } else {
      out.push((open = { kind: "p", parts: inline(line) }));
    }
  }
  if (code) out.push({ kind: "pre", text: code.join("\n") });
  return out;
}
