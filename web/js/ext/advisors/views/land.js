// Coğrafya advisor: national land cover, relief, each il's make-up and who works the land.
// Everything comes from world.json and states.json: no hand-placed lakes, mountains or labels.
import { esc, fin, ratio } from "../core/util.js";
import { pct, int, count3 } from "../core/fmt.js";
import { shareBar, barList, donut, smallMultiples } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { LAND_KEYS, LAND_LABEL, LAND_COLOR, rowsHighlight } from "../core/data.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("land.sec.cover"), t("land.sec.relief"), t("land.sec.iller"), t("land.sec.food")];

const LENS_OF = { forest: "forest", crop: "farmland", developed: "developed" };
const RELIEF_COLOR = ["#a9b35a", "#c9a46a", "#9a7b5c", "#e8e4dc"];

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const w = app.w;
  const P = w.raw.pct;
  const owner = w.raw.owner;
  const { states: iller } = data.levels;
  if (!P) {
    el.innerHTML = `<p class="adv-empty pad">${esc(t("land.noCover"))}</p>`;
    return {};
  }

  // --- national shares and dominant cover per hex ---------------------------------------------------------------
  const sums = Object.fromEntries(LAND_KEYS.map((k) => [k, 0]));
  const dominant = new Map(LAND_KEYS.map((k) => [k, []]));
  let cells = 0;
  for (let i = 0; i < w.grid.size; i++) {
    if (!(owner[i] >= 0)) continue;
    let tot = 0, best = null, bv = 0;
    for (const k of LAND_KEYS) {
      const v = P[k]?.[i] || 0;
      tot += v;
      if (v > bv) { bv = v; best = k; }
    }
    if (tot <= 0) continue; // no land-cover samples
    cells++;
    for (const k of LAND_KEYS) sums[k] += P[k]?.[i] || 0;
    dominant.get(best).push(i);
  }
  const share = Object.fromEntries(LAND_KEYS.map((k) => [k, cells ? sums[k] / (cells * 100) : 0]));
  const other = Math.max(0, 1 - LAND_KEYS.reduce((a, k) => a + share[k], 0));

  el.insertAdjacentHTML("beforeend", tiles([
    { label: LAND_LABEL.forest, value: pct(share.forest, 0), sub: t("land.ofLand"), color: LAND_COLOR.forest },
    { label: LAND_LABEL.crop, value: pct(share.crop, 0), sub: t("land.ofLand"), color: LAND_COLOR.crop },
    { label: LAND_LABEL.developed, value: pct(share.developed, 1), sub: t("land.ofLand"), color: LAND_COLOR.developed },
  ]));

  // --- composition ----------------------------------------------------------------------------------------------
  const cBody = section(el, { title: SECTIONS[0], kicker: "Türkiye", note: t("land.coverNote") });
  let pinned = null;
  const parts = [...LAND_KEYS.map((k) => ({ key: k, label: LAND_LABEL[k], value: share[k], color: LAND_COLOR[k], text: pct(share[k]) })), { key: "other", label: t("land.other"), value: other, color: "#6c6358", text: pct(other) }].sort((a, b) => (a.key === "other") - (b.key === "other") || b.value - a.value);
  const domHighlight = (k, dim = true) => (dominant.has(k) ? { cells: new Set(dominant.get(k)), dimOthers: dim, color: LAND_COLOR[k] } : null);
  const sb = shareBar(cBody, {
    parts,
    onHover: (p) => link.hover(p && p.key !== "other" ? { ...domHighlight(p.key), color: "#fff3c4" } : null),
    onClick: (p) => pin(p.key === "other" || pinned === p.key ? null : p.key),
  });
  const pinInfo = document.createElement("div");
  pinInfo.className = "adv-brushinfo";
  cBody.appendChild(pinInfo);
  const lensRow = document.createElement("div");
  lensRow.className = "adv-row";
  for (const id of ["forest", "farmland", "developed"]) {
    const b = lensButton(app, id);
    if (b) lensRow.appendChild(b);
  }
  cBody.appendChild(lensRow);
  function pin(k) {
    pinned = k;
    sb.setSelected(k);
    link.base(k ? domHighlight(k) : null, { frame: true });
    if (!k) { pinInfo.innerHTML = ""; return; }
    const n = dominant.get(k).length;
    const lens = LENS_OF[k] && app.lensById.get(LENS_OF[k]);
    pinInfo.innerHTML = `${t("land.pinInfo", { label: `<b>${esc(LAND_LABEL[k])}</b>`, n: `<b>${int(n)}</b>`, hexShare: pct(n / cells, 0), share: pct(share[k]) })}
      ${lens ? `<button type="button" class="adv-mini" data-lens="${lens.id}">${esc(t("adv.lensShow", { name: lens.name }))}</button>` : ""}${frameBtn()}<button type="button" class="adv-mini" data-clear>${esc(t("adv.clear"))}</button>`;
  }
  pinInfo.addEventListener("click", (e) => {
    if (e.target.closest("[data-clear]")) pin(null);
    const l = e.target.closest("[data-lens]")?.dataset.lens;
    if (l) app.setLens(l);
  });

  // --- relief (world.json relief classes over land hexes) -------------------------------------------------------
  const relief = w.relief || [];
  const classes = w.tables?.relief || [];
  const rCount = new Map(classes.map((c) => [c.id, []]));
  let landHexes = 0;
  for (let i = 0; i < w.grid.size; i++) {
    if (!(owner[i] >= 0)) continue;
    landHexes++;
    rCount.get(relief[i])?.push(i);
  }
  let rPinned = null, rb = null;
  if (classes.length && landHexes) {
    const rBody = section(el, { title: SECTIONS[1], note: t("land.reliefNote") });
    const rParts = classes.map((c, k) => ({ key: String(c.id), label: c.name, value: rCount.get(c.id).length / landHexes, color: RELIEF_COLOR[k % RELIEF_COLOR.length], text: pct(rCount.get(c.id).length / landHexes, 0), title: c.rule }));
    const rHi = (key) => ({ cells: new Set(rCount.get(+key) || []), dimOthers: true, color: "#fff3c4" });
    rb = shareBar(rBody, {
      parts: rParts,
      onHover: (p) => link.hover(p ? rHi(p.key) : null),
      onClick: (p) => { rPinned = rPinned === p.key ? null : p.key; rb.setSelected(rPinned); link.base(rPinned ? rHi(rPinned) : null, { frame: true }); },
    });
    rBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${classes.map((c) => `<b>${esc(c.name)}</b>: ${esc(c.rule || "")}`).join("<br>")}</p>`);
  }

  // --- per il ---------------------------------------------------------------------------------------------------
  const stRows = iller.rows.filter((r) => LAND_KEYS.some((k) => fin(r.v[`land_${k}`])));
  const leader = (k) => topBy(stRows, (r) => r.v[`land_${k}`], { n: 1 })[0];
  const fLead = leader("forest"), cLead = leader("crop");
  const sBody = section(el, {
    title: SECTIONS[2],
    note: `${t("land.illerNote")} ${fLead && cLead ? t("land.leaders", { forest: esc(fLead.r.name), fv: pct(fLead.v, 0), crop: esc(cLead.r.name), cv: pct(cLead.v, 0) }) : ""}`,
  });
  const comp = (r) => `<span class="adv-minibar">${LAND_KEYS.map((k) => {
    const v = r.v[`land_${k}`];
    return fin(v) && v > 0 ? `<i style="width:${(v * 100).toFixed(2)}%;background:${LAND_COLOR[k]}" title="${esc(`${LAND_LABEL[k]} ${pct(v)}`)}"></i>` : "";
  }).join("")}</span>`;
  const domOf = (r) => LAND_KEYS.reduce((b, k) => ((r.v[`land_${k}`] ?? -1) > (r.v[`land_${b}`] ?? -1) ? k : b), LAND_KEYS[0]);
  let sortKey = "forest";
  const colsFor = (k) => [
    { key: "name", label: t("adv.colIl"), align: "l", width: "minmax(0,1.1fr)", value: (r) => r.name, text: (r) => r.name },
    { key: "comp", label: t("land.colLand"), align: "l", width: "minmax(0,1.6fr)", value: (r) => r.v[`land_${k}`], html: comp, title: t("adv.sortBy", { label: LAND_LABEL[k] }) },
    { key: "share", label: LAND_LABEL[k], value: (r) => r.v[`land_${k}`], html: (r) => `<span class="dot" style="background:${LAND_COLOR[k]}"></span>${pct(r.v[`land_${k}`], 0)}` },
    { key: "dom", label: t("land.colLargest"), align: "l", width: "minmax(0,.9fr)", value: (r) => LAND_LABEL[domOf(r)], text: (r) => LAND_LABEL[domOf(r)] },
  ];
  const sortSeg = document.createElement("div");
  sortSeg.className = "adv-row";
  sBody.appendChild(sortSeg);
  segmented(sortSeg, {
    label: t("adv.rankBy"), value: sortKey,
    options: LAND_KEYS.map((k) => ({ value: k, label: LAND_LABEL[k] })),
    onChange: (k) => { sortKey = k; table.setColumns(colsFor(k), { key: "share", dir: "desc" }); drawShape(); },
  });
  let shape = "table";
  segmented(sortSeg, { label: t("land.showAs"), value: shape, options: [{ value: "table", label: t("ex.table") }, { value: "grid", label: t("land.grid") }], onChange: (v) => { shape = v; drawShape(); } });
  const tableHost = document.createElement("div");
  const gridHost = document.createElement("div");
  sBody.append(tableHost, gridHost);
  const table = createTable(tableHost, {
    caption: t("land.tableCaption"), rank: true, maxHeight: 320, rows: stRows, columns: colsFor(sortKey), sort: { key: "share", dir: "desc" },
    search: t("adv.searchIl"),
    onHover: (r) => link.hover(r ? rowsHighlight(iller, [r]) : null),
    onClick: (r) => iller.focus(r),
  });
  // Small multiples: one donut per il, sorted by the chosen cover.
  let grid = null;
  function drawShape() {
    tableHost.hidden = shape !== "table";
    gridHost.hidden = shape !== "grid";
    if (shape !== "grid") return;
    gridHost.innerHTML = "";
    const sorted = [...stRows].sort((a, b) => (b.v[`land_${sortKey}`] ?? -1) - (a.v[`land_${sortKey}`] ?? -1));
    grid = smallMultiples(gridHost, {
      min: 92,
      items: sorted.map((r) => ({ key: r.key, label: r.name, sub: pct(r.v[`land_${sortKey}`], 0), row: r })),
      render: (cell, it) => donut(cell, {
        interactive: false, size: 62, thickness: 12,
        parts: LAND_KEYS.map((k) => ({ key: k, label: LAND_LABEL[k], value: it.row.v[`land_${k}`], color: LAND_COLOR[k] })),
        center: { big: pct(it.row.v[`land_${sortKey}`], 0), small: "" },
        ariaLabel: `${it.row.name}: ${LAND_KEYS.map((k) => `${LAND_LABEL[k]} ${pct(it.row.v[`land_${k}`], 0)}`).join(", ")}`,
      }),
      onHover: (it) => link.hover(it ? rowsHighlight(iller, [it.row]) : null),
      onClick: (it) => iller.focus(it.row),
    });
  }
  drawShape();

  // --- who works the land (SGK tarım, il) -----------------------------------------------------------------------
  const food = app.data.nation.yields?.find((y) => y.key === "food");
  const fBody = section(el, { title: SECTIONS[3], note: `${esc(food?.description || "")} ${esc(t("land.foodRank"))}` });
  const list = topBy(iller.rows, (r) => ratio(r.v.y_food, r.v.employed), { n: 10 });
  barList(fBody, {
    rank: true, ariaLabel: SECTIONS[3],
    rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: t("land.nWorkers", { n: count3(x.r.v.y_food) }), value: x.v, text: pct(x.v), color: food?.color, row: x.r })),
    onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null),
    onClick: (r) => iller.focus(r.row),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["worldcover", "etopo", "sgk_yillik"], [
    esc(t("land.cavCover")),
    esc(t("land.cavRelief")),
    esc(t("land.cavFood")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? iller.rowAtCell(h.cell) : null;
      table.setHot(r ? r.key : null);
      if (shape === "grid") grid?.setHot(r ? r.key : null);
      if (h.cell >= 0 && owner[h.cell] >= 0) {
        let best = null, bv = 0;
        for (const k of LAND_KEYS) { const v = P[k]?.[h.cell] || 0; if (v > bv) { bv = v; best = k; } }
        sb.setHot(best);
      } else sb.setHot(null);
    },
    onEscape() {
      if (pinned) { pin(null); return true; }
      if (rPinned) { rPinned = null; rb?.setSelected(null); link.base(null); return true; }
      return false;
    },
  };
}
