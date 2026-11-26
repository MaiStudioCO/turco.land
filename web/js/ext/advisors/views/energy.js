// Enerji ve kaynaklar advisor: the mapped power plants (resources.json, WRI Global Power Plant Database 2021) by type,
// by il (states.json energy) and one by one.
import { esc, fin } from "../core/util.js";
import { mw, int } from "../core/fmt.js";
import { barList, shareBar, stackedBars, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, chips, sourcesHtml } from "../core/view.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { glyph } from "../../../ui/icon.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("en.sec.mix"), t("en.sec.filter"), t("en.sec.sites"), t("en.sec.iller"), t("en.sec.symbols")];

const GROUPS = [
  { id: "thermal", label: t("en.groupThermal"), types: ["coal_plant", "gas_plant", "geothermal"] },
  { id: "water", label: t("en.groupHydro"), types: ["hydro"] },
  { id: "renew", label: t("en.groupRenew"), types: ["wind", "solar"] },
];

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const res = app.data.resources;
  if (!res) {
    el.innerHTML = `<p class="adv-empty pad">${esc(t("en.none"))}</p>`;
    return {};
  }
  const types = res.types.filter((ty) => ty.unit === "MW");
  const typeById = new Map(types.map((ty) => [ty.id, ty]));
  const items = res.items.map((it, i) => ({ ...it, idx: i, key: String(i) })).filter((it) => typeById.has(it.type));
  const nat = res.summary?.national || {};
  const states = app.data.states || [];
  const stateIdx = new Map(states.map((s, i) => [s.abbr, i]));
  const provinceName = (plate) => states[stateIdx.get(plate)]?.name || plate || "";
  // Draw groups in GROUPS order, plus any type the groups do not list.
  const listed = new Set(GROUPS.flatMap((g) => g.types));
  const groups = GROUPS.map((g) => ({ ...g, types: g.types.filter((id) => typeById.has(id)) })).filter((g) => g.types.length);
  const extra = types.filter((ty) => !listed.has(ty.id)).map((ty) => ty.id);
  if (extra.length) groups.push({ id: "other", label: t("en.groupOther"), types: extra });

  const st = { on: new Set(types.map((ty) => ty.id)), min: 0, state: null };
  ctx.setShowResources(true);

  // --- headline -------------------------------------------------------------------------------------------------
  const totalMW = types.reduce((a, ty) => a + (nat[ty.id]?.value || 0), 0);
  const sites = types.reduce((a, ty) => a + (nat[ty.id]?.count || 0), 0);
  const biggest = [...items].filter((it) => fin(it.value)).sort((a, b) => b.value - a.value)[0];
  const top = el.appendChild(document.createElement("div"));
  top.innerHTML = tiles([
    { label: t("en.tileMw"), value: mw(totalMW), sub: t("en.tileMwSub") },
    { label: t("en.tileSites"), value: int(sites), sub: t("en.tileSitesSub", { n: int(types.length) }) },
    { label: t("en.tileBiggest"), value: biggest ? mw(biggest.value) : "–", sub: biggest ? biggest.name : "" },
  ]) + `<p class="adv-callout">${esc(res.summary?.note || "")}</p>`;

  // --- national mix ---------------------------------------------------------------------------------------------
  const mixBody = section(el, { title: SECTIONS[0], kicker: t("en.mixKicker"), note: t("en.mixNote") });
  const mixParts = types.map((ty) => ({ key: ty.id, label: ty.name, value: nat[ty.id]?.value || 0, color: ty.color, text: mw(nat[ty.id]?.value), icon: glyph(ty, 14) })).sort((a, b) => b.value - a.value);
  const mixHover = (p) => {
    if (!p) { link.hover(null); bubbles.setSelected(null); return; }
    link.hover({ resources: new Set(visible().filter((it) => it.type === p.key).map((it) => it.idx)), dimOthers: true });
    bubbles.setSelected(new Set(visible().filter((it) => it.type === p.key).map((it) => it.key)));
  };
  const solo = (typeId) => {
    const only = st.on.size === 1 && st.on.has(typeId);
    st.on = only ? new Set(types.map((ty) => ty.id)) : new Set([typeId]);
    typeChips.set(st.on);
    apply();
  };
  shareBar(mixBody, { parts: mixParts, legend: false, onHover: mixHover, onClick: (p) => solo(p.key) });
  const mixBars = barList(mixBody, {
    rows: mixParts.map((p) => ({ ...p, sub: t("en.nSites", { n: int(nat[p.key]?.count || 0) }) })),
    onHover: mixHover, onClick: (p) => solo(p.key), ariaLabel: SECTIONS[0],
  });

  // --- filters --------------------------------------------------------------------------------------------------
  const fBody = section(el, { title: SECTIONS[1], note: t("en.filterNote") });
  const typeChips = chips(fBody, {
    label: t("en.types"),
    items: groups.flatMap((g) => g.types.map((id) => {
      const ty = typeById.get(id);
      return { key: id, label: ty.name, color: ty.color, icon: glyph(ty, 13), count: nat[id]?.count ?? null };
    })),
    onChange: (on) => { st.on = on; apply(); },
  });
  const quick = document.createElement("div");
  quick.className = "adv-row";
  quick.innerHTML = groups.map((g) => `<button type="button" class="adv-mini" data-g="${g.id}">${esc(g.label)}</button>`).join("") +
    `<button type="button" class="adv-mini" data-g="all">${esc(t("cul.all"))}</button><button type="button" class="adv-mini" data-g="none">${esc(t("ex.none"))}</button>`;
  fBody.appendChild(quick);
  quick.addEventListener("click", (e) => {
    const g = e.target.closest("[data-g]")?.dataset.g;
    if (!g) return;
    st.on = g === "all" ? new Set(types.map((ty) => ty.id)) : g === "none" ? new Set() : new Set(groups.find((x) => x.id === g).types);
    typeChips.set(st.on);
    apply();
  });
  const slider = document.createElement("div");
  slider.className = "adv-slider";
  slider.innerHTML = `<label><span>${esc(t("en.minSize"))}</span><input type="range" min="0" max="3000" step="100" value="0" aria-label="${esc(t("en.minAria"))}"><b>${esc(t("en.anySize"))}</b></label>`;
  fBody.appendChild(slider);
  const range = slider.querySelector("input");
  range.addEventListener("input", () => {
    st.min = +range.value;
    slider.querySelector("b").textContent = st.min ? `≥ ${int(st.min)} MW` : t("en.anySize");
    apply();
  });
  const stateChip = document.createElement("div");
  stateChip.className = "adv-row adv-filterbar";
  fBody.appendChild(stateChip);
  stateChip.addEventListener("click", (e) => { if (e.target.closest("[data-clear-state]")) setState(null); });
  const legendBox = document.createElement("div");
  fBody.appendChild(legendBox);

  // --- sites ----------------------------------------------------------------------------------------------------
  const tBody = section(el, { title: SECTIONS[2], note: t("en.sitesNote") });
  const table = createTable(tBody, {
    caption: SECTIONS[2],
    search: t("en.search"),
    searchText: (r) => `${r.name} ${provinceName(r.state)} ${r.detail || ""} ${typeById.get(r.type)?.name || ""}`,
    rank: true,
    columns: [
      { key: "name", label: t("en.colSite"), align: "l", width: "minmax(0,1.7fr)", value: (r) => r.name, html: (r) => `<span class="ic">${glyph(typeById.get(r.type), 13)}</span>${esc(r.name)}` },
      { key: "type", label: t("kn.colType"), align: "l", width: "minmax(0,1fr)", value: (r) => typeById.get(r.type)?.name,
        text: (r) => (typeById.get(r.type)?.name || r.type).replace(/ santrali$/, ""), tip: (r) => typeById.get(r.type)?.name || r.type },
      { key: "state", label: t("adv.colIl"), align: "l", width: "minmax(104px,.9fr)", value: (r) => provinceName(r.state), text: (r) => provinceName(r.state) || "–" },
      { key: "value", label: t("en.colMw"), width: "minmax(0,.8fr)", value: (r) => (fin(r.value) ? r.value : null), text: (r) => (fin(r.value) ? mw(r.value) : "–") },
    ],
    rows: [],
    sort: { key: "value", dir: "desc" },
    maxHeight: 300,
    onHover: (r) => {
      link.hover(r ? { resources: new Set([r.idx]), dimOthers: true, label: r.name } : null);
      bubbles.setHot(r ? r.key : null);
    },
    onClick: (r) => flyTo(r),
  });
  function flyTo(r) {
    focusPoint(app, r.x, r.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- per il ---------------------------------------------------------------------------------------------------
  const sBody = section(el, { title: SECTIONS[3], note: t("en.illerNote") });
  const stateRows = states
    .map((s, i) => ({ key: s.abbr, label: s.name, idx: i, parts: s.energy?.by_type || {}, total: s.energy?.total || 0, text: mw(s.energy?.total) }))
    .filter((r) => r.total > 0)
    .sort((a, b) => b.total - a.total);
  const stacks = stackedBars(sBody, {
    rows: stateRows, keys: types.map((ty) => ({ key: ty.id, label: ty.name, color: ty.color })), fmt: (v) => mw(v),
    ariaLabel: SECTIONS[3],
    onHover: (x) => {
      if (!x) return link.hover(null);
      const set = x.part ? new Set(items.filter((it) => it.state === x.row.key && it.type === x.part).map((it) => it.idx)) : undefined;
      link.hover({ states: new Set([x.row.idx]), resources: set, dimOthers: true, label: x.part ? `${x.row.label}: ${typeById.get(x.part)?.name || x.part}` : x.row.label });
    },
    onClick: (x) => setState(st.state === x.row.key ? null : x.row.key, true),
  });
  const noPower = states.filter((s) => !(s.energy?.total > 0)).length;
  if (noPower) sBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(t("en.noPower", { n: int(noPower) }))}</p>`);

  // --- explainer ------------------------------------------------------------------------------------------------
  const eBody = section(el, { title: SECTIONS[4], note: t("en.symbolsNote") });
  eBody.innerHTML = groups.map((g) => `<h4 class="adv-h4">${esc(g.label)}</h4>${g.types.map((id) => {
    const ty = typeById.get(id);
    const s = nat[id] || {};
    const src = data.source(ty.source);
    return `<div class="adv-explain" style="--cc:${esc(ty.color)}"><span class="ic">${glyph(ty, 22)}</span><div>
      <b>${esc(ty.name)}</b> <span class="sub">${esc(t("en.explainSub", { n: int(s.count || 0), mw: mw(s.value) }))}</span>
      <p>${esc(ty.description)}</p><span class="src">${esc(t("en.source", { src: src ? `${src.title} (${src.vintage || src.publisher})` : ty.source }))}</span></div></div>`;
  }).join("")}`).join("");

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["wri_gppd"], [
    esc(t("en.cavWri")),
    esc(t("en.cavThreshold")),
    esc(t("en.cavCapacity")),
  ]));

  // --- map ------------------------------------------------------------------------------------------------------
  const bubbles = ctx.bubbles("sites", {
    rMax: 24,
    tip: (b) => {
      const it = b.it, ty = typeById.get(it.type);
      return `<b>${esc(it.name)}</b><br>${esc(ty.name)} · <b>${esc(mw(it.value))}</b>${it.state ? ` · ${esc(provinceName(it.state))}` : ""}${it.detail ? `<br><span class="sub">${esc(it.detail)}</span>` : ""}`;
    },
    onHover: (b) => table.setHot(b ? b.key : null),
    onClick: (b) => { table.setHot(b.key); flyTo(b.it); },
  });

  function visible() {
    return items.filter((it) => st.on.has(it.type) && (!st.min || (fin(it.value) && it.value >= st.min)) && (!st.state || it.state === st.state));
  }

  function setState(plate, fly = false) {
    st.state = plate;
    stacks.setSelected(plate);
    apply();
    if (plate && fly) {
      const b = app.highlightBounds({ states: new Set([stateIdx.get(plate)]) });
      if (b) frameBox(app, b, { pad: 30, maxScale: 2.6 });
    }
  }

  function apply() {
    const all = st.on.size === types.length && !st.min;
    ctx.setResourceFilter(all ? null : { types: new Set(st.on), minValue: st.min || undefined });
    const vis = visible();
    table.setRows(vis);
    const vMax = Math.max(1, ...items.filter((it) => fin(it.value)).map((it) => it.value));
    bubbles.set(vis.filter((it) => fin(it.value)).map((it) => ({ key: it.key, x: it.x, y: it.y, value: it.value, color: typeById.get(it.type).color, it })), { vMax });
    const sIdx = st.state ? stateIdx.get(st.state) : null;
    link.base({ dimOthers: true, states: sIdx != null ? new Set([sIdx]) : undefined });
    stateChip.innerHTML = st.state
      ? `<span class="adv-fchip">${t("en.ilChip", { name: `<b>${esc(states[sIdx]?.name || st.state)}</b>`, n: int(vis.length) })}<button type="button" data-clear-state aria-label="${esc(t("en.clearIl"))}">✕</button></span>`
      : "";
    const r = (v) => 24 * Math.sqrt(v / vMax);
    legendBox.innerHTML = sizeLegend([250, 1000, 4000].filter((v) => v <= vMax * 1.2), r, (v) => `${int(v)} MW`, t("en.circleArea"));
    mixBars.setSelected(st.on.size === 1 ? [...st.on][0] : null);
  }
  apply();

  return {
    onMapHover(h) {
      if (h.resource) {
        const it = items.find((x) => x.idx === res.items.indexOf(h.resource));
        if (it) table.setHot(it.key);
      }
    },
    onEscape() {
      if (st.state) { setState(null); return true; }
      return false;
    },
    destroy() {},
  };
}
