// The City View (Şehir görünümü): a docked dashboard (a bottom sheet on phones) with the header (and its city
// badge), Şehir halkı (figure rows from citizens.json), Semtler (districts.json), Ekonomi, Çalışanlar, Kaynaklar and
// Karşılaştır. A city's figures are its province's (il geneli); a town (ilçe merkezi) has population only. Plain HTML strings + inline SVG charts; render(el, model, handlers) fills `el`. The
// citizens and districts files load on demand (h.loadData) and fill their sections when they arrive.
import { lira, esc, int, pct } from "../../format.js";
import { compact, money, popShort, yieldValue } from "./fmt.js";
import { icon, glyph } from "../../ui/icon.js";
import { css } from "../../color.js";
import { isCapital } from "../../world.js";
import { sparkline, meter, bar } from "./charts.js";
import { popSeries, rankCount, resourceValue, LAND } from "./model.js";
import { citizensHtml, mountCitizens } from "./citizens.js";
import { badgeHtml, cityDistricts, districtsHtml } from "./districts.js";
import { indicatorRows } from "../../ui/infoPanel.js";
import { t } from "../../i18n/tr.js";

const TABS = [
  ["citizens", "cv.tabCitizens", "pop"],
  ["districts", "cv.tabSemts", "l-developed"],
  ["economy", "cv.tabEconomy", "y-gold"],
  ["workforce", "cv.tabWorkforce", "y-production"],
  ["resources", "cv.tabResources", "resources"],
  ["compare", "cv.tabCompare", "layers"],
];

const dec = (x, d = 1) => x.toFixed(d).replace(".", ",");
const signed = (g, d = 1) => (g == null ? "–" : `${g >= 0 ? "+" : "−"}%${dec(Math.abs(g * 100), d)}`);
const perCapOf = (m, c) => m.stateByPlate?.get((c.states || [])[0])?.gdp_per_capita ?? null;
const rankCache = new WeakMap();
function countOf(cities, key) {
  let m = rankCache.get(cities);
  if (!m) rankCache.set(cities, (m = new Map()));
  if (!m.has(key)) m.set(key, rankCount(cities, key));
  return m.get(key);
}

function rankBadge(rank, of, label, tip) {
  if (rank == null) return "";
  const tier = rank <= 10 ? "gold" : rank <= 50 ? "silver" : "bronze";
  return `<div class="cv-rank ${tier}" title="${esc(tip || t("cv.rankTip", { label, rank, of }))}">
    <span class="cv-medal">#${rank}</span><span class="cv-rank-l">${esc(label)}</span></div>`;
}

function lqBadge(lq) {
  if (lq == null) return "";
  const cls = lq >= 1.25 ? "hi" : lq <= 0.75 ? "lo" : "mid";
  return `<span class="cv-lq ${cls}" title="${esc(t("cv.lqTip", { x: dec(lq, 2) }))}">×${dec(lq)}</span>`;
}

function medallion(id, fallback, bg, size = 18) {
  return `<span class="cv-med" style="--bg:${esc(bg)}">${icon(id, fallback, { size })}</span>`;
}

