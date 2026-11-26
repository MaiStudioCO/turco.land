// Deprem advisor: the USGS catalogue since 1900 (M ≥ 4, epicentres on or near Türkiye's land), the M ≥ 7 earthquakes
// by name, counts by il and AFAD's last ten days (earthquakes.json). It shows where epicentres were, not hazard.
import { esc, fin, el as mk } from "../core/util.js";
import { int } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, lensButton, sourcesHtml } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { focusPoint } from "../core/frame.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("dep.sec.notable"), t("dep.sec.iller"), t("dep.sec.recent")];

const QUAKE_COLOR = "#e8774a";

/** The view's numbers from earthquakes.json: totals, the notable list newest first and one row per il with data. */
export function prepare(eq) {
  const cols = eq?.events?.columns || [];
  const mi = cols.indexOf("mag");
  const rows = eq?.events?.rows || [];
  const recent = eq?.recent || [];
  return {
    totals: {
      m5: rows.filter((r) => r[mi] >= 5).length,
      m7: rows.filter((r) => r[mi] >= 7).length,
      recent: recent.length,
      latest: recent.reduce((a, q) => (q.t > a ? q.t : a), ""),
    },
    notable: [...(eq?.notable || [])].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : b.mag - a.mag)),
    provinces: Object.entries(eq?.states || {}).map(([plate, s]) => ({ plate, ...s })),
    recent: [...recent].sort((a, b) => (a.t < b.t ? 1 : -1)),
  };
}

