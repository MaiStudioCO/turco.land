// The Almanak: what every number means and exactly where it comes from.
//
// PAGES lists the pages in order (ASCII ids; titles in tr.js). renderPage(id, data) is pure — it builds a page's HTML
// from the data files — so the Almanak can be checked outside the browser. A page's `needs` are files the app loads
// on demand (app.loadData); initPedia fetches them before showing the page.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";
import { t } from "../i18n/tr.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const num = (v) => (Number.isFinite(v) ? v.toLocaleString("tr-TR") : "–");
const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;
const p = (html) => `<p>${html}</p>`;
const rule = (title, text) => (text ? `<h4>${esc(title)}</h4><p>${esc(text)}</p>` : "");

export const PAGES = [
  { id: "about", title: "almanac.about", icon: "pedia", emoji: "📖" },
  { id: "yields", title: "almanac.yields", icon: "y-production", emoji: "⚙️" },
  { id: "lenses", title: "almanac.lenses", icon: "layers", emoji: "▤" },
  { id: "layers", title: "almanac.layers", icon: "terrain", emoji: "🗺️", needs: ["infrastructure", "trade", "earthquakes", "wonders"] },
  { id: "cities", title: "almanac.cities", icon: "pop", emoji: "🏙️", needs: ["districts"] },
  { id: "terrain", title: "almanac.terrain", icon: "terrain", emoji: "🗺️" },
  { id: "sources", title: "almanac.sources", icon: "pedia", emoji: "📖" },
];
export const pageTitles = () => PAGES.map((pg) => t(pg.title));

const RENDER = {
  about: (data) => `
    ${p(t("almanac.aboutIntro"))}
    <h4>${esc(t("almanac.howBuilt"))}</h4>
    ${p(esc(t("almanac.aboutGrid", { cols: data.world.grid.cols, rows: data.world.grid.rows, km: data.world.grid.radius * 2 })))}
    ${p(esc(t("almanac.aboutCities")))}
    ${p(esc(t("almanac.aboutForeign")))}
    <h4>${esc(t("almanac.controls"))}</h4>
    ${p(esc(t("almanac.aboutControls")))}
    ${p(esc(t("almanac.aboutLink")))}
    ${p(t("almanac.aboutCredit"))}`,
  yields: (data) => `
    ${p(esc(t("almanac.yieldsIntro")))}
    <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}${y.key === "gold" ? ` (${esc(t("panel.gdp"))})` : ""}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
    ${p(esc(t("almanac.yieldsCaveat")))}`,
  lenses: (data) => `
    ${p(esc(t("almanac.lensesIntro", { vintage: data.lenses.vintage || "" })))}
    ${p(esc(t("almanac.lensesLegend")))}
    ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
      const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
      if (!ls.length) return "";
      return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
        <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
        <h4>${esc(l.name)}</h4><p>${esc(l.description)}${l.note ? `<br><i>${esc(l.note)}</i>` : ""}<br>
        <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
        <span class="muted">${esc(t("almanac.lensScale", { scale: t(l.scale === "log" ? "almanac.scaleLog" : "almanac.scaleLinear"), a: num(l.domain?.[0]), b: num(l.domain?.[1]), unit: l.unit || "" }))}${
          l.higher_is === "good" ? ` · ${esc(t("almanac.higherGood"))}` : l.higher_is === "bad" ? ` · ${esc(t("almanac.higherBad"))}` : ""}${l.source ? " · " + esc(srcName(data, l.source)) : ""}</span></p></div></div>`).join("")}`;
    }).join("")}`,
  layers: (data) => {
    const inf = data.infrastructure?.rules || {}, eq = data.earthquakes?.rules || {};
    const wonders = data.wonders?.rules || [];
    return `
    ${p(esc(t("almanac.layersIntro")))}
    ${rule(t("almanac.roads"), inf.roads)}${rule(t("almanac.rail"), inf.rail)}
    ${rule(t("almanac.ports"), inf.ports)}${rule(t("almanac.airports"), inf.airports)}
    ${rule(t("almanac.migration"), [data.trade?.rule, data.trade?.path_note].filter(Boolean).join(" "))}
    ${rule(t("almanac.quakes"), eq.events)}${rule(t("almanac.quakesRecent"), eq.recent)}${rule(t("almanac.quakesNotable"), eq.notable)}
    ${wonders.length ? `<h4>${esc(t("almanac.wonders"))}</h4>${wonders.map((r) => p(esc(r.text))).join("")}` : ""}
    ${resourcesHtml(data)}`;
  },
  cities: (data) => {
    const d = data.districts;
    const badges = new Set(["Başkent", "Üniversite şehri", "Tarım şehri"]);
    for (const c of d?.catalog || []) {
      badges.add(c.badge.label);
      Object.values(c.badge.labels || {}).forEach((x) => badges.add(x));
    }
    return `
    ${rule(t("almanac.cityRule"), data.nation.rules?.metro)}
    ${rule(t("almanac.townRule"), data.nation.rules?.town)}
    ${p(esc(t("almanac.provinceNote")))}
    ${d ? `<h4>${esc(t("almanac.semts"))}</h4>${p(esc(d.rule?.text || ""))}
      <table>${d.catalog.map((c) => `<tr><td class="nm"><b style="color:${esc(c.color)}">${esc(c.name)}</b></td><td>${esc(c.description)}${c.caveat ? `<br><span class="muted">${esc(c.caveat)}</span>` : ""}</td></tr>`).join("")}</table>
      <h4>${esc(t("almanac.badges"))}</h4>${p(esc([...badges].join(" · ")))}${p(esc(t("almanac.badgesNote")))}` : ""}`;
  },
  terrain: (data) => {
    const tb = data.w?.tables || resolveTables(data.world.tables);
    const hasCover = Array.isArray(data.world.cover);
    const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
      COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
    return `
    ${p(esc(t("almanac.terrainIntro")))}
    <h4>${icon("l-forest", "🌲", { size: 16 })} ${esc(t("almanac.cover"))}</h4>
    ${hasCover ? `${p(esc(t("almanac.coverIntro")))}<table>${tb.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
      : `<p class="muted">${esc(t("almanac.noCover"))}</p>`}
    <h4>${esc(t("almanac.relief"))}</h4>
    <table>${tb.relief.map(row).join("")}</table>
    <h4>${icon("r-hydro", "💧", { size: 16 })} ${esc(t("almanac.water"))}</h4>
    <table>${tb.water.filter((x) => x.id > 0).map(row).join("")}</table>
    ${data.world.notes?.water ? p(esc(data.world.notes.water)) : ""}
    <h4>${esc(t("almanac.beyond"))}</h4>
    <p class="muted">${esc(t("almanac.aboutForeign"))}</p>`;
  },
  sources: (data) => `
    ${p(esc(t("almanac.sourcesIntro")))}
    ${data.sources.map((s) => `
      <h4 id="src-${esc(s.id)}">${esc(s.title)}</h4>
      <p>${esc(s.description)}<br>
      <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
      <a href="${esc(s.homepage)}" target="_blank" rel="noopener">${esc(t("almanac.homepage"))}</a></span></p>
      <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1).replace(".", ",")} MB</td></tr>`).join("")}</table>`).join("")}`,
};