// --- header --------------------------------------------------------------------------------------------------------
function header(m) {
  const c = m.city, n = m.nation.nation;
  const town = c.kind === "town";
  const cities = m.cityList;
  const col = css(m.stateRGB);
  const chips = m.states.map((s) => (s.index >= 0
    ? `<button class="chip" data-state="${s.index}" title="${esc(t("panel.openProvince", { name: s.name }))}">${esc(s.name)}</button>`
    : `<span class="chip">${esc(s.abbr)}</span>`)).join("");
  const g = Number.isFinite(c.growth) ? c.growth : null;
  const yrs = Array.isArray(c.growth_years) ? c.growth_years : null;
  const growth = g == null ? "" : `<span class="cv-growth ${g >= 0 ? "good" : "bad"}" title="${esc(t("cv.growthTip", { a: yrs?.[0] ?? "", b: yrs?.[1] ?? "", tr: signed(n.growth) }))}">${g >= 0 ? "▲" : "▼"} %${dec(Math.abs(g * 100))}${yrs ? ` <small>${esc(t("panel.since", { y: yrs[0] }))}</small>` : ""}</span>`;
  const perCap = perCapOf(m, c);
  const r = c.ranks || {};
  const N = (k) => countOf(cities, k);
  return `
  <div class="sheet-grip cv-grip" aria-hidden="true"></div>
  <header class="cv-head" style="--sc:${col}">
    <div class="cv-ribbon" aria-hidden="true"></div>
    <button class="icon-btn cv-close" data-close aria-label="${esc(t("cv.closeAria"))}" title="${esc(t("cv.close"))}">${icon("close", "✕", { size: 13 })}</button>
    <div class="cv-kind">${esc(t(town ? "cv.kindTown" : "cv.kindCity"))}</div>
    <div class="cv-title">
      <div class="cv-crest" aria-hidden="true"><span>${esc(popShort(c.population))}</span></div>
      <div class="cv-tt">
        <h2 class="cv-name" tabindex="-1">${isCapital(c) ? `<span class="cv-cap" title="${esc(t("panel.capital"))}">★</span> ` : ""}${esc(c.name)}</h2>
        <div class="cv-full">${esc(c.full || "")}</div>
        <div class="cv-typeslot" data-ctype></div>
        ${chips ? `<div class="chips">${chips}</div>` : ""}
      </div>
    </div>
    <div class="cv-headline">
      <div class="cv-big"><span class="lbl">${icon("pop", "👥", { size: 13 })} ${esc(t("report.population"))}</span><b>${int(c.population)}</b>${growth}</div>
      ${town ? "" : `<div class="cv-big"><span class="lbl">${icon("y-gold", "💰", { size: 13 })} ${esc(t("panel.gdp"))}${c.gdp_year ? ` ${c.gdp_year}` : ""}</span><b>${money(c.gdp)}</b>${
        perCap != null ? `<span class="cv-sub">${esc(t("cv.perPerson", { v: money(perCap) }))}</span>` : ""}</div>`}
    </div>
    <div class="cv-ranks" aria-label="${esc(t("cv.ranksAria", { n: cities.length }))}">
      ${rankBadge(r.population, N("population"), t("report.population"))}
      ${rankBadge(r.gdp, N("gdp"), t("panel.gdp"))}
      ${rankBadge(r.gdp_per_capita, N("gdp_per_capita"), t("cv.gdpPerPerson"))}
      ${rankBadge(r.growth, N("growth"), t("cv.growth"), r.growth != null ? t("cv.growthRankTip", { rank: r.growth, of: N("growth") }) : "")}
    </div>
  </header>
  <nav class="cv-tabs" aria-label="${esc(t("cv.tabsAria"))}">
    ${TABS.map(([id, label, ic]) => `<button type="button" data-tab="${id}">${icon(ic, "•", { size: 14 })}<span>${esc(t(label))}</span></button>`).join("")}
  </nav>`;
}

