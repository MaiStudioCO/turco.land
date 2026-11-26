// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";
import { esc } from "../format.js";
import { t } from "../i18n/tr.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["help.move", [
    [[t("help.key.drag"), "←↑→↓", "WASD"], "help.pan"],
    [[t("help.key.scroll"), "+", "–"], "help.zoom"],
    [[t("help.key.doubleClick")], "help.zoomSpot"],
    [[t("help.key.twoFingers")], "help.touch"],
    [[t("help.key.minimap")], "help.minimap"],
  ]],
  ["help.explore", [
    [[t("help.key.clickCity")], "help.openCity"],
    [[t("help.key.clickLand")], "help.openProvince"],
    [["/", `${MOD} K`], "help.search"],
    [["L", "Shift L"], "help.lens"],
    [[t("help.key.legend")], "lens.scaleHint"],
    [["R"], "help.resources"],
  ]],
  ["help.panels", [
    [["?"], "help.thisHelp"],
    [["Esc"], "help.escape"],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="${esc(t("help.close"))}">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>${esc(t("help.title"))}</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${esc(t(title))}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${esc(k)}</kbd>`).join("")}</span><span>${esc(t(what))}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">${t("help.foot")}</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
