// Kültür advisor: simge yerler by their published rules (wonders.json: UNESCO in inscription order, milli parklar by
// area, üniversiteler by örgün öğrenci), the Kültür yield and the Sanat meydanı / Eğlence ve turizm semts.
import { esc, fin, ratio, el as mk } from "../core/util.js";
import { int, pct, count3 } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { section, tiles, segmented, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { WONDER_KINDS } from "../../../render/art/sites.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("cul.sec.wonders"), t("cul.sec.yield"), t("cul.sec.semts")];

const KIND_COLOR = { natural: "#6aa84f", university: "#4a86d6", landmark: "#e0b54c" };
const RULE_TITLE = { unesco: t("cul.ruleUnesco"), national_park: t("cul.ruleParks"), university: t("cul.ruleUnis") };
const SEMTS = ["theater_square", "entertainment_complex"];

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const [won, districts] = await Promise.all([app.loadData("wonders").catch(() => null), app.loadData("districts").catch(() => null)]);
  const iller = data.levels.states;
  const nation = app.data.nation;
  const n = data.nat;
  const byPlate = new Map(iller.rows.map((r) => [r.key, r]));

  // --- headline -------------------------------------------------------------------------------------------------
  const wonders = (won?.wonders || []).map((w) => ({ ...w, key: w.id }));
  const wn = won?.national || {};
  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("cul.tileUnesco"), value: int(wn.unesco_sites ?? wonders.filter((w) => w.rule === "unesco").length), sub: t("cul.tileUnescoSub") },
    { label: t("cul.tileParks"), value: int(wn.national_parks), sub: t("cul.tileParksSub", { ha: count3(wn.national_parks_ha) }) },
    { label: t("cul.tileCulture"), value: count3(n.yields?.culture), sub: t("cul.tileCultureSub", { share: pct(ratio(n.yields?.culture, n.employed)) }) },
  ]));

  // --- simge yerler ---------------------------------------------------------------------------------------------
  let wonderBars = [];
  const bubbles = ctx.bubbles("wonders", {
    rMax: 9, minR: 9, alpha: 0.28,
    tip: (b) => `<b>${esc(b.it.name)}</b><br>${esc(RULE_TITLE[b.it.rule] || b.it.kind)} #${b.it.rank} · ${esc(metricText(b.it))}`,
    onHover: (b) => { for (const w of wonderBars) w.setHot(b ? b.key : null); },
    onClick: (b) => flyTo(b.it),
  });
  if (wonders.length) {
    const wBody = section(el, { title: SECTIONS[0], kicker: t("cul.byRule"), note: t("cul.wondersNote") });
    let kind = "all";
    const kinds = Object.keys(WONDER_KINDS).filter((k) => wonders.some((w) => w.kind === k));
    segmented(wBody, {
      label: t("cul.kind"), value: kind,
      options: [{ value: "all", label: t("cul.all") }, ...kinds.map((k) => ({ value: k, label: WONDER_KINDS[k].name }))],
      onChange: (v) => { kind = v; drawWonders(); },
    });
    const wHost = mk("div");
    wBody.appendChild(wHost);
    const drawWonders = () => {
      wHost.innerHTML = "";
      wonderBars = [];
      const vis = wonders.filter((w) => kind === "all" || w.kind === kind);
      for (const rule of won.rules || []) {
        const list = vis.filter((w) => w.rule === rule.id).sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99));
        if (!list.length) continue;
        wHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(RULE_TITLE[rule.id] || rule.id)}</h4><p class="adv-note adv-rule">${esc(rule.text)}</p>`);
        const host = mk("div");
        wHost.appendChild(host);
        // UNESCO sites are ranked by inscription year, so the bar shows no size; parks by area, universities by students.
        const val = (w) => (w.rule === "national_park" ? w.metrics?.ha : w.rule === "university" ? w.metrics?.students : null);
        wonderBars.push(barList(host, {
          rank: true, compact: true, ariaLabel: RULE_TITLE[rule.id] || rule.id,
          rows: list.map((w) => ({ key: w.key, label: w.short || w.name, full: w.name, sub: byPlate.get(w.state)?.name || "", value: val(w), text: metricText(w), color: KIND_COLOR[w.kind] })),
          onHover: (r) => {
            const w = r ? wonders.find((x) => x.key === r.key) : null;
            link.hover(w ? { cells: new Set(w.cells && w.cells.length ? w.cells : w.cell != null ? [w.cell] : []), label: w.short || w.name } : null);
            bubbles.setHot(w ? w.key : null);
          },
          onClick: (r) => flyTo(wonders.find((x) => x.key === r.key)),
        }));
      }
      bubbles.set(vis.filter((w) => fin(w.x) && fin(w.y)).map((w) => ({ key: w.key, x: w.x, y: w.y, value: 1, color: KIND_COLOR[w.kind] || "#ccc", it: w })), { vMax: 1 });
    };
    drawWonders();
    wBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(t("cul.markers"))} ${kinds.map((k) => `<i class="dot" style="background:${KIND_COLOR[k]}"></i>${esc(WONDER_KINDS[k].name)}`).join(" · ")}</p>`);
  } else el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">${esc(t("cul.noWonders"))}</p>`);
  function flyTo(w) {
    if (!w) return;
    if (w.cells && w.cells.length > 2) {
      const b = app.highlightBounds({ cells: new Set(w.cells) });
      if (b) return frameBox(app, b, { pad: 60, maxScale: 3 });
    }
    focusPoint(app, w.x, w.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- the Kültür yield (SGK) -----------------------------------------------------------------------------------
  const cult = nation.yields?.find((y) => y.key === "culture");
  const yBody = section(el, { title: SECTIONS[1], note: esc(cult?.description || "") });
  let mode = "share";
  const yHost = mk("div");
  segmented(yBody, { label: t("adv.rankBy"), value: mode, options: [{ value: "share", label: t("eco.colShare") }, { value: "abs", label: t("kn.rankWorkers") }], onChange: (v) => { mode = v; drawYield(); } });
  yBody.appendChild(yHost);
  const share = (r) => ratio(r.v.y_culture, r.v.employed);
  const trShare = ratio(n.yields?.culture, n.employed);
  const drawYield = () => {
    yHost.innerHTML = "";
    const list = mode === "abs" ? topBy(iller.rows, (r) => r.v.y_culture, { n: 12 }) : topBy(iller.rows, share, { n: 12 });
    barList(yHost, {
      rank: true, ariaLabel: SECTIONS[1],
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: mode === "abs" ? pct(share(x.r)) : t("kn.vsTr", { k: `×${(share(x.r) / trShare).toFixed(2).replace(".", ",")}` }), value: x.v, text: mode === "abs" ? count3(x.v) : pct(x.v), color: cult?.color, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(iller, [r.row]) : null),
      onClick: (r) => iller.focus(r.row),
    });
  };
  drawYield();

  // --- Sanat meydanı / Eğlence ve turizm semts (districts.json) ------------------------------------------------
  if (districts) {
    const cat = new Map((districts.catalog || []).map((d) => [d.id, d]));
    const sBody = section(el, { title: SECTIONS[2], note: t("cul.semtsNote") });
    const metros = data.levels.metros;
    for (const id of SEMTS) {
      const d = cat.get(id);
      if (!d) continue;
      const list = Object.entries(districts.cities || {})
        .map(([cid, c]) => ({ cid, s: (c.districts || []).find((x) => x.id === id) }))
        .filter((x) => x.s && metros.byKey.get(x.cid))
        .sort((a, b) => (b.s.lq || 0) - (a.s.lq || 0));
      sBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(d.name)} <span class="sub">${esc(t("cul.nCities", { n: int(list.length) }))}</span></h4><p class="adv-note">${esc(d.description || "")}</p>`);
      if (!list.length) { sBody.insertAdjacentHTML("beforeend", `<p class="adv-empty">${esc(t("cul.noSemt"))}</p>`); continue; }
      barList(sBody, {
        rank: true, ariaLabel: d.name,
        rows: list.slice(0, 12).map((x) => {
          const row = metros.byKey.get(x.cid);
          return { key: x.cid, label: row.name, sub: t("cul.semtSub", { n: count3(x.s.emp), share: pct(x.s.share, 1) }), value: x.s.lq, text: `×${(+x.s.lq).toFixed(2).replace(".", ",")}`, color: d.color, row };
        }),
        onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null),
        onClick: (r) => metros.focus(r.row),
      });
    }
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [...new Set([...(won?.sources || []), "sgk_yillik"])], [
    esc(t("cul.cavRules")),
    esc(t("cul.cavYield")),
    esc(t("cul.cavSemts")),
  ]));

  return {};
}

function metricText(w) {
  const m = w.metrics || {};
  if (w.rule === "unesco") return [m.category, m.year].filter(Boolean).join(" · ") || "–";
  if (w.rule === "national_park") return fin(m.ha) ? t("cul.hectares", { n: count3(m.ha) }) : "–";
  if (w.rule === "university") return fin(m.students) ? t("cul.students", { n: count3(m.students) }) : "–";
  return "–";
}