// --- citizens ------------------------------------------------------------------------------------------------------
function citizens(m) {
  const c = m.city, n = m.nation.nation;
  const town = c.kind === "town";
  const series = popSeries(c);
  const ch = series.length >= 2 ? series.at(-1).value / series[0].value - 1 : null;
  // The province indicators (il geneli; towns have none): value, a Türkiye comparison where one exists.
  const rec = { ...(m.province || {}), employed: c.employed };
  const empShare = c.employed != null && c.population > 0 ? c.employed / c.population : null;
  const trEmpShare = n.employed != null && n.population > 0 ? n.employed / n.population : null;
  const stats = indicatorRows(rec, n).map((r) => {
    const sub = r.key === "employed" && empShare != null
      ? t("cv.empShare", { p: pct(empShare), tr: trEmpShare != null ? pct(trEmpShare) : "–" })
      : r.national != null && r.fmt ? `${t("panel.tr")} ${r.fmt(r.national)}` : r.note || "";
    const tick = r.key === "employed" ? (trEmpShare != null ? trEmpShare * c.population : null) : r.national;
    const v = r.key === "employed" ? c.employed : r.raw;
    const max = r.key === "employed" ? c.population : Math.max(v || 0, tick || 0) * 1.35;
    return `
    <div class="cv-stat">
      <div class="cv-stat-top"><span class="sl">${icon(r.icon, r.emoji, { size: 14 })}${esc(r.label)}</span>
        <span class="sv"><b>${esc(r.value)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</span></div>
      ${v != null && Number.isFinite(max) && max > 0 ? meter(v, tick, max, r.good ? "high" : null) : ""}
    </div>`;
  }).join("");
  const multi = m.tiles.length > 1;
  const tilesNote = multi
    ? t("cv.tilesNote", { n: m.tiles.length, people: m.residentsSum > 0 ? compact(m.residentsSum) : "–" })
    : t("cv.oneHex", { km: compact(m.hexArea) });
  return `
  <section class="cv-sec" id="cv-citizens" data-sec="citizens" aria-labelledby="cv-h-citizens">
    <h3 id="cv-h-citizens">${icon("pop", "👥", { size: 15 })}${esc(t("cv.tabCitizens"))}</h3>
    <div class="cv-citizens" data-citizens>${citizensHtml(m, undefined)}</div>
    <h4 class="cv-h4">${esc(t("report.population"))}</h4>
    <div class="cv-card">
      <div class="cv-card-h"><span>${esc(t("report.population"))} ${series.length ? `${series[0].year}–${series.at(-1).year}` : ""}</span>${
        ch != null ? `<span class="${ch >= 0 ? "good" : "bad"}">${signed(ch)}</span>` : ""}</div>
      ${sparkline(series, { fmt: (v) => popShort(v), title: t("cv.popByYear", { name: c.name }) })}
      <p class="cv-note">${esc(t(town ? "cv.popNoteTown" : "cv.popNote"))}</p>
    </div>
    ${town ? "" : `<h4 class="cv-h4">${esc(t("panel.indicators"))} <span class="muted">${esc(t("panel.provinceWide"))}</span></h4><div class="cv-stats">${stats}</div>`}
    <div class="cv-legend-tiles">${tileLegend(m)}<p>${tilesNote}</p></div>
    <h4 class="cv-h4">${esc(t("cv.memberDistricts"))} <span class="muted">(${(c.counties || []).length})</span></h4>
    <div class="cv-counties" data-counties><p class="muted cv-note">${esc(t("cv.loadingDistricts"))}</p></div>
  </section>`;
}

function tileLegend(m) {
  const counts = new Map();
  for (const tl of m.tiles) if (tl.land) counts.set(tl.land.key, (counts.get(tl.land.key) || 0) + 1);
  return `<div class="cv-tl">${LAND.filter((g) => counts.has(g.key)).map((g) =>
    `<span class="cv-tl-i"><i style="background:${esc(m.landColor(g.key))}"></i>${esc(g.label)} <small>${counts.get(g.key)}</small></span>`).join("")}</div>`;
}

export function countiesTable(m, data) {
  const c = m.city;
  if (!data || !Array.isArray(data.rows)) return `<p class="muted cv-note">${esc(t("cv.noDistrictTable"))}</p>`;
  const col = Object.fromEntries(data.columns.map((k, j) => [k, j]));
  const want = new Set(c.counties || []);
  const rows = data.rows.filter((r) => want.has(r[col.geoid])).sort((a, b) => (b[col.population] || 0) - (a[col.population] || 0));
  if (!rows.length) return `<p class="muted cv-note">${esc(t("cv.noDistrictRows"))}</p>`;
  const maxPop = rows[0][col.population] || 1;
  const show = rows.slice(0, 8);
  return `<div class="cv-ctable" role="table" aria-label="${esc(t("cv.memberDistricts"))}">
    <div class="cv-cr cv-cr-h" role="row"><span role="columnheader">${esc(t("cv.colDistrict"))}</span><span role="columnheader">${esc(t("report.population"))}</span><span role="columnheader">${esc(t("cv.colDensity"))}</span></div>
    ${show.map((r) => `<div class="cv-cr" role="row">
      <span role="cell" class="cv-cn">${esc(r[col.name])}${bar(r[col.population] / maxPop, "var(--sc, #c9a45c)")}</span>
      <span role="cell">${compact(r[col.population])}</span><span role="cell">${r[col.density] != null ? `${int(r[col.density])} /km²` : "–"}</span></div>`).join("")}
    ${rows.length > show.length ? `<p class="muted cv-note">${esc(t("cv.andMore", { n: rows.length - show.length }))}</p>` : ""}
    <p class="cv-note">${esc(data.vintage || "TÜİK ADNKS")}</p>
  </div>`;
}

// --- districts -----------------------------------------------------------------------------------------------------
function districts(m) {
  return `
  <section class="cv-sec" id="cv-districts" data-sec="districts" aria-labelledby="cv-h-districts">
    <h3 id="cv-h-districts">${icon("l-developed", "🏙", { size: 15 })}${esc(t("cv.tabSemts"))}</h3>
    <div data-districts>${districtsHtml(m, undefined)}</div>
  </section>`;
}

