// A small, safe Markdown renderer for the assistant's answers: paragraphs, bold, inline code, lists, simple tables
// and headings. Everything is escaped first; nothing the model writes becomes a tag, an attribute or a link.
import { esc } from "../../format.js";

const inline = (s) => esc(s)
  .replace(/`([^`]+)`/g, "<code>$1</code>")
  .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
  .replace(/(^|[\s(])\*([^\s*](?:[^*]*[^\s*])?)\*(?=$|[\s.,;:!?)])/g, "$1<i>$2</i>");

const cells = (line) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
const isRule = (line) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(line);
const isRow = (line) => /^\s*\|.*\|\s*$/.test(line);
const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBER = /^\s*\d+[.)]\s+(.*)$/;
const HEAD = /^\s*#{1,6}\s+(.*)$/;

/** Markdown text → HTML string (safe to assign to innerHTML). */
export function renderMarkdown(text) {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const out = [];
  let para = [];
  const flush = () => {
    if (para.length) out.push(`<p>${para.map(inline).join("<br>")}</p>`);
    para = [];
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) { flush(); continue; }
    if (isRow(line) && i + 1 < lines.length && isRule(lines[i + 1])) {
      flush();
      const right = cells(lines[i + 1]).map((c) => /-:$/.test(c));
      const cls = (k) => (right[k] ? ' class="num"' : "");
      const head = cells(line).map((c, k) => `<th${cls(k)}>${inline(c)}</th>`).join("");
      const body = [];
      for (i += 2; i < lines.length && isRow(lines[i]); i++) body.push(`<tr>${cells(lines[i]).map((c, k) => `<td${cls(k)}>${inline(c)}</td>`).join("")}</tr>`);
      i--;
      out.push(`<div class="ai-table"><table><thead><tr>${head}</tr></thead><tbody>${body.join("")}</tbody></table></div>`);
      continue;
    }
    const list = BULLET.test(line) ? [BULLET, "ul"] : NUMBER.test(line) ? [NUMBER, "ol"] : null;
    if (list) {
      flush();
      const items = [];
      for (; i < lines.length && list[0].test(lines[i]); i++) items.push(`<li>${inline(lines[i].match(list[0])[1])}</li>`);
      i--;
      out.push(`<${list[1]}>${items.join("")}</${list[1]}>`);
      continue;
    }
    const h = line.match(HEAD);
    if (h) { flush(); out.push(`<h4>${inline(h[1])}</h4>`); continue; }
    para.push(line.trim());
  }
  flush();
  return out.join("");
}
