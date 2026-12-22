export type Block = { kind: "heading" | "text" | "quote"; text: string } | { kind: "list"; items: { mark: string; text: string }[] } | { kind: "table"; head: string[]; rows: string[][] };
const ITEM = /^\s*([-*]|\d+\.)\s+(.*)/, cells = (l: string) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
/** Splits the simple writing format used for lessons and legal documents into parts a phone screen can draw. Nothing is left out. */
export function blocks(source: string): Block[] {
  const out: Block[] = [], lines = source.replace(/\r/g, "").replace(/<!--[\s\S]*?-->/g, "").split("\n");
  let open = false; // the last block still accepts the next line
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i], last = open ? out[out.length - 1] : undefined, h = /^#{1,6}\s+(.*)/.exec(l), item = ITEM.exec(l), q = /^>\s?(.*)/.exec(l);
    if (!l.trim() || /^\s*([-*_])(\s*\1){2,}\s*$/.test(l)) open = false;
    else if (h) { out.push({ kind: "heading", text: h[1] }); open = false; }
    else if (l.trim().startsWith("|") && /^[\s|:-]+$/.test(lines[i + 1] ?? "") && lines[i + 1].includes("-")) {
      const table: Block = { kind: "table", head: cells(l), rows: [] };
      for (i += 2; lines[i]?.trim().startsWith("|"); i++) table.rows.push(cells(lines[i]));
      i--; out.push(table); open = false;
    } else if (item) {
      const next = { mark: /\d/.test(item[1]) ? item[1] : "•", text: item[2] };
      if (last?.kind === "list") last.items.push(next); else out.push({ kind: "list", items: [next] });
      open = true;
    } else if (q) { if (last?.kind === "quote") last.text += ` ${q[1]}`; else out.push({ kind: "quote", text: q[1] }); open = true; }
    else if (last?.kind === "list") last.items[last.items.length - 1].text += ` ${l.trim()}`;
    else if (last && (last.kind === "text" || last.kind === "quote")) last.text += ` ${l.trim()}`;
    else { out.push({ kind: "text", text: l.trim() }); open = true; }
  }
  return out;
}
/** Turns a browser's long description of itself into words a person knows. */
export function device(agent?: string | null) {
  if (!agent) return "Unknown device";
  const on = /iPhone|iPad/.test(agent) ? "iPhone or iPad" : /Android|okhttp/i.test(agent) ? "Android phone" : /Windows/.test(agent) ? "Windows computer" : /Mac OS|Darwin/.test(agent) ? "Mac or iPhone" : /Linux/.test(agent) ? "Linux computer" : "";
  const by = /Edg\//.test(agent) ? "Edge" : /OPR\//.test(agent) ? "Opera" : /SamsungBrowser/.test(agent) ? "Samsung browser" : /Firefox/.test(agent) ? "Firefox" : /Chrome/.test(agent) ? "Chrome" : /Safari/.test(agent) ? "Safari" : /okhttp|Expo|CFNetwork|Afrivexis/i.test(agent) ? "Afrivexis app" : "";
  return [by, on].filter(Boolean).join(" on ") || agent.slice(0, 60);
}