// --- economy -------------------------------------------------------------------------------------------------------
// A town (ilçe merkezi) has population only: GSYH, SGK jobs and the peer comparison are published per il, so its
// section says so and points to the il merkezi instead of printing empty figures inside sentences.
function townNote(m, id, title, ic, emoji) {
  return `
  <section class="cv-sec" id="cv-${id}" data-sec="${id}" aria-labelledby="cv-h-${id}">
    <h3 id="cv-h-${id}">${icon(ic, emoji, { size: 15 })}${esc(t(title))}</h3>
    <p class="cv-note">${esc(t("cv.townNote", { name: m.city.name, il: m.province?.name || "" }))}</p>
  </section>`;
}

export function economy(m) {
  if (m.city.kind === "town") return townNote(m, "economy", "cv.tabEconomy", "y-gold", "💰");
  const c = m.city, nat = m.nation, n = nat.nation;
  const r = c.ranks || {};
  const cities = m.cityList;
  const perCap = perCapOf(m, c);
  const trPerCap = Number.isFinite(n.gdp_per_capita) ? n.gdp_per_capita : null; // same-year, as the il's
  const yields = nat.yields.map((y) => {
    const v = c.yields?.[y.key];
    const rk = r[y.key];
    return `<div class="cv-yield" style="--yc:${esc(y.color)}" title="${esc(y.label)}: ${esc(y.description || "")}">
      <div class="ico">${glyph(y, 20)}</div><div class="val">${yieldValue(y, v)}</div>
      <div class="lbl">${esc(y.key === "gold" ? t("panel.gdp") : y.label)}</div>
      ${rk != null ? `<div class="rk">#${rk} <small>/ ${countOf(cities, y.key)}</small></div>` : ""}</div>`;
  }).join("");
  const gi = m.gdpInds;
  const maxShare = gi.length ? Math.max(...gi.map((d) => Math.max(d.share, d.natShare))) : 1;
  const gdpRow = (d) => `<div class="cv-ind${d.undisclosed ? " und" : ""}" title="${esc(t("cv.gdpRowTip", { label: d.label, v: money(d.value), p: pct(d.share), tr: pct(d.natShare || 0) }))}">
      <span class="cv-ind-ic" style="--bg:${esc(d.color)}">${icon(d.icon, "•", { size: 13 })}</span>
      <span class="cv-ind-n">${esc(d.short)}${d.undisclosed ? "" : lqBadge(d.lq)}</span>
      <span class="cv-ind-v">${d.estimated ? "≈" : ""}${money(d.value)} <small>${pct(d.share, 0)}</small></span>
      ${bar(d.share / maxShare, d.undisclosed ? "#7c8494" : d.lq != null && d.lq >= 1.25 ? "#9fd76a" : "#c9a45c", d.undisclosed ? 0 : d.natShare / maxShare)}
    </div>`;
  return `
  <section class="cv-sec" id="cv-economy" data-sec="economy" aria-labelledby="cv-h-economy">
    <h3 id="cv-h-economy">${icon("y-gold", "💰", { size: 15 })}${esc(t("cv.tabEconomy"))}</h3>
    <p class="cv-note">${esc(t("cv.provinceWideNote"))}</p>
    <div class="cv-gdp">
      <div><span class="lbl">${esc(t("panel.gdp"))}${c.gdp_year ? ` (${c.gdp_year})` : ""}</span><b>${money(c.gdp)}</b>${r.gdp != null ? `<small>#${r.gdp} / ${countOf(cities, "gdp")}</small>` : ""}</div>
      <div><span class="lbl">${esc(t("cv.gdpPerPerson"))}</span><b>${money(perCap)}</b>${
        trPerCap && perCap != null ? `<small class="${perCap >= trPerCap ? "good" : "bad"}">${esc(t("panel.tr"))} ${money(trPerCap)}</small>` : ""}</div>
      <div><span class="lbl">${esc(t("cv.shareOfTr"))}</span><b>${c.gdp != null && n.gdp ? pct(c.gdp / n.gdp, 2) : "–"}</b><small>${esc(t("cv.ofPeople", { p: pct(c.population / n.population, 2) }))}</small></div>
    </div>
    <h4 class="cv-h4">${esc(t("panel.yieldsRank", { n: countOf(cities, "gdp") }))}</h4>
    <div class="cv-yields">${yields}</div>
    <h4 class="cv-h4">${esc(t("report.gdpByIndustry"))} <span class="muted">${esc(t("cv.tickTr"))}</span></h4>
    ${gi.length ? `<div class="cv-inds">${gi.slice(0, 8).map(gdpRow).join("")}</div>
      ${gi.length > 8 ? `<details class="cv-more"><summary>${esc(t("report.all", { n: gi.length }))}</summary><div class="cv-inds">${gi.slice(8).map(gdpRow).join("")}</div></details>` : ""}`
      : `<p class="muted cv-note">${esc(t("cv.noGdpBreakdown"))}</p>`}
    <p class="cv-note">${esc(t("cv.gdpNote", { src: nat.gdp_vintage || "TÜİK il GSYH" }))}</p>
  </section>`;
}

// --- workforce -----------------------------------------------------------------------------------------------------
export function workforce(m) {
  if (m.city.kind === "town") return townNote(m, "workforce", "cv.tabWorkforce", "y-production", "⚙️");
  const cards = m.inds.map((d) => {
    const spec = d.lq != null && d.lq >= 1.25;
    return `<div class="cv-bld${spec ? " spec" : ""}" title="${esc(t("cv.workerTip", { label: d.label, n: int(d.jobs), p: pct(d.share), tr: pct(d.natShare) }))}">
      ${medallion(d.icon, "•", d.color, 17)}
      <div class="cv-bld-t"><span class="cv-bld-n">${esc(d.short)}</span>
        <span class="cv-bld-v">${compact(d.jobs)} <small>${pct(d.share, 1)}</small></span></div>
      ${lqBadge(d.lq)}
    </div>`;
  }).join("");
  return `
  <section class="cv-sec" id="cv-workforce" data-sec="workforce" aria-labelledby="cv-h-workforce">
    <h3 id="cv-h-workforce">${icon("y-production", "⚙️", { size: 15 })}${esc(t("cv.tabWorkforce"))}</h3>
    <p class="cv-lead">${t("cv.workforceLead", { n: int(m.city.employed) })}</p>
    <div class="cv-blds">${cards || `<p class="muted cv-note">${esc(t("panel.noIndustry"))}</p>`}</div>
    <p class="cv-note">${esc(t("cv.workforceNote", { src: m.nation.vintage }))}</p>
  </section>`;
}

// --- resources -----------------------------------------------------------------------------------------------------
function resources(m) {
  const list = m.sites.map((s, k) => {
    const ty = s.type;
    const val = resourceValue(s.item, ty, compact);
    return `<button type="button" class="cv-site" data-site="${k}" title="${esc(t("cv.flyTo", { name: s.item.name }))}">
      <span class="cv-med" style="--bg:${esc(ty?.color || "#3a4a5e")}">${glyph(ty, 16)}</span>
      <span class="cv-site-t"><b>${esc(s.item.name)}</b><small>${esc(ty?.name || s.item.type)}</small>
        ${s.item.detail ? `<small class="cv-site-d">${esc(s.item.detail)}</small>` : ""}</span>
      <span class="cv-site-v">${esc(val)}<i aria-hidden="true">›</i></span>
    </button>`;
  }).join("");
  const mw = m.sites.filter((s) => s.type?.unit === "MW").reduce((a, s) => a + (s.item.value || 0), 0);
  const summary = m.sites.length
    ? `<p class="cv-lead">${esc(t("cv.sitesLead", { n: m.sites.length, mw: mw ? (mw >= 1000 ? `${dec(mw / 1000)} GW` : `${Math.round(mw)} MW`) : "–" }))}</p>`
    : `<p class="muted cv-note">${esc(t("cv.noSites"))}</p>`;
  return `
  <section class="cv-sec" id="cv-resources" data-sec="resources" aria-labelledby="cv-h-resources">
    <h3 id="cv-h-resources">${icon("resources", "⛏️", { size: 15 })}${esc(t("cv.tabResources"))}</h3>
    ${summary}
    <div class="cv-sites">${list}</div>
    ${m.sites.length ? `<p class="cv-note">${esc(t("cv.sitesNote"))}</p>` : ""}
  </section>`;
}

// --- compare -------------------------------------------------------------------------------------------------------
// Peers are the cities nearest in population; every figure is the province's (il geneli).
const COMPARE = {
  size: [
    ["report.population", (m, c) => c.population, (v) => popShort(v)],
    ["cv.gdpPerPerson", (m, c) => perCapOf(m, c), money],
    ["cv.growth", (m, c) => (Number.isFinite(c.growth) ? c.growth : null), (v) => signed(v)],
    ["cv.empRate", (m, c) => (c.employed != null && c.population ? c.employed / c.population : null), (v) => pct(v, 0)],
  ],
  people: [
    ["panel.medianAge", (m, c) => m.stateByPlate?.get((c.states || [])[0])?.median_age ?? null, (v) => dec(v)],
    ["panel.migration", (m, c) => m.stateByPlate?.get((c.states || [])[0])?.net_migration_rate ?? null, (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${dec(Math.abs(v))} ‰`],
    ["panel.household", (m, c) => m.stateByPlate?.get((c.states || [])[0])?.household_size ?? null, (v) => dec(v)],
  ],
};