const srcName = (data, id) => data.sources?.find((s) => s.id === id)?.title || id || "";

function resourcesHtml(data) {
  const r = data.resources;
  if (!r?.types?.length) return "";
  const count = new Map();
  for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
  return `<h4>${esc(t("almanac.resources"))}</h4>${p(esc(t("almanac.resourcesIntro")))}
    <table class="res-table"><tr><th></th><th>${esc(t("almanac.resType"))}</th><th>${esc(t("almanac.resRule"))}</th><th>${esc(t("almanac.resSites"))}</th></tr>
    ${r.types.map((ty) => `<tr>
      <td class="ic"><span class="res-ic" style="background:${esc(ty.color || "#24384f")};color:${inkOn(ty.color)}">${glyph(ty, 20)}</span></td>
      <td class="nm"><b>${esc(ty.name)}</b>${ty.unit ? `<br><span class="muted">${esc(t("almanac.resUnit", { unit: ty.unit }))}</span>` : ""}</td>
      <td>${esc(ty.description || "")}<br><span class="muted">${esc(t("report.source", { src: srcName(data, ty.source) }))}</span></td>
      <td class="num">${count.get(ty.id) || 0}</td></tr>`).join("")}</table>`;
}

/** One page's HTML (title heading included) from the data files; unknown ids give the first page. */
export function renderPage(id, data) {
  const pg = PAGES.find((x) => x.id === id) || PAGES[0];
  return `${h2(pg.icon, pg.emoji, t(pg.title))}${RENDER[pg.id](data)}`;
}

/**
 * data: {world, nation, lenses (lenses.json), sources, w, resources, states}; loadData(name) → Promise of a file (for
 * the pages' `needs`).
 */
export function initPedia(data, { loadData = null } = {}) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  let restoreFocus = null;

  const show = (id) => {
    const pg = PAGES.find((x) => x.id === id) || PAGES[0];
    const missing = (pg.needs || []).filter((n) => data[n] === undefined);
    body.innerHTML = renderPage(pg.id, data);
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === pg.id;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
    if (missing.length && loadData) {
      Promise.all(missing.map((n) => loadData(n).then((v) => (data[n] = v), () => (data[n] = null)))).then(() => {
        if (nav.querySelector("button.active")?.dataset.page === pg.id) body.innerHTML = renderPage(pg.id, data);
      });
    }
  };
  nav.innerHTML = `<div class="hd">${esc(t("almanac.name"))}</div>` + PAGES.map((pg) => `<button data-page="${esc(pg.id)}">${esc(t(pg.title))}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "about") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
