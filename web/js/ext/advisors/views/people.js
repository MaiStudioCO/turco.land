// Nüfus advisor: population, growth (il and ilçe), density, age, net migration and registration in another il.
import { esc, fin, colorScale, RAMPS } from "../core/util.js";
import { pct, int, signedPct, count3, fmtShort, fmtValue } from "../core/fmt.js";
import { barList, histogram } from "../core/charts.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { growthLens } from "../core/lenses.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("pop.sec.growth"), t("pop.sec.density"), t("pop.sec.age"), t("pop.sec.migration"), t("pop.sec.registered")];

const ILCE_MIN = 20000; // one-year growth of a few thousand people swings wildly

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states: iller, counties: ilceler } = data.levels;
  const yrs = n.growth_years || [];
  const cz = await app.loadData("citizens").catch(() => null);
  const czOf = (r) => cz?.cities?.[r.key] || null; // an il merkezi's id is its plate, with il-wide figures

  // --- headline -------------------------------------------------------------------------------------------------
  const span = yrs.length === 2 ? yrs[1] - yrs[0] : 0;
  const annual = fin(n.growth) && span > 0 ? (1 + n.growth) ** (1 / span) - 1 : null;
  const ages = iller.rows.map((r) => r.v.median_age).filter(fin);
  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("pop.tilePop", { year: yrs[1] || "" }), value: count3(n.population), sub: data.vintage },
    { label: t("pop.tileAnnual"), value: signedPct(annual, 2), sub: t("pop.tileAnnualSub", { yrs: yrs.join("–") }) },
    { label: t("pop.tileAge"), value: ages.length ? `${fmtValue("float", Math.min(...ages))}–${fmtValue("years", Math.max(...ages))}` : "–", sub: t("pop.tileAgeSub") },
  ]));

  // --- the map: growth by default, so the map tells the same story as the first chart ---------------------------
  let gLevel = "states";
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const lensOpt = (value, label, id) => ({ value, label, lens: () => id });
  const picker = mapPicker(ctx, mapRow, {
    value: "growth",
    options: [
      { value: "growth", label: t("pop.lensGrowth"), lens: () => (gLevel === "states" ? growthLens(data, "states") : "growth") },
      lensOpt("density", t("pop.lensDensity"), "density"), lensOpt("age", t("pop.lensAge"), "age"),
      lensOpt("migration", t("pop.lensMigration"), "migration"), lensOpt("born_elsewhere", t("pop.lensRegistered"), "born_elsewhere"),
      { value: "terrain", label: t("pop.lensTerrain"), lens: () => null },
    ],
  });

  // --- growth ---------------------------------------------------------------------------------------------------
  const gBody = section(el, { title: SECTIONS[0], note: t("pop.growthNote", { yrs: yrs.join("–"), min: int(ILCE_MIN) }) });
  const gHost = document.createElement("div");
  segmented(gBody, {
    label: t("pop.areas"), value: gLevel,
    options: [{ value: "states", label: iller.label }, ...(ilceler ? [{ value: "counties", label: ilceler.label }] : [])],
    onChange: (v) => { gLevel = v; drawGrowth(); if (picker.value === "growth") picker.refresh(); },
  });
  gBody.appendChild(gHost);
  function drawGrowth() {
    gHost.innerHTML = "";
    const lv = gLevel === "states" ? iller : ilceler;
    const min = gLevel === "states" ? 0 : ILCE_MIN;
    const fast = topBy(lv.rows, (r) => r.v.growth, { n: 8, min });
    const slow = topBy(lv.rows, (r) => r.v.growth, { n: 8, min, asc: true });
    const max = Math.max(...[...fast, ...slow].map((x) => Math.abs(x.v)));
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: gLevel === "states" ? "" : x.r.sub, value: x.v, text: signedPct(x.v), tone: x.v >= 0 ? "good" : "bad", row: x.r }));
    const opts = { diverging: true, max, onHover: (r) => link.hover(r ? rowsHighlight(lv, [r.row]) : null), onClick: (r) => lv.focus(r.row) };
    gHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(t("pop.fastest"))}</h4>`);
    barList(gHost, { ...opts, rows: mk(fast), ariaLabel: t("pop.fastest") });
    const shrinking = slow.every((x) => x.v < 0) ? t("pop.shrinking") : t("pop.slowest");
    gHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(shrinking)}</h4>`);
    barList(gHost, { ...opts, rows: mk(slow), ariaLabel: shrinking });
    if (gLevel === "counties") gHost.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(t("pop.ilceYear"))}</p>`);
  }
  drawGrowth();

  // --- density (ilçeler) ----------------------------------------------------------------------------------------
  let hist = null, pinnedBin = null;
  const binInfo = document.createElement("div");
  binInfo.className = "adv-brushinfo";
  if (ilceler) {
    const dBody = section(el, { title: SECTIONS[1], note: t("pop.densityNote") });
    const dCtl = document.createElement("div");
    dCtl.className = "adv-row";
    dBody.appendChild(dCtl);
    let weighted = false;
    segmented(dCtl, { label: t("pop.count"), value: "ilce", options: [{ value: "ilce", label: ilceler.label }, { value: "people", label: t("pop.people") }], onChange: (v) => { weighted = v === "people"; drawHist(); } });
    const dLens = document.createElement("button");
    dLens.type = "button";
    dLens.className = "adv-mini";
    dLens.textContent = t("pop.densityLens");
    dLens.addEventListener("click", () => picker.set("density"));
    dCtl.appendChild(dLens);
    const histHost = document.createElement("div");
    dBody.append(histHost, binInfo);
    const avg = ilceler.rows.reduce((a, r) => a + (r.v.population || 0), 0) / ilceler.rows.reduce((a, r) => a + (r.v.land_km2 || 0), 0);
    const byKey = ilceler.byKey;
    const drawHist = () => {
      histHost.innerHTML = "";
      hist = histogram(histHost, {
        values: ilceler.rows.map((r) => ({ key: r.key, v: r.v.density, w: r.v.population })), log: true, bins: 30, domain: [1, 50000], weighted, height: 130,
        fmt: (v) => fmtShort("float", v), unitLabel: t("pop.ilceUnit"), weightFmt: (w) => t("pop.nPeople", { n: count3(w) }),
        label: t("pop.histLabel"),
        colorOf: (_, pos) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.heat })(pos),
        markers: [{ v: avg, label: t("pop.trAverage") }],
        onHover: (bin) => link.hover(bin ? rowsHighlight(ilceler, bin.keys.map((k) => byKey.get(k)), { dim: true }) : null),
        onClick: (bin) => {
          pinnedBin = pinnedBin === bin.i ? null : bin.i;
          const rows = pinnedBin != null ? bin.keys.map((k) => byKey.get(k)) : [];
          link.base(rows.length ? rowsHighlight(ilceler, rows, { dim: true }) : null, { frame: rows.length > 1 });
          binInfo.innerHTML = rows.length ? `${t("pop.binInfo", { n: `<b>${int(rows.length)}</b>`, a: fmtShort("float", bin.x0), b: fmtShort("float", bin.x1), pop: count3(rows.reduce((a, r) => a + (r.v.population || 0), 0)) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(t("adv.clear"))}</button>` : "";
        },
      });
    };
    binInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { pinnedBin = null; link.base(null); binInfo.innerHTML = ""; } });
    drawHist();
  }

  // --- age, migration, registration: il rankings ---------------------------------------------------------------
  const ranking = (parent, { value, text, sub, n: k = 8, diverging = false, headHigh, headLow, color }) => {
    const hi = topBy(iller.rows, value, { n: k });
    const lo = topBy(iller.rows, value, { n: k, asc: true });
    const max = diverging ? Math.max(...[...hi, ...lo].map((x) => Math.abs(x.v))) : undefined;
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: sub ? sub(x.r) : "", value: x.v, text: text(x.v), tone: diverging ? (x.v >= 0 ? "good" : "bad") : undefined, color, row: x.r }));
    const opts = { diverging, max, onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null), onClick: (r) => iller.focus(r.row) };
    for (const [head, list] of [[headHigh, hi], [headLow, lo]]) {
      parent.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(head)}</h4>`);
      barList(parent, { ...opts, rows: mk(list), ariaLabel: head });
    }
  };
  const lensBtn = (parent, id, label) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "adv-mini";
    b.textContent = label;
    b.addEventListener("click", () => picker.set(id));
    const row = document.createElement("div");
    row.className = "adv-row";
    row.appendChild(b);
    parent.appendChild(row);
  };

  const aBody = section(el, { title: SECTIONS[2], note: t("pop.ageNote") });
  lensBtn(aBody, "age", t("pop.ageLens"));
  const ageSub = (r) => {
    const s = czOf(r)?.age?.shares;
    return s ? t("pop.ageSub", { child: pct(s.child, 0), elder: pct(s.elder, 0) }) : "";
  };
  ranking(aBody, { value: (r) => r.v.median_age, text: (v) => fmtValue("years", v), sub: ageSub, headHigh: t("pop.oldest"), headLow: t("pop.youngest") });

  const mBody = section(el, { title: SECTIONS[3], note: t("pop.migrationNote") });
  lensBtn(mBody, "migration", t("pop.migrationLens"));
  ranking(mBody, { value: (r) => r.v.net_migration_rate, text: (v) => fmtValue("permille", v), diverging: true, headHigh: t("pop.gaining"), headLow: t("pop.losing") });

  if (cz) {
    const rBody = section(el, { title: SECTIONS[4], note: t("pop.registeredNote") });
    lensBtn(rBody, "born_elsewhere", t("pop.registeredLens"));
    const share = (r) => czOf(r)?.nativity?.shares?.other_province ?? null;
    const natTr = cz.national?.nativity?.shares?.other_province;
    if (fin(natTr)) rBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${t("pop.registeredTr", { share: `<b>${pct(natTr, 0)}</b>` })}</p>`);
    ranking(rBody, { value: share, text: (v) => pct(v, 0), headHigh: t("pop.mostRegistered"), headLow: t("pop.leastRegistered"), color: "#8a7fd0" });
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["tuik_adnks_yas", "tuik_adnks_ilce", "tuik_nip", "tuik_kayitli_il"], [
    esc(t("pop.cavGrowth", { yrs: yrs.join("–") })),
    esc(t("pop.cavMedian")),
    esc(t("pop.cavRegistered")),
    ...(data.countiesOffMap ? [esc(t("ex.cavOffMap", { n: int(data.countiesOffMap) }))] : []),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 && ilceler ? ilceler.rowAtCell(h.cell) : null;
      hist?.setHot(r ? hist.binOf(r.v.density)?.i ?? null : null);
    },
    onEscape() {
      if (pinnedBin != null) { pinnedBin = null; link.base(null); binInfo.innerHTML = ""; return true; }
      return false;
    },
  };
}
