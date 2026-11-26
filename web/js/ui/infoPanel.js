// Shared building blocks for the city and state panels (both render into #city-panel).
import { compact, lira, esc, int, money, pct, yieldValue } from "../format.js";
import { icon, glyph } from "./icon.js";
import { t } from "../i18n/tr.js";

// Industry → a "district" glyph: SVG icons i-<key> from icons.js; these emoji are only the fallback.
export const DISTRICT_ICON = {
  agriculture: "🌾", mining: "⛏️", construction: "🏗️", manufacturing: "🏭", wholesale: "📦", retail: "🛍️",
  transportation: "🚢", utilities: "⚡", information: "📡", finance: "🏦", real_estate: "🏘️", professional: "🔬",
  management: "🏢", admin: "🗂️", education: "🎓", health: "🏥", arts: "🎭", accommodation: "🍽️", other: "🔧",
  public_admin: "🏛️",
};

const panelEl = () => document.getElementById("city-panel");

// Yield tiles; `ranks` (optional) adds "#3 / 81" under each.
export function yieldGrid(nation, yields, ranks = null, rankOf = 0) {
  return nation.yields
    .map((y) => {
      const v = yields?.[y.key];
      const r = ranks?.[y.key];
      const label = y.key === "gold" ? t("panel.gdp") : y.label;
      return `<div class="yield-tile" title="${esc(y.label)}${y.key === "gold" ? ` (${esc(t("panel.gdp"))})` : ""}: ${esc(y.description || "")}">
        <div class="ico" style="color:${esc(y.color)}">${glyph(y, 20)}</div>
        <div class="val" style="color:${esc(y.color)}">${yieldValue(y, v)}</div>
        <div class="lbl">${esc(label)}</div>
        ${r ? `<div class="rank" title="${esc(t("panel.rankTip", { n: rankOf }))}">#${r} / ${rankOf}</div>` : ""}</div>`;
    })
    .join("");
}

const dec1 = (x) => x.toFixed(1).replace(".", ",");

/**
 * The province indicators shown in the panels, from fields Türkiye's data has (states.json; a city's own province
 * record). Pure: [{key, label, icon, emoji, value, national, note}] with values formatted ("–" when missing).
 * n: nation.json `nation` (Türkiye's values, for the comparison where one exists).
 */
