// City View "Semtler": the province's real industry specialisation (districts.json, SGK 4/1-a) as strategy-game
// districts (semts).
//
//   cityDistricts(ddata, id) → [district]   the metro's districts, strongest first, each with what the dock and
//                                                the map plaques need ({id, name, short, color, icon, lq, emp, …})
//   badgeOf(ddata, id) → {label, text, color, icon, district} | null | undefined   the city-type badge
//   districtsHtml(m, ddata) → HTML          the section body
//   badgeHtml(m, ddata) → HTML                   the header badge
import { esc, int, pct } from "../../format.js";
import { compact } from "./fmt.js";
import { icon } from "../../ui/icon.js";
import { hasIcon } from "../../icons.js";
import { t } from "../../i18n/tr.js";

// Icons the district catalog names (d-*) are not drawn yet; until they are, a near icon from the set stands in,
// and canvas plaques without any icon get the letter in `mark`.
const FALLBACK = {
  campus: ["y-science", "🎓"], commercial_hub: ["i-finance", "💰"], industrial_zone: ["i-manufacturing", "🏭"],
  harbor: ["i-transportation", "⚓"], theater_square: ["i-arts", "🎭"], entertainment_complex: ["i-accommodation", "🎡"],
  aerodrome: ["i-transportation", "✈️"], government_plaza: ["i-public_admin", "🏛"],
  aqueduct: ["i-utilities", "💧"],
};
const SHORT = {
  campus: "Kampüs", commercial_hub: "Çarşı", industrial_zone: "Sanayi", harbor: "Liman", theater_square: "Sanat",
  entertainment_complex: "Turizm", aerodrome: "Havalimanı", government_plaza: "Yönetim",
  aqueduct: "Su ve enerji",
};

const catCache = new WeakMap();
function catalog(ddata) {
  let m = catCache.get(ddata);
  if (!m) catCache.set(ddata, (m = new Map((ddata?.catalog || []).map((c) => [c.id, c]))));
  return m;
}

export function iconFor(id, cat) {
  if (cat?.icon && hasIcon(cat.icon)) return cat.icon;
  const f = FALLBACK[id]?.[0];
  return f && hasIcon(f) ? f : null;
}

/** The city's semts: districts.json entries, strongest first. */
export function cityDistricts(ddata, id) {
  const cat = catalog(ddata);
  const row = ddata?.cities?.[id] || null;
  const out = [];
  for (const d of row?.districts || []) {
    const c = cat.get(d.id) || {};
    const spec = d.via === "specialty" && d.sub;
    out.push({
      ...d, name: c.name || d.id, color: c.color || "#5a6a7a", icon: iconFor(d.id, c), emoji: FALLBACK[d.id]?.[1] || "◆",
      cat: c, subName: d.sub ? c.sub?.[d.sub] || ddata.industries?.[d.sub]?.title || d.sub : null,
      // The map plaque: a speciality-qualified district is labelled by that speciality (its own LQ is the reason).
      short: spec ? c.sub?.[d.sub] || SHORT[d.id] : SHORT[d.id] || c.name || d.id,
      mapLq: spec ? d.sub_lq : d.lq,
    });
  }
  return out;
}

/** The city-type badge; undefined while districts.json is loading, null when there is none. */
export function badgeOf(ddata, id) {
  if (!ddata) return ddata; // undefined (loading) or null (missing)
  const row = ddata.cities?.[id];
  if (!row) return null;
  if (!row.badge) return { label: t("cv.diversified"), text: t("cv.diversifiedText"), color: "#6a7484", icon: null, district: null };
  const c = catalog(ddata).get(row.badge.district) || {};
  return { ...row.badge, color: c.color || "#6a7484", icon: iconFor(row.badge.district, c), emoji: FALLBACK[row.badge.district]?.[1] };
}

export function badgeHtml(m, ddata) {
  const b = badgeOf(ddata, m.city.id);
  if (!b) return "";
  return `<span class="cv-type${b.district ? "" : " plain"}" style="--tc:${esc(b.color)}" title="${esc(t("cv.badgeTip", { text: b.text || b.label, year: ddata.year || "" }))}">
    <span class="cv-type-ic">${icon(b.icon, b.emoji || "◆", { size: 13 })}</span>${esc(b.label)}</span>`;
}

const dec = (x, d) => x.toFixed(d).replace(".", ",");

function lqTag(lq, tip) {
  if (lq == null) return "";
  const cls = lq >= 1.25 ? "hi" : lq <= 0.75 ? "lo" : "mid";
  return `<span class="cv-lq ${cls}" title="${esc(tip || t("cv.lqTip", { x: dec(lq, 2) }))}">×${dec(lq, 1)}</span>`;
}

