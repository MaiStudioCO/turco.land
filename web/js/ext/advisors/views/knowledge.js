// Bilim ve eğitim advisor: higher education (TÜİK), universities and their students (YÖK), and the Bilim yield (SGK).
import { esc, ratio } from "../core/util.js";
import { pct, int, count3 } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, mapPicker, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { scienceLens } from "../core/lenses.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("kn.sec.degrees"), t("kn.sec.universities"), t("kn.sec.students"), t("kn.sec.science")];

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const nation = app.data.nation;
  const iller = data.levels.states;
  const raw = app.data.states || [];
  const [cz, won] = await Promise.all([app.loadData("citizens").catch(() => null), app.loadData("wonders").catch(() => null)]);
  const sci = nation.yields?.find((y) => y.key === "science");
  const trSci = ratio(n.yields?.science, n.employed);
  const uniOf = (r) => raw[r.ref]?.universities || null;
  const uniTot = raw.reduce((a, s) => ({ count: a.count + (s.universities?.count || 0), students: a.students + (s.universities?.students || 0), all: a.all + (s.universities?.all_students || 0) }), { count: 0, students: 0, all: 0 });
  const edu = cz?.national?.education;

  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("kn.tileDegree"), value: pct(edu?.university_plus), sub: t("kn.tileDegreeSub") },
    { label: t("kn.tileUnis"), value: int(uniTot.count), sub: t("kn.tileUnisSub") },
    { label: t("kn.tileStudents"), value: count3(uniTot.students), sub: t("kn.tileStudentsSub", { all: count3(uniTot.all) }) },
  ]));

  // --- the map --------------------------------------------------------------------------------------------------
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: "university",
    options: [
      { value: "university", label: t("kn.lensDegree"), lens: () => "university" },
      { value: "science", label: t("kn.lensScience"), lens: () => scienceLens(data) },
      { value: "terrain", label: t("pop.lensTerrain"), lens: () => null },
    ],
  });

  // --- higher education by il -----------------------------------------------------------------------------------
  const dBody = section(el, { title: SECTIONS[0], note: t("kn.degreeNote") });
  const degree = (r) => r.v.cz_degree ?? cz?.cities?.[r.key]?.education?.university_plus ?? null;
  const hiD = topBy(iller.rows, degree, { n: 8 });
  const loD = topBy(iller.rows, degree, { n: 8, asc: true });
  const dMax = Math.max(...hiD.map((x) => x.v));
  const dOpts = { max: dMax, onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null), onClick: (r) => iller.focus(r.row) };
  for (const [head, list] of [[t("kn.mostDegrees"), hiD], [t("kn.fewestDegrees"), loD]]) {
    dBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(head)}</h4>`);
    barList(dBody, { ...dOpts, rows: list.map((x) => ({ key: x.r.key, label: x.r.name, value: x.v, text: pct(x.v), row: x.r })), ariaLabel: head });
  }

  // --- the largest universities (the ones on the map, wonders.json) ---------------------------------------------
  const unis = (won?.wonders || []).filter((w) => w.kind === "university").sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99));
  if (unis.length) {
    const uBody = section(el, { title: SECTIONS[1], note: t("kn.unisNote", { n: unis.length }) });
    const byPlate = new Map(iller.rows.map((r) => [r.key, r]));
    const uRows = unis.map((u) => ({ key: u.id, name: u.name, sub: byPlate.get(u.state)?.name || "", u, il: byPlate.get(u.state) || null }));
    createTable(uBody, {
      caption: SECTIONS[1], rank: true, maxHeight: 300, rows: uRows,
      columns: [
        { key: "name", label: t("kn.colUni"), align: "l", width: "minmax(0,1.8fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "type", label: t("kn.colType"), align: "l", value: (r) => r.u.metrics?.type || "", text: (r) => r.u.metrics?.type || "–" },
        { key: "students", label: t("kn.colStudents"), value: (r) => r.u.metrics?.students, text: (r) => count3(r.u.metrics?.students) },
        { key: "all", label: t("kn.colAll"), value: (r) => r.u.metrics?.all_students, text: (r) => count3(r.u.metrics?.all_students) },
      ],
      sort: { key: "students", dir: "desc" },
      onHover: (r) => link.hover(r ? (Number.isInteger(r.u.cell) ? { cells: new Set([r.u.cell]), color: "#fff3c4" } : r.il ? rowsHighlight(iller, [r.il]) : null) : null),
      onClick: (r) => (r.il ? iller.focus(r.il) : null),
    });
  }

  // --- il with most students ------------------------------------------------------------------------------------
  const stBody = section(el, { title: SECTIONS[2], note: t("kn.studentsNote") });
  let sMode = "abs";
  const stHost = document.createElement("div");
  segmented(stBody, { label: t("adv.rankBy"), value: sMode, options: [{ value: "abs", label: t("kn.rankAbs") }, { value: "share", label: t("kn.rankShare") }], onChange: (v) => { sMode = v; drawStudents(); } });
  stBody.appendChild(stHost);
  function drawStudents() {
    stHost.innerHTML = "";
    const val = sMode === "abs" ? (r) => uniOf(r)?.students ?? null : (r) => ratio(uniOf(r)?.students, r.v.population);
    const list = topBy(iller.rows, val, { n: 10 });
    barList(stHost, {
      rank: true, ariaLabel: SECTIONS[2],
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: t("kn.nUnis", { n: int(uniOf(x.r)?.count || 0) }), value: x.v, text: sMode === "abs" ? count3(x.v) : pct(x.v, 1), color: "#4a7bd0", row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null),
      onClick: (r) => iller.focus(r.row),
    });
  }
  drawStudents();

  // --- the Bilim yield (SGK) ------------------------------------------------------------------------------------
  const sBody = section(el, { title: SECTIONS[3], note: esc(sci?.description || "") });
  let mode = "share";
  const sHost = document.createElement("div");
  segmented(sBody, { label: t("adv.rankBy"), value: mode, options: [{ value: "share", label: t("eco.colShare") }, { value: "abs", label: t("kn.rankWorkers") }], onChange: (v) => { mode = v; drawSci(); } });
  const sMap = document.createElement("button");
  sMap.type = "button";
  sMap.className = "adv-mini";
  sMap.textContent = t("kn.scienceMap");
  sMap.addEventListener("click", () => picker.set("science"));
  sBody.querySelector(".adv-seg")?.after(sMap);
  sBody.appendChild(sHost);
  const share = (r) => ratio(r.v.y_science, r.v.employed);
  function drawSci() {
    sHost.innerHTML = "";
    const list = mode === "abs" ? topBy(iller.rows, (r) => r.v.y_science, { n: 12 }) : topBy(iller.rows, share, { n: 12 });
    barList(sHost, {
      rank: true, ariaLabel: SECTIONS[3],
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: mode === "abs" ? pct(share(x.r)) : t("kn.vsTr", { k: `×${(share(x.r) / trSci).toFixed(2).replace(".", ",")}` }), value: x.v, text: mode === "abs" ? count3(x.v) : pct(x.v), color: sci?.color, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null),
      onClick: (r) => iller.focus(r.row),
    });
  }
  drawSci();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["tuik_egitim", "yok_ogrenci", "sgk_yillik"], [
    esc(t("kn.cavDegree")),
    esc(t("kn.cavStudents")),
    esc(t("kn.cavScience")),
  ]));

  return {};
}
