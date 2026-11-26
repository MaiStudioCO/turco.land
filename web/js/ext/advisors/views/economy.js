// Ekonomi advisor: GSYH by sector, il GSYH on the map, leading iller, specialisation and growth vs output.
// Level: the 81 il (TÜİK publishes GSYH by il; SGK counts insured workers where the workplace is).
import { esc, fin, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, pct, signedPct, count3, fmtShort, fmtValue } from "../core/fmt.js";
import { barList, rampLegend, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, selectBox, sourcesHtml, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { icon } from "../../../ui/icon.js";
import { hasIcon } from "../../../icons.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("eco.sec.gdp"), t("eco.sec.map"), t("eco.sec.leaders"), t("eco.sec.spec"), t("eco.sec.scatter")];

// TÜİK GSYH sectors (A10) → the SGK section whose specialisation table a click opens.
const GDP_TO_JOBS = {
  agriculture: "agriculture", industry: "mining", manufacturing: "manufacturing", construction: "construction",
  trade_transport: "trade", information: "information", finance: "finance", real_estate: "real_estate",
  professional: "professional", public: "public_admin", other: "arts",
};
const JOBS_TO_GDP = Object.fromEntries(Object.entries(GDP_TO_JOBS).map(([g, j]) => [j, g]));
const indIcon = (k) => (hasIcon(`i-${k}`) ? icon(`i-${k}`, "•", { size: 14 }) : "");
// NACE division titles are long ("Bitkisel ve hayvansal üretim ile avcılık ve …"): the clause before " ile " or a comma.
const clip = (s) => String(s || "").replace(/\s*\([^)]*\)/g, "").split(/,| ile /)[0].trim();