export function compareTable(m, set = "size") {
  const rows = [m.city, ...m.peers];
  const cols = COMPARE[set] || COMPARE.size;
  const max = cols.map(([, f]) => Math.max(...rows.map((c) => Math.abs(f(m, c) ?? 0))) || 1);
  return `<div class="cv-cmp" role="table" aria-label="${esc(t("cv.peersAria", { name: m.city.name }))}">
    <div class="cv-cmp-r cv-cmp-h" role="row"><span role="columnheader">${esc(t("panel.kindCity"))}</span>${cols.map(([l]) => `<span role="columnheader">${esc(t(l))}</span>`).join("")}</div>
    ${rows.map((c, k) => `<div class="cv-cmp-r${k === 0 ? " me" : ""}" role="row">
      <span role="cell">${k === 0 ? `<b class="cv-cmp-n">${esc(c.name)}</b>` : `<button type="button" class="cv-cmp-n" data-peer="${esc(c.id)}" title="${esc(t("cv.openPeer", { name: c.full || c.name }))}">${esc(c.name)}</button>`}</span>
      ${cols.map(([, f, fmt], j) => {
        const v = f(m, c);
        const color = v != null && v < 0 ? "#f08a6a" : k === 0 ? "#ecd08e" : "#8fa6bd";
        return `<span role="cell"><em>${v == null ? "–" : esc(fmt(v))}</em>${bar(v == null ? 0 : Math.abs(v) / max[j], color)}</span>`;
      }).join("")}
    </div>`).join("")}
  </div>`;
}