export function indicatorRows(rec, n = {}) {
  const fmt = (v, f) => (Number.isFinite(v) ? f(v) : "–");
  // The same-year figure (GSYH ÷ that year's population), as each il's; never 2024 GSYH ÷ 2025 population.
  const nGdpPc = Number.isFinite(n.gdp_per_capita) ? n.gdp_per_capita : null;
  return [
    { key: "gdp_per_capita", label: t("panel.gdpPc"), icon: "y-gold", emoji: "💰", note: t("panel.provinceWide"),
      value: fmt(rec.gdp_per_capita, lira), raw: rec.gdp_per_capita, national: nGdpPc, fmt: lira, good: true,
      year: rec.gdp_per_capita_year },
    { key: "employed", label: t("panel.employed"), icon: "pop", emoji: "👷", note: t("panel.employedNote"),
      value: fmt(rec.employed, int), raw: null },
    { key: "median_age", label: t("panel.medianAge"), icon: "l-age", emoji: "🎂",
      value: fmt(rec.median_age, (v) => `${dec1(v)} ${t("lens.years")}`), raw: null },
    { key: "net_migration_rate", label: t("panel.migration"), icon: "l-commute", emoji: "🚚", note: t("panel.perMille"),
      value: fmt(rec.net_migration_rate, (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${dec1(Math.abs(v))} ‰`), raw: null },
    { key: "household_size", label: t("panel.household"), icon: "l-homeownership", emoji: "🏠",
      value: fmt(rec.household_size, (v) => `${dec1(v)} ${t("panel.persons")}`), raw: null },
  ];
}

// One "value ▲ Türkiye value" row. higherIsGood: true / false / null (neutral).
function statRow(r) {
  let cmp = "";
  if (r.raw != null && r.national != null && r.national !== 0) {
    const ratio = r.raw / r.national;
    const cls = Math.abs(ratio - 1) < 0.03 || r.good == null ? "" : (r.good ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    // Within 3% of Türkiye's value reads as level: no arrow, no colour (the colour uses the same band).
    const arrow = Math.abs(ratio - 1) < 0.03 ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}">${arrow} ${esc(t("panel.tr"))} ${esc(r.fmt(r.national))}</span>`;
  }
  const note = r.note ? ` <span class="muted">(${esc(r.note)}${r.year ? `, ${r.year}` : ""})</span>` : "";
  return `<div class="stat-row"><span class="sl">${icon(r.icon, r.emoji, { size: 14 })}${esc(r.label)}${note}</span><span><b>${esc(r.value)}</b>${cmp}</span></div>`;
}

export const indicators = (rec, n) => indicatorRows(rec, n).map(statRow).join("");

// Insured employees by sector with location quotients vs. Türkiye ("specialisation"). limit = max rows (0 = all).
export function industries(o, nation, limit = 0) {
  const n = nation.nation;
  const total = o.employed || 1;
  const nTotal = n.employed || 1;
  let rows = Object.entries(o.jobs || {})
    .filter(([, v]) => v > 0)
    .sort((a, b) => b[1] - a[1]);
  if (limit) rows = rows.slice(0, limit);
  if (!rows.length) return `<p class="muted">${esc(t("panel.noIndustry"))}</p>`;
  const maxShare = rows[0][1] / total;
  return rows
    .map(([k, v]) => {
      const share = v / total;
      const nShare = (n.jobs?.[k] || 0) / nTotal;
      const lq = nShare > 0 ? share / nShare : 1;
      const tip = esc(t("panel.lqTip", { x: dec1(lq) }));
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${tip}">×${dec1(lq)}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${tip}">×${dec1(lq)}</span>` : "";
      return `<div class="ind"><span aria-hidden="true">${icon(`i-${k}`, DISTRICT_ICON[k] || "•")}</span>
        <span>${esc(nation.industries?.[k] || k)}${badge}</span><span class="n">${compact(v)} · ${pct(share, share < 0.01 ? 1 : 0)}</span>
        <div class="bar"><i style="width:${(share / maxShare) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
    })
    .join("");
}

export const gdpRow = (o) =>
  o.gdp != null
    ? `<div class="stat-row"><span class="sl">${icon("y-gold", "💰", { size: 14 })}${esc(t("panel.gdp"))}${o.gdp_year ? ` (${o.gdp_year})` : ""} <span class="muted">(${esc(t("panel.provinceWide"))})</span></span><span><b>${money(o.gdp)}</b></span></div>`
    : "";

// " · ▲ %3,4, 2020 yılından beri" from growth / growth_years (cities and states), compared with Türkiye in the
// tooltip. Empty when growth is missing (null means "not measured", never zero).
export function growthSpan(o, n = null) {
  if (!Number.isFinite(o?.growth)) return "";
  const yrs = Array.isArray(o.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const p = (g) => `${g >= 0 ? "+" : "−"}%${dec1(Math.abs(g * 100))}`;
  const tr = Number.isFinite(n?.growth) ? t("panel.growthTr", { g: p(n.growth) }) : "";
  const tip = yrs ? t("panel.growthTip", { a: yrs[0], b: yrs[1], g: p(o.growth), tr }) : t("panel.growthTipNoYears", { g: p(o.growth), tr });
  const cls = o.growth >= 0 ? "good" : "bad";
  return ` · <span class="growth ${cls}" title="${esc(tip)}">${o.growth >= 0 ? "▲" : "▼"} %${dec1(Math.abs(o.growth * 100))}${
    yrs ? ` <span class="since">${esc(t("panel.since", { y: yrs[0] }))}</span>` : ""}</span>`;
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> ${esc(t("panel.people"))}${
    o.employed != null ? ` · ${int(o.employed)} ${esc(t("panel.employedShort"))}` : ""}${extra}</div>`;

/**
 * Fill and show the panel.
 * spec: {kind: "city"|"state", stripe, title, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  panel.dataset.kind = spec.kind;
  const kindLabel = t(spec.kind === "state" ? "panel.kindState" : spec.kind === "town" ? "panel.kindTown" : "panel.kindCity");
  panel.setAttribute("aria-label", `${kindLabel}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="${esc(t("panel.closeAria"))}" title="${esc(t("panel.close"))}">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${esc(kindLabel)}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>${esc(t("almanac.name"))} ›</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-sheet swipe-down to close (mobile). Installed once.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Only from the grip/head, or anywhere while the sheet is scrolled to the top.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}