// SGK publishes no pay by division and nothing is withheld, so a semt card shows jobs, share and strength only.
function districtCard(d, row, ddata) {
  const c = d.cat || {};
  const facts = [];
  if (d.emp != null) {
    facts.push(`<div><span>${esc(t("cv.jobs"))}</span><b>${compact(d.emp)}</b><small>${d.share != null ? esc(t("cv.ofProvince", { p: pct(d.share, 1) })) : ""}</small></div>`);
  }
  if (d.strength != null) {
    facts.push(`<div title="${esc(t("cv.aboveNormTip"))}"><span>${esc(t("cv.aboveNorm"))}</span><b>${compact(Math.max(0, d.strength))}</b><small>${esc(t("cv.workers"))}</small></div>`);
  }
  let spec = "";
  if (d.sub && d.subName) {
    spec = `<p class="cv-dc-sub">${esc(t(d.via === "specialty" ? "cv.qualifiesThrough" : "cv.strongestSpec"))}: <b>${esc(d.subName)}</b> ${lqTag(d.sub_lq)}${
      d.sub_emp != null ? ` <small>${esc(t("cv.nWorkers", { n: compact(d.sub_emp) }))}</small>` : ""}${
      d.via === "specialty" && d.lq != null ? `<br><small>${esc(t("cv.specOnly", { x: dec(d.lq, 2) }))}</small>` : ""}</p>`;
  }
  const caveat = c.caveat ? `<p class="cv-dc-cav">${esc(c.caveat)}</p>` : "";
  return `<div class="cv-dc" style="--dc:${esc(d.color)}" title="${esc(c.description || "")}">
    <div class="cv-dc-h"><span class="cv-dc-hex">${icon(d.icon, d.emoji, { size: 18 })}</span>
      <div class="cv-dc-t"><b>${esc(d.name)}</b><small>${esc(c.description || "")}</small></div>
      ${d.lq != null ? lqTag(d.lq, t("cv.lqSemtTip", { x: dec(d.lq, 2) })) : ""}</div>
    ${facts.length ? `<div class="cv-dc-f">${facts.join("")}</div>` : ""}
    ${spec}${caveat}
  </div>`;
}

function topTable(row, ddata) {
  const top = row?.top || [];
  if (!top.length) return "";
  const max = Math.max(...top.map((x) => x.lq || 0), 1);
  return `<h4 class="cv-h4">${esc(t("cv.topTitle"))} <span class="muted">${esc(t("cv.topSub"))}</span></h4>
  <div class="cv-top" role="table" aria-label="${esc(t("cv.topTitle"))}">
    <div class="cv-top-r cv-top-hd" role="row"><span role="columnheader">${esc(t("cv.colSector"))}</span><span role="columnheader">${esc(t("cv.colWorkers"))}</span><span role="columnheader">×TR</span></div>
    ${top.map((x) => {
      const title = ddata.industries?.[x.division]?.title || `NACE ${x.division}`;
      return `<div class="cv-top-r" role="row" title="${esc(title)} (NACE ${esc(x.division)})">
        <span role="cell" class="cv-top-n">${esc(title)}<i style="width:${((Math.log(1 + (x.lq || 0)) / Math.log(1 + max)) * 100).toFixed(1)}%"></i></span>
        <span role="cell">${compact(x.emp)}</span>
        <span role="cell"><b>${x.lq != null ? dec(x.lq, 1) : "–"}</b></span></div>`;
    }).join("")}
  </div>`;
}

/** The Semtler section body. ddata: districts.json (undefined while loading, null when missing). */
export function districtsHtml(m, ddata) {
  if (ddata === undefined) return `<p class="muted cv-note">${esc(t("cv.loadingSemts"))}</p>`;
  if (!ddata) return `<p class="muted cv-note">${esc(t("cv.noSemtData"))}</p>`;
  const id = m.city.id;
  const row = ddata.cities?.[id] || null;
  const list = cityDistricts(ddata, id);
  const b = badgeOf(ddata, id);
  let lead;
  if (!row) {
    lead = `<p class="cv-lead">${esc(t(m.city.kind === "town" ? "cv.townNoSemts" : "cv.noSemts", { name: m.city.name }))}</p>`;
  } else {
    lead = `<p class="cv-lead">${b?.district ? `<b class="cv-type-l" style="--tc:${esc(b.color)}">${esc(b.label)}</b> · ${esc(b.text || "")}. ` : ""}${
      esc(t("cv.jobsCounted", { n: int(row.emp) }))}</p>`;
  }
  const cards = list.length
    ? `<div class="cv-dcs">${list.map((d) => districtCard(d, row, ddata)).join("")}</div>`
    : row ? `<p class="muted cv-note">${esc(t("cv.noneQualify"))}</p>` : "";
  return `${lead}
    ${cards}
    ${topTable(row, ddata)}
    <div class="cv-schematic">
      <p>${t("cv.schematic")}</p>
    </div>
    <details class="cv-more cv-rule"><summary>${esc(t("cv.semtRuleTitle"))}</summary>
      <p>${esc(ddata.rule?.text || "")}</p>
      <p>${esc(t("cv.semtSgkNote"))}</p>
    </details>
    <p class="cv-note">${esc(t("cv.semtFoot", { src: ddata.vintage || "SGK" }))}</p>`;
}