export function compare(m) {
  if (m.city.kind === "town") return townNote(m, "compare", "cv.tabCompare", "layers", "⚖️");
  return `
  <section class="cv-sec" id="cv-compare" data-sec="compare" aria-labelledby="cv-h-compare">
    <h3 id="cv-h-compare">${icon("layers", "⚖️", { size: 15 })}${esc(t("cv.tabCompare"))}</h3>
    <p class="cv-lead">${esc(t("cv.compareLead", { n: m.peers.length }))}</p>
    <div class="cv-seg" role="group" aria-label="${esc(t("cv.metrics"))}">
      <button type="button" data-set="size" aria-pressed="true">${esc(t("cv.setSize"))}</button>
      <button type="button" data-set="people" aria-pressed="false">${esc(t("cv.setPeople"))}</button>
    </div>
    <div data-compare>${compareTable(m, "size")}</div>
  </section>`;
}

function footer(m) {
  const nat = m.nation;
  return `<div class="cv-foot">${esc(t("cv.foot", { src: nat.vintage, gdp: nat.gdp_vintage || "–", n: m.cityList.length }))}
    <a href="#" data-pedia>${esc(t("almanac.name"))} ›</a></div>`;
}

/**
 * Fill the dock. handlers: {onClose, onState(idx), onPeer(id), onSite(site), onSiteHover(site|null), onPedia,
 * loadCounties() → Promise<counties.json|null>, loadData(name) → Promise<data|null>, onDistricts(list)} (the
 * metro's districts once districts.json is in, for the map plaques).
 */
/**
 * Scrolls the dock to a section (its tab id, e.g. "districts"). Citizens and districts arrive later and change the
 * heights above, so the section is re-aligned as they do, for up to 4 s or until the viewer scrolls.
 */