export async function mount(ctx) {
  const { app, data, el, link, params } = ctx;
  const nation = app.data.nation;
  const n = nation.nation || {};
  const iller = data.levels.states;
  const rows = iller.rows;
  const raw = app.data.states || [];
  const gdpInd = n.gdp_by_industry || {};
  const jobInd = Object.keys(nation.industries || {});
  const districts = await app.loadData("districts").catch(() => null);

  // --- headline -------------------------------------------------------------------------------------------------
  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("eco.tileGdp", { year: n.gdp_year || "" }), value: money(n.gdp), sub: t("eco.tileGdpSub") },
    { label: t("eco.tileEmployed"), value: count3(n.employed), sub: t("eco.tileEmployedSub", { year: nation.year || "" }) },
    { label: t("eco.tilePc"), value: money(data.natGdpPc), sub: t("eco.tilePcSub", { year: n.gdp_year || "" }) },
  ]));

  // --- GSYH by sector -------------------------------------------------------------------------------------------
  const indBody = section(el, { title: SECTIONS[0], kicker: "Türkiye", note: t("eco.gdpNote") });
  const indRows = Object.entries(gdpInd).filter(([, v]) => fin(v)).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({
    key: k, label: nation.gdp_industries?.[k] || k, value: v, text: money(v), sub: pct(v / n.gdp), icon: indIcon(GDP_TO_JOBS[k] || k),
  }));
  const indBars = barList(indBody, {
    rows: indRows, ariaLabel: SECTIONS[0],
    onHover: (r) => {
      if (!r) return link.hover(null);
      const top = raw.map((s, i) => ({ i, v: ratio(s.gdp_by_industry?.[r.key], s.gdp) })).filter((x) => fin(x.v)).sort((a, b) => b.v - a.v).slice(0, 8);
      link.hover({ states: new Set(top.map((x) => x.i)), dimOthers: true });
    },
    onClick: (r) => { if (GDP_TO_JOBS[r.key]) setIndustry(GDP_TO_JOBS[r.key]); specBody.scrollIntoView({ behavior: "smooth", block: "start" }); },
  });

  // --- map: il GSYH circles, at the il merkezi ------------------------------------------------------------------
  const mapBody = section(el, { title: SECTIONS[1], note: t("eco.mapNote") });
  const ppDomain = robustDomain(rows.map((r) => r.v.gdp_pc), 0.03, true) || [200000, 900000];
  const ppColor = colorScale({ type: "seq", domain: ppDomain, ramp: RAMPS.gold });
  const gMax = Math.max(...rows.map((r) => r.v.gdp || 0));
  const capital = new Map((app.data.cities || []).filter((c) => c.kind !== "town").map((c) => [(c.states || [])[0], c]));
  const at = (r) => {
    const c = capital.get(r.key);
    if (c && Number.isInteger(c.cell)) return [app.w.grid.cx(c.cell), app.w.grid.cy(c.cell)];
    const lb = raw[r.ref]?.label;
    return lb ? [lb.x, lb.y] : null;
  };
  const bubbles = ctx.bubbles("gdp", {
    rMax: 30, minR: 2, alpha: 0.6,
    tip: (b) => t("eco.bubbleTip", { name: esc(b.row.name), gdp: money(b.row.v.gdp), pc: money(b.row.v.gdp_pc), pop: count3(b.row.v.population) }),
    onHover: (b) => { table.setHot(b ? b.key : null); scatter.setHot(b ? b.key : null); link.hover(b ? rowsHighlight(iller, [b.row]) : null); },
    onClick: (b) => iller.focus(b.row),
  });
  const bubbleItems = rows.filter((r) => fin(r.v.gdp) && at(r)).map((r) => {
    const [x, y] = at(r);
    return { key: r.key, x, y, value: r.v.gdp, color: ppColor(r.v.gdp_pc), row: r };
  });
  bubbles.set(bubbleItems, { vMax: gMax });
  const showBubbles = document.createElement("label");
  showBubbles.className = "adv-check";
  showBubbles.innerHTML = `<input type="checkbox" checked> ${esc(t("eco.showCircles"))}`;
  showBubbles.querySelector("input").addEventListener("change", (e) => bubbles.set(e.target.checked ? bubbleItems : [], { vMax: gMax }));
  mapBody.appendChild(showBubbles);
  mapBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.gold, domain: ppDomain, fmt: money, label: t("eco.tilePc") })
    + sizeLegend([1e11, 1e12, 1e13].filter((v) => v <= gMax), (v) => 30 * Math.sqrt(v / gMax), money, t("eco.circleArea")));

  // --- leaders --------------------------------------------------------------------------------------------------
  const lBody = section(el, { title: SECTIONS[2], note: t("eco.leadersNote") });
  segmented(lBody, {
    label: t("adv.rankBy"), value: "gdp",
    options: [{ value: "gdp", label: t("eco.rankGdp") }, { value: "gdp_pc", label: t("eco.rankPc") }, { value: "growth", label: t("eco.rankGrowth") }],
    onChange: (v) => table.setColumns(cols, { key: v, dir: "desc" }),
  });
  const cols = [
    { key: "name", label: t("adv.colIl"), align: "l", value: (r) => r.name, text: (r) => r.name },
    { key: "gdp", label: "GSYH", value: (r) => r.v.gdp, text: (r) => money(r.v.gdp), bar: { max: gMax, color: "rgba(224,181,76,.35)" } },
    { key: "gdp_pc", label: t("eco.colPc"), value: (r) => r.v.gdp_pc, text: (r) => money(r.v.gdp_pc) },
    { key: "growth", label: t("eco.colGrowth"), value: (r) => r.v.growth, text: (r) => signedPct(r.v.growth) },
  ];
  const table = createTable(lBody, {
    caption: t("eco.leadersCaption"), columns: cols, rows, sort: { key: "gdp", dir: "desc" }, rank: true, maxHeight: 280,
    search: t("adv.searchIl"),
    onHover: (r) => { link.hover(r ? rowsHighlight(iller, [r]) : null); bubbles.setHot(r ? r.key : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => iller.focus(r),
  });

  // --- specialisation (SGK sections, plus each il's strongest NACE division from districts.json) ----------------
  const specBody = section(el, { title: SECTIONS[3], note: t("eco.specNote") });
  let industry = params.industry && jobInd.includes(params.industry) ? params.industry : "manufacturing";
  const indSel = selectBox(specBody, {
    label: t("eco.sector"), value: industry,
    options: jobInd.map((k) => ({ value: k, label: nation.industries[k] })),
    onChange: (v) => setIndustry(v),
  });
  const specInfo = document.createElement("p");
  specInfo.className = "adv-note";
  specBody.appendChild(specInfo);
  const lq = (r, k = industry) => {
    const s = raw[r.ref];
    const tr = ratio(n.jobs?.[k], n.employed);
    return tr && s ? ratio(ratio(s.jobs?.[k], s.employed), tr) : null;
  };
  const division = (r) => {
    const top = districts?.cities?.[r.key]?.top?.[0];
    return top ? { name: districts.industries?.[top.division]?.title || top.division, lq: top.lq } : null;
  };
  const specCols = (maxLq) => [
    { key: "name", label: t("adv.colIl"), align: "l", value: (r) => r.name, text: (r) => r.name },
    { key: "share", label: t("eco.colShare"), value: (r) => ratio(raw[r.ref]?.jobs?.[industry], raw[r.ref]?.employed), text: (r) => pct(ratio(raw[r.ref]?.jobs?.[industry], raw[r.ref]?.employed)) },
    { key: "lq", label: t("eco.colLq"), value: (r) => lq(r), text: (r) => fmtValue("lq", lq(r)), bar: { max: maxLq, color: "rgba(74,134,214,.45)" } },
    { key: "workers", label: t("eco.colWorkers"), value: (r) => raw[r.ref]?.jobs?.[industry], text: (r) => count3(raw[r.ref]?.jobs?.[industry]) },
    ...(districts ? [{ key: "division", label: t("eco.colDivision"), align: "l", width: "minmax(0,1.4fr)", value: (r) => division(r)?.lq,
      html: (r) => { const d = division(r); return d ? `<span title="${esc(d.name)}">${esc(clip(d.name))} <span class="sub">${esc(fmtValue("lq", d.lq))}</span></span>` : "–"; } }] : []),
  ];
  const specTable = createTable(specBody, {
    caption: t("eco.specCaption"), rank: true, maxHeight: 260, rows: [], columns: specCols(1),
    sort: { key: "lq", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(iller, [r]) : null); scatter.setHot(r ? r.key : null); bubbles.setHot(r ? r.key : null); },
    onClick: (r) => iller.focus(r),
  });

  // --- scatter --------------------------------------------------------------------------------------------------
  const scBody = section(el, { title: SECTIONS[4], note: t("eco.scatterNote") });
  const scCtl = document.createElement("div");
  scCtl.className = "adv-row";
  scBody.appendChild(scCtl);
  let colorBy = "lq";
  selectBox(scCtl, {
    label: t("ex.colour"), value: colorBy,
    options: [{ value: "lq", label: t("eco.colourLq") }, { value: "median_age", label: t("eco.colourAge") }, { value: "none", label: t("ex.none") }],
    onChange: (v) => { colorBy = v; drawScatter(); },
  });
  const legendEl = document.createElement("div");
  const scatter = createScatter(scBody, {
    points: [], height: 300,
    x: { label: t("eco.tilePc"), fmt: (v) => money(v), log: true },
    y: { label: t("eco.colGrowth"), fmt: (v) => fmtShort("signed", v) },
    size: { label: t("eco.population"), fmt: count3, max: 15, min: 2 },
    refY: [{ v: n.growth ?? 0, label: t("eco.refTr", { v: signedPct(n.growth) }) }],
    onHover: (p) => { link.hover(p ? rowsHighlight(iller, [p.row]) : null); bubbles.setHot(p ? p.key : null); table.setHot(p ? p.key : null, false); },
    onClick: (p) => iller.focus(p.row),
    onBrush: (set) => {
      const sel = set ? rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(iller, sel, { dim: true }) : specHighlight(), { frame: sel.length > 1 });
      bubbles.setSelected(set);
      brushInfo.innerHTML = sel.length ? brushSummary(sel) : "";
    },
  });
  scBody.appendChild(legendEl);
  const brushInfo = document.createElement("div");
  brushInfo.className = "adv-brushinfo";
  scBody.appendChild(brushInfo);
  function brushSummary(sel) {
    const pop = sel.reduce((a, r) => a + (r.v.population || 0), 0);
    const gdp = sel.reduce((a, r) => a + (r.v.gdp || 0), 0);
    return `${t("eco.brush", { n: `<b>${sel.length}</b>`, pop: count3(pop), gdp: money(gdp), share: pct(gdp / n.gdp) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(t("adv.clear"))}</button>`;
  }
  brushInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { scatter.setSelected(null); link.base(specHighlight()); bubbles.setSelected(null); brushInfo.innerHTML = ""; } });

  function drawScatter() {
    const cv = (r) => (colorBy === "lq" ? lq(r) : colorBy === "none" ? null : r.v[colorBy]);
    let color = null, legend = "";
    if (colorBy !== "none") {
      const dom = robustDomain(rows.map(cv), 0.03, colorBy === "lq") || [0, 1];
      const spec = colorBy === "lq" ? { type: "seq", domain: [Math.max(0.2, dom[0]), Math.max(1.5, dom[1])], log: true, ramp: RAMPS.seq } : { type: "seq", domain: dom, ramp: RAMPS.gold };
      const cs = colorScale(spec);
      color = (c) => cs(c);
      const f = colorBy === "lq" ? (v) => fmtValue("lq", v) : (v) => fmtValue("years", v);
      legend = rampLegend({ ramp: spec.ramp, domain: spec.domain, fmt: f, log: spec.log, label: colorBy === "lq" ? t("eco.lqIn", { sector: nation.industries[industry] }) : t("eco.colourAge") });
    }
    const labels = [...rows].sort((a, b) => (b.v.population || 0) - (a.v.population || 0)).slice(0, 8).map((r) => r.key);
    scatter.update({
      points: rows.filter((r) => fin(r.v.gdp_pc) && fin(r.v.growth)).map((r) => ({ key: r.key, x: r.v.gdp_pc, y: r.v.growth, s: r.v.population, c: cv(r), label: r.name, row: r })),
      color, labels, colorLabel: colorBy === "none" ? null : colorBy === "lq" ? t("eco.colLq") : t("eco.colourAge"),
      colorFmt: colorBy === "lq" ? (v) => fmtValue("lq", v) : (v) => fmtValue("years", v),
    });
    legendEl.innerHTML = legend;
  }

  let specTop = [];
  const specHighlight = () => (specTop.length ? rowsHighlight(iller, specTop, { ringMax: 10 }) : null);
  function setIndustry(k) {
    industry = k;
    indSel.set(k);
    const list = rows.filter((r) => fin(lq(r))).sort((a, b) => lq(b) - lq(a));
    specTop = list.slice(0, 10);
    specTable.setColumns(specCols(Math.max(1, ...list.slice(0, 40).map((r) => lq(r)))), { key: "lq", dir: "desc" });
    specTable.setRows(list);
    specInfo.innerHTML = t("eco.specInfo", { share: `<b>${pct(ratio(n.jobs?.[k], n.employed))}</b>`, n: count3(n.jobs?.[k]), sector: esc(String(nation.industries[k] || k).toLocaleLowerCase("tr")) });
    if (!scatter.selected) link.base(specHighlight());
    indBars.setSelected(JOBS_TO_GDP[k] || null);
    drawScatter();
  }
  setIndustry(industry);

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["tuik_il_gsyh", "sgk_yillik", "tuik_adnks_yas"], [
    esc(t("eco.cavWhere")),
    esc(t("eco.cavYears", { gdp: nation.gdp_vintage || "TÜİK", pop: nation.vintage || "TÜİK" })),
    esc(t("eco.cavSgk")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? iller.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      specTable.setHot(r ? r.key : null);
      table.setHot(r ? r.key : null, false);
    },
    onEscape() {
      if (scatter.selected) { scatter.setSelected(null); link.base(specHighlight()); bubbles.setSelected(null); brushInfo.innerHTML = ""; return true; }
      return false;
    },
  };
}
