// Refah advisor: kişi başına GSYH, kayıtlı çalışma and household size by il. Income, poverty, rent and home values
// are not published by il in our sources, so they are not shown (the caveat says so).
import { esc, fin, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, pct, int, count3, fmtShort, fmtValue } from "../core/fmt.js";
import { barList, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, mapPicker, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("ref.sec.scatter"), t("ref.sec.table"), t("ref.sec.household")];

export function mount(ctx) {
  const { data, el, link } = ctx;
  const n = data.nat;
  const iller = data.levels.states;
  const rows = iller.rows;
  const hi = topBy(rows, (r) => r.v.gdp_pc, { n: 1 })[0];
  const lo = topBy(rows, (r) => r.v.gdp_pc, { n: 1, asc: true })[0];

  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("eco.tilePc"), value: money(data.natGdpPc), sub: t("ref.tileTr", { year: n.gdp_year || "" }) },
    { label: t("ref.tileRange"), value: hi && lo ? `${money(lo.v)} – ${money(hi.v)}` : "–", sub: hi && lo ? `${lo.r.name} · ${hi.r.name}` : "" },
    { label: t("ref.tileEmp"), value: pct(n.employed / n.population), sub: t("ref.tileEmpSub") },
  ]));

  // --- the map --------------------------------------------------------------------------------------------------
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  mapPicker(ctx, mapRow, {
    value: "gdp_pc",
    options: [
      { value: "gdp_pc", label: t("eco.tilePc"), lens: () => "gdp_pc" },
      { value: "household", label: t("ref.household"), lens: () => "household" },
      { value: "terrain", label: t("pop.lensTerrain"), lens: () => null },
    ],
  });

  // --- kişi başına GSYH vs kayıtlı çalışma ----------------------------------------------------------------------
  const sBody = section(el, { title: SECTIONS[0], note: t("ref.scatterNote") });
  const hhDom = robustDomain(rows.map((r) => r.v.household_size), 0.02) || [2.5, 5];
  const hhColor = colorScale({ type: "seq", domain: hhDom, ramp: RAMPS.seq });
  const scatter = createScatter(sBody, {
    height: 300,
    points: rows.filter((r) => fin(r.v.gdp_pc) && fin(r.v.emp_rate)).map((r) => ({ key: r.key, x: r.v.gdp_pc, y: r.v.emp_rate, s: r.v.population, c: r.v.household_size, label: r.name, row: r })),
    labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    x: { label: t("eco.tilePc"), fmt: money, log: true },
    y: { label: t("ref.empRate"), fmt: (v) => fmtShort("pct", v) },
    size: { label: t("eco.population"), fmt: count3, max: 15, min: 2 },
    color: (c) => hhColor(c), colorLabel: t("ref.household"), colorFmt: (v) => fmtValue("dec1", v),
    refY: [{ v: n.employed / n.population, label: t("eco.refTr", { v: pct(n.employed / n.population) }) }],
    onHover: (p) => { link.hover(p ? rowsHighlight(iller, [p.row]) : null); table.setHot(p ? p.key : null, false); },
    onClick: (p) => iller.focus(p.row),
    onBrush: (set) => {
      const sel = set ? rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(iller, sel, { dim: true }) : null, { frame: sel.length > 1 });
      table.setSelected(set);
      selInfo.innerHTML = sel.length ? `${t("ref.brush", { n: `<b>${int(sel.length)}</b>`, pop: count3(sel.reduce((a, r) => a + (r.v.population || 0), 0)) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(t("adv.clear"))}</button>` : "";
    },
  });
  sBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.seq, domain: hhDom, fmt: (v) => fmtValue("dec1", v), label: t("ref.householdLegend") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  sBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); table.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });

  // --- ranking table --------------------------------------------------------------------------------------------
  const tBody = section(el, { title: SECTIONS[1], note: t("ref.tableNote") });
  const pcMax = Math.max(...rows.map((r) => r.v.gdp_pc || 0));
  const table = createTable(tBody, {
    caption: SECTIONS[1], rank: true, maxHeight: 320, rows, search: t("adv.searchIl"),
    columns: [
      { key: "name", label: t("adv.colIl"), align: "l", value: (r) => r.name, text: (r) => r.name },
      { key: "gdp_pc", label: t("eco.colPc"), value: (r) => r.v.gdp_pc, text: (r) => money(r.v.gdp_pc), bar: { max: pcMax, color: "rgba(224,181,76,.35)" } },
      { key: "emp_rate", label: t("ref.colEmp"), value: (r) => r.v.emp_rate, text: (r) => pct(r.v.emp_rate) },
      { key: "household", label: t("ref.colHousehold"), value: (r) => r.v.household_size, text: (r) => fmtValue("dec1", r.v.household_size) },
    ],
    sort: { key: "gdp_pc", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(iller, [r]) : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => iller.focus(r),
  });

  // --- household size -------------------------------------------------------------------------------------------
  const hBody = section(el, { title: SECTIONS[2], note: t("ref.householdNote") });
  const big = topBy(rows, (r) => r.v.household_size, { n: 8 });
  const small = topBy(rows, (r) => r.v.household_size, { n: 8, asc: true });
  const hMax = Math.max(...big.map((x) => x.v));
  const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, value: x.v, text: t("ref.persons", { n: fmtValue("dec1", x.v) }), row: x.r }));
  const o = { max: hMax, onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null), onClick: (r) => iller.focus(r.row) };
  for (const [head, list] of [[t("ref.largest"), big], [t("ref.smallest"), small]]) {
    hBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(head)}</h4>`);
    barList(hBody, { ...o, rows: mk(list), ariaLabel: head });
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["tuik_il_gsyh", "sgk_yillik", "tuik_nip"], [
    esc(t("ref.cavMissing")),
    esc(t("ref.cavPc")),
    esc(t("ref.cavEmp")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? iller.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      table.setHot(r ? r.key : null);
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