export function goToSection(el, id) {
  const sec = el?.querySelector(`[data-sec="${id}"]`);
  if (!sec) return false;
  const align = () => {
    const nav = el.querySelector(".cv-tabs");
    el.scrollTop = Math.max(0, sec.offsetTop - (nav?.offsetHeight || 0) - 4);
    el.onscroll?.(); // the tab spy (a scroll event is not always sent for a programmatic jump)
  };
  align();
  let ro = null;
  const stop = () => {
    ro?.disconnect();
    ro = null;
    for (const tl of ["wheel", "touchstart", "keydown", "pointerdown"]) el.removeEventListener(tl, stop);
  };
  for (const tl of ["wheel", "touchstart", "keydown", "pointerdown"]) el.addEventListener(tl, stop, { passive: true });
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => { if (sec.isConnected) align(); else stop(); });
    for (const c of el.children) ro.observe(c);
  }
  setTimeout(stop, 4000);
  return true;
}

export function render(el, m, h) {
  el.classList.add("cv-dock");
  el.style.setProperty("--sc", css(m.stateRGB));
  el.innerHTML = header(m) + citizens(m) + districts(m) + economy(m) + workforce(m) + resources(m) + compare(m) + footer(m);
  el.scrollTop = 0;

  el.querySelector("[data-close]").onclick = () => h.onClose();
  el.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => h.onState(+b.dataset.state)));
  el.querySelector("[data-pedia]").onclick = (e) => { e.preventDefault(); h.onPedia(); };

  // Sites: hover lights the hex on the map, click flies there.
  el.querySelectorAll("[data-site]").forEach((b) => {
    const s = m.sites[+b.dataset.site];
    b.onclick = () => h.onSite(s);
    b.onmouseenter = b.onfocus = () => h.onSiteHover(s);
    b.onmouseleave = b.onblur = () => h.onSiteHover(null);
  });

  // Compare: metric sets and peer links (delegated, the table is re-rendered).
  const cmp = el.querySelector("[data-compare]");
  el.querySelectorAll("[data-set]").forEach((b) => (b.onclick = () => {
    el.querySelectorAll("[data-set]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cmp.innerHTML = compareTable(m, b.dataset.set);
  }));
  cmp?.addEventListener("click", (e) => { // a town's Compare section is a note: no table
    const b = e.target.closest("[data-peer]");
    if (b) h.onPeer(b.dataset.peer);
  });

  // Tabs scroll to their section; the active tab follows the scroll position.
  const nav = el.querySelector(".cv-tabs");
  const tabs = [...el.querySelectorAll("[data-tab]")];
  const secs = tabs.map((tl) => el.querySelector(`[data-sec="${tl.dataset.tab}"]`));
  tabs.forEach((tl, k) => (tl.onclick = () => {
    const top = secs[k].offsetTop - nav.offsetHeight - 4;
    el.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
  const spy = () => {
    const y = el.scrollTop + nav.offsetHeight + 24;
    let k = 0;
    secs.forEach((s, j) => { if (s.offsetTop <= y) k = j; });
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 4) k = secs.length - 1;
    tabs.forEach((tl, j) => tl.classList.toggle("on", j === k));
  };
  el.onscroll = spy;
  spy();

  // Citizens and districts arrive with their files (each loaded once, on demand).
  const czHost = el.querySelector("[data-citizens]");
  Promise.resolve(h.loadData?.("citizens")).then((data) => {
    if (!czHost.isConnected) return;
    czHost.innerHTML = citizensHtml(m, data ?? null);
    mountCitizens(czHost, m, data);
  }, () => { if (czHost.isConnected) czHost.innerHTML = citizensHtml(m, null); });
  const dHost = el.querySelector("[data-districts]");
  const typeSlot = el.querySelector("[data-ctype]");
  Promise.resolve(h.loadData?.("districts")).then((dd) => {
    if (!dHost.isConnected) return;
    dHost.innerHTML = districtsHtml(m, dd ?? null);
    typeSlot.innerHTML = badgeHtml(m, dd ?? null);
    h.onDistricts?.(dd ? cityDistricts(dd, m.city.id) : []);
  }, () => { if (dHost.isConnected) dHost.innerHTML = districtsHtml(m, null); });

  // Member ilçeler arrive with counties.json (loaded once, on demand).
  const host = el.querySelector("[data-counties]");
  Promise.resolve(h.loadCounties()).then((data) => {
    if (host.isConnected) host.innerHTML = countiesTable(m, data);
  }, () => { if (host.isConnected) host.innerHTML = `<p class="muted cv-note">${esc(t("cv.noDistrictTable"))}</p>`; });
}