const MAG = (m) => (fin(m) ? `M ${m.toFixed(1).replace(".", ",")}` : "–");
const trDate = (iso) => {
  if (!iso) return "–";
  const d = new Date(`${iso.slice(0, 10)}T12:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("tr-TR", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
};
// "25 Kasım, 21:05": the AFAD list covers ten days, so the year adds nothing but width.
const shortTime = (iso) => {
  const d = iso ? new Date(`${iso.slice(0, 10)}T12:00:00Z`) : null;
  return d && !Number.isNaN(d.getTime()) ? `${d.toLocaleDateString("tr-TR", { day: "numeric", month: "long", timeZone: "UTC" })}, ${iso.slice(11, 16)}` : "–";
};
const trTime = (iso) => (iso && iso.length > 10 ? `${trDate(iso)}, ${iso.slice(11, 16)}` : trDate(iso));

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const eq = await app.loadData("earthquakes").catch(() => null);
  if (!eq) {
    el.innerHTML = `<p class="adv-empty pad">${esc(t("dep.none"))}</p>`;
    return {};
  }
  const p = prepare(eq);
  const iller = data.levels.states;
  const ilName = (plate) => iller.byKey.get(plate)?.name || plate || "";

  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("dep.tileM5"), value: int(p.totals.m5), sub: t("dep.tileSince") },
    { label: t("dep.tileM7"), value: int(p.totals.m7), sub: t("dep.tileSince") },
    { label: t("dep.tileRecent"), value: int(p.totals.recent), sub: p.totals.latest ? t("dep.tileLatest", { t: trTime(p.totals.latest) }) : t("dep.tileRecentSub") },
  ]));
  const lensRow = mk("div", "adv-row");
  const lb = lensButton(app, "earthquakes");
  if (lb) lensRow.appendChild(lb);
  el.appendChild(lensRow);

  const flyTo = (q) => {
    if (!q || !fin(q.x)) return;
    focusPoint(app, q.x, q.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3)));
  };
  const hoverQuake = (q) => link.hover(q && Number.isInteger(q.cell) ? { cells: new Set([q.cell]), color: "#fff3c4", label: q.name || MAG(q.mag) } : null);

  // --- the M ≥ 7 earthquakes ------------------------------------------------------------------------------------
  const nBody = section(el, { title: SECTIONS[0], note: esc(eq.rules?.notable || "") });
  const notable = p.notable.map((q) => ({ ...q, key: q.id }));
  const nBars = barList(nBody, {
    ariaLabel: SECTIONS[0], max: 8,
    rows: notable.map((q) => ({ key: q.key, label: q.name, sub: `${trDate(q.date)} · ${ilName(q.state)}`, value: q.mag - 6, text: MAG(q.mag), color: QUAKE_COLOR })),
    onHover: (r) => { const q = r ? notable.find((x) => x.key === r.key) : null; hoverQuake(q); bubbles.setHot(q ? q.key : null); },
    onClick: (r) => flyTo(notable.find((x) => x.key === r.key)),
  });
  const bubbles = ctx.bubbles("quakes", {
    rMax: 14, minR: 4, alpha: 0.45,
    tip: (b) => `<b>${esc(b.it.name)}</b><br>${esc(MAG(b.it.mag))} · ${esc(trDate(b.it.date))} · ${esc(ilName(b.it.state))}`,
    onHover: (b) => nBars.setHot(b ? b.key : null),
    onClick: (b) => flyTo(b.it),
  });
  bubbles.set(notable.filter((q) => fin(q.x)).map((q) => ({ key: q.key, x: q.x, y: q.y, value: 10 ** (q.mag - 7), color: QUAKE_COLOR, it: q })), { vMax: 10 ** 0.9 });

  // --- by il ----------------------------------------------------------------------------------------------------
  const pBody = section(el, { title: SECTIONS[1], note: t("dep.illerNote") });
  const pRows = p.provinces.map((r) => ({ ...r, key: r.plate, name: ilName(r.plate), il: iller.byKey.get(r.plate) || null }));
  const pTable = createTable(pBody, {
    caption: SECTIONS[1], rank: true, maxHeight: 300, rows: pRows, search: t("adv.searchIl"),
    columns: [
      { key: "name", label: t("adv.colIl"), align: "l", width: "minmax(112px,1.4fr)", value: (r) => r.name, text: (r) => r.name },
      { key: "m5", label: "M ≥ 5", value: (r) => r.m5, text: (r) => int(r.m5), bar: { max: Math.max(1, ...pRows.map((r) => r.m5 || 0)), color: "rgba(232,119,74,.35)" } },
      { key: "m6", label: "M ≥ 6", value: (r) => r.m6, text: (r) => int(r.m6) },
      { key: "m7", label: "M ≥ 7", value: (r) => r.m7, text: (r) => int(r.m7) },
      { key: "max", label: t("dep.colMax"), value: (r) => r.max, text: (r) => MAG(r.max) },
      { key: "last", label: t("dep.colLast"), value: (r) => r.last, text: (r) => (r.last || "–").slice(0, 4), tip: (r) => trDate(r.last) },
    ],
    sort: { key: "m5", dir: "desc" },
    onHover: (r) => link.hover(r?.il ? rowsHighlight(iller, [r.il]) : null),
    onClick: (r) => (r.il ? iller.focus(r.il) : null),
  });
  const none = iller.rows.length - pRows.length;
  if (none > 0) pBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(t("dep.noQuake", { n: int(none) }))}</p>`);

  // --- AFAD: the last ten days ----------------------------------------------------------------------------------
  const rBody = section(el, { title: SECTIONS[2], kicker: esc(eq.vintage?.afad || ""), note: esc(eq.rules?.recent || "") });
  const recent = p.recent.map((q, i) => ({ ...q, key: `r${i}` }));
  if (recent.length) {
    createTable(rBody, {
      caption: SECTIONS[2], maxHeight: 260, rows: recent,
      columns: [
        { key: "t", label: t("dep.colTime"), align: "l", width: "minmax(0,1.6fr)", value: (q) => q.t, text: (q) => shortTime(q.t), tip: (q) => trTime(q.t) },
        { key: "mag", label: t("dep.colMag"), value: (q) => q.mag, text: (q) => MAG(q.mag) },
        { key: "depth", label: t("dep.colDepth"), value: (q) => q.depth, text: (q) => (fin(q.depth) ? `${q.depth.toFixed(0)} km` : "–") },
        { key: "il", label: t("adv.colIl"), align: "l", value: (q) => ilName(q.state), text: (q) => ilName(q.state) || "–" },
      ],
      sort: { key: "t", dir: "desc" },
      onHover: (q) => hoverQuake(q),
      onClick: (q) => flyTo(q),
    });
  } else rBody.insertAdjacentHTML("beforeend", `<p class="adv-empty">${esc(t("dep.noRecent"))}</p>`);

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, eq.sources || ["usgs_deprem", "afad_deprem"], [
    esc(t("dep.cavHazard")),
    esc(t("dep.cavMag")),
    esc(t("dep.cavEpicentre")),
    esc(t("dep.cavForeign")),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? iller.rowAtCell(h.cell) : null;
      pTable.setHot(r ? r.key : null);
    },
  };
}
