// City View "Şehir halkı" rows: the province's people as rows of small figures (citizens.json: TÜİK ADNKS, eğitim,
// kayıtlı il and SGK 4/1-a).
//
//   citizensHtml(m, data) → HTML      the rows (placeholders for the figure canvases)
//   mountCitizens(host, m, data)       paints the figures and wires the hover / focus read-out
//
// Each row: N figures (workforce 20, ages 10 from the file; education and registration province 10, rounded here with
// the same largest-remainder method), a caption ("her figür ≈ 72 bin çalışan"), a read-out line that a hovered or
// focused figure fills ("Bursa: her 4 çalışandan 1 kişi sanayide çalışıyor (Türkiye: her 4 çalışandan 1 kişi)") and a
// thin Türkiye bar for comparison. A row TÜİK left out is said so, never drawn as zeros. Sentences put no case suffix
// on a number or a place name (Turkish vowel harmony): "her 7 çalışandan 1 kişi", "İstanbul: …".
import { esc, int, pct } from "../../format.js";
import { compact } from "./fmt.js";
import { CATEGORY_COLOR, figureCanvas, loadPainter } from "./figures.js";
import { t } from "../../i18n/tr.js";

// noun: [count noun, its ablative ("her 7 çalışandan")]. No commute row: TÜİK publishes no province commute table.
const ROWS = [
  { id: "workforce", title: "cz.workforce", sub: "cz.workforceSub", noun: ["çalışan", "çalışandan"], n: null },
  { id: "age", title: "cz.age", sub: "cz.ageSub", noun: ["kişi", "kişiden"], n: null },
  { id: "education", title: "cz.education", sub: "cz.educationSub", noun: ["yetişkin", "yetişkinden"], n: 10 },
  { id: "nativity", title: "cz.nativity", sub: "cz.nativitySub", noun: ["kişi", "kişiden"], n: 10 },
];

// What a category is, completing "her 7 çalışandan 1 kişi …".
const PHRASE = {
  workforce: {
    farmer: "tarım, ormancılık veya balıkçılıkta çalışıyor", maker: "sanayide, madencilikte ya da enerjide çalışıyor",
    builder: "inşaatta çalışıyor", service: "ticarette, ulaştırmada ya da hizmetlerde çalışıyor",
    clerk: "büroda, finansta ya da kamuda çalışıyor", engineer: "bilişim, mesleki veya bilimsel faaliyetlerde çalışıyor",
    scholar: "eğitimde çalışıyor", healer: "sağlıkta ya da sosyal hizmetlerde çalışıyor",
  },
  age: { child: "çocuk (0–14 yaş)", young: "genç (15–29 yaş)", midlife: "30–64 yaş aralığında", elder: "65 yaş ve üzerinde" },
  education: {
    none: "herhangi bir okul bitirmemiş", primary: "ilk ya da ortaokul mezunu", high_school: "lise mezunu",
    university: "üniversite (ön lisans ya da lisans) mezunu", graduate: "lisansüstü mezunu",
  },
  nativity: { same_province: "bu ilin nüfusuna kayıtlı", other_province: "başka bir ilin nüfusuna kayıtlı" },
};

// Short legend labels (the file's labels are long).
const SHORT = {
  workforce: { farmer: "Tarım", maker: "Sanayi", builder: "İnşaat", service: "Ticaret ve hizmet", clerk: "Büro ve kamu",
    engineer: "Bilişim ve mesleki faaliyetler", scholar: "Eğitim", healer: "Sağlık" },
  age: { child: "0-14", young: "15-29", midlife: "30-64", elder: "65+" },
  education: { none: "Okul yok", primary: "İlk ve ortaöğretim", high_school: "Lise", university: "Üniversite", graduate: "Lisansüstü" },
  nativity: { same_province: "Bu il", other_province: "Başka il" },
};

/** Largest-remainder rounding of counts into n figures (the pipeline's method, for rows without figures). */
export function largestRemainder(counts, keys, n) {
  const tot = keys.reduce((a, k) => a + (counts[k] || 0), 0);
  if (!(tot > 0)) return null;
  const raw = keys.map((k) => ((counts[k] || 0) / tot) * n);
  const out = raw.map(Math.floor);
  let left = n - out.reduce((a, v) => a + v, 0);
  const order = raw.map((v, j) => [v - Math.floor(v), j]).sort((a, b) => b[0] - a[0] || a[1] - b[1]);
  for (let k = 0; k < left; k++) out[order[k][1]]++;
  return Object.fromEntries(keys.map((k, j) => [k, out[j]]));
}

/** "her 7 çalışandan 1 kişi", "her 10 kişiden 3 kişi", "binde birden az" (noun = a ROWS noun). */
export function oneIn(share, noun = ["kişi", "kişiden"]) {
  if (share == null || !Number.isFinite(share)) return null;
  if (share <= 0) return t("cz.none");
  if (share < 0.001) return t("cz.fewer");
  if (share >= 0.3) {
    const k = Math.round(share * 10);
    return k >= 10 ? t("cz.nearlyAll") : t("cz.kIn10", { k, abl: noun[1] });
  }
  return t("cz.oneIn", { n: int(Math.round(1 / share)), abl: noun[1] });
}

function sentence(rowId, key, share, natShare, cityName, noun) {
  const a = oneIn(share, noun);
  if (!a) return "";
  const what = PHRASE[rowId]?.[key] || t("cz.inGroup");
  const tr = oneIn(natShare, noun);
  return t(tr ? "cz.sentenceTr" : "cz.sentence", { city: cityName, a, what, tr: tr || "" });
}

function rowModel(rowDef, row, nat, groups, figuresN) {
  const keys = (groups[rowDef.id] || []).map((g) => g.key);
  const n = figuresN[rowDef.id] ?? rowDef.n ?? 10;
  const figs = row.figures || largestRemainder(row.counts || {}, keys, n);
  const natFigs = nat?.figures || (nat ? largestRemainder(nat.counts || {}, keys, n) : null);
  return { keys, n, figs, natFigs };
}

// Specialists by row/key from the file (ratios from unrounded shares).
function specMap(city) {
  const m = new Map();
  for (const s of city?.specialists || []) m.set(`${s.row}|${s.key}`, s);
  return m;
}

/** The Citizens rows. data = citizens.json (or null / undefined while loading). */
export function citizensHtml(m, data) {
  const c = m.city;
  if (data === undefined) return `<p class="muted cv-note">${esc(t("cz.loading"))}</p>`;
  if (!data || !data.cities) return `<p class="muted cv-note">${esc(t("cz.unavailable"))}</p>`;
  const row0 = data.cities[c.id];
  if (!row0) {
    return `<p class="muted cv-note">${esc(t("cz.noneForPlace", { name: c.name }))}</p>`;
  }
  const nat = data.national || {};
  const groups = data.groups || {};
  const specs = specMap(row0);
  const label = Object.fromEntries(Object.entries(groups).map(([r, gs]) => [r, Object.fromEntries(gs.map((g) => [g.key, g.label]))]));

  // Headline: median age, university graduates, registered elsewhere, and the "great person" call-out.
  const med = row0.age?.median, usMed = nat.age?.median;
  const ba = row0.education?.university_plus, usBa = nat.education?.university_plus;
  const fb = row0.nativity?.shares?.other_province, usFb = nat.nativity?.shares?.other_province;
  const dec1 = (v) => v.toFixed(1).replace(".", ",");
  const chip = (v, us, fmt, lbl, tip) => (v == null ? "" : `<div class="cv-cz-chip" title="${esc(tip)}"><b>${fmt(v)}</b><span>${esc(lbl)}</span>${us != null ? `<small>${esc(t("panel.tr"))} ${fmt(us)}</small>` : ""}</div>`);
  const top = (row0.specialists || []).find((s) => s.ratio >= (data.rule?.specialist_high ?? 1.5));
  const topRow = ROWS.find((r) => r.id === top?.row);
  const great = top && topRow ? `<div class="cv-great" style="--fc:${esc(CATEGORY_COLOR[top.row]?.[top.key] || "#c9a45c")}">
      <span class="cv-great-fig" data-great="${esc(top.row)}|${esc(top.key)}" aria-hidden="true"></span>
      <div><small>${esc(t("cz.standout"))}</small><b>${esc(label[top.row]?.[top.key] || top.key)}</b>
      <span>${esc(t("cz.standoutText", { here: pct(top.share, 1), tr: pct(top.national, 1), x: dec1(top.ratio) }))}</span></div></div>` : "";

  const rows = ROWS.map((rd) => {
    const row = row0[rd.id];
    const head = `<div class="cv-cz-h"><b>${esc(t(rd.title))}</b><span>${esc(t(rd.sub))}</span></div>`;
    if (!row) {
      return `<div class="cv-cz-row missing" data-row="${rd.id}">${head}
        <p class="muted cv-note">${esc(t("cz.rowMissing", { name: c.name }))}</p></div>`;
    }
    const { keys, n, figs, natFigs } = rowModel(rd, row, nat[rd.id], groups, data.figures || {});
    if (!figs) return `<div class="cv-cz-row missing" data-row="${rd.id}">${head}<p class="muted cv-note">${esc(t("cz.noCounts"))}</p></div>`;
    const per = row.total / n;
    const cells = [];
    for (const k of keys) {
      for (let j = 0; j < (figs[k] || 0); j++) {
        const sp = specs.get(`${rd.id}|${k}`);
        const mark = sp ? (sp.ratio >= 1 ? "up" : "down") : "";
        // One tab stop per category (its first figure), not one per figure.
        cells.push(`<span class="cv-fig${mark ? ` ${mark}` : ""}" tabindex="${j ? -1 : 0}" role="img" data-k="${esc(k)}" aria-label="${esc(label[rd.id]?.[k] || k)}"></span>`);
      }
    }
    // Legend: every category, with its share, Türkiye's share and a chevron for specialists. Categories that
    // round to no figure are still listed (greyed), so nothing silently disappears.
    const legend = keys.map((k) => {
      const sh = row.shares?.[k], us = nat[rd.id]?.shares?.[k];
      const sp = specs.get(`${rd.id}|${k}`);
      const chev = sp ? `<em class="${sp.ratio >= 1 ? "up" : "down"}" title="${esc(t("cz.xTr", { x: dec1(sp.ratio) }))}">${sp.ratio >= 1 ? "▲" : "▼"}</em>` : "";
      return `<span class="cv-cz-k${figs[k] ? "" : " zero"}" data-k="${esc(k)}" title="${esc(label[rd.id]?.[k] || k)}: ${sh != null ? pct(sh, 1) : "–"}${us != null ? ` (${esc(t("panel.tr"))} ${pct(us, 1)})` : ""}${figs[k] ? "" : esc(t("cz.noFigure"))}"><i style="background:${esc(CATEGORY_COLOR[rd.id]?.[k] || "#888")}"></i>${esc(SHORT[rd.id]?.[k] || k)} <small>${sh != null ? pct(sh, 0) : "–"}</small>${chev}</span>`;
    }).join("");
    // Türkiye comparison bar (shares), aligned with the figures' order.
    const usBar = nat[rd.id]?.shares ? `<div class="cv-cz-us" title="${esc(t("cz.trMix"))}"><span>TR</span><div>${keys.map((k) => {
      const s = nat[rd.id].shares[k] || 0;
      return s > 0 ? `<i style="flex:${s};background:${esc(CATEGORY_COLOR[rd.id]?.[k] || "#888")}" title="${esc(t("cz.trShare", { k: SHORT[rd.id]?.[k] || k, p: pct(s, 1) }))}"></i>` : "";
    }).join("")}</div></div>` : "";
    const cap = t("cz.caption", { per: compact(per), noun: rd.noun[0], all: compact(row.total) }) + (rd.n && !row.figures ? t("cz.roundedHere") : "");
    const extra = rd.id === "age" && med != null ? t("cz.medianAge", { v: dec1(med) }) + (usMed != null ? ` (${t("panel.tr")} ${dec1(usMed)})` : "") : "";
    return `<div class="cv-cz-row" data-row="${rd.id}" style="--n:${n}">${head}
      <div class="cv-figs" role="group" aria-label="${esc(t(rd.title))}: ${esc(keys.filter((k) => figs[k]).map((k) => t("cz.figAria", { k: SHORT[rd.id]?.[k] || k, a: figs[k], n })).join(", "))}">${cells.join("")}</div>
      ${usBar}
      <div class="cv-cz-out" aria-live="polite" data-default="${esc(cap + extra)}">${esc(cap + extra)}</div>
      <div class="cv-cz-legend">${legend}</div>
    </div>`;
  }).join("");

  const unreliable = row0.reliable === false
    ? `<p class="cv-warn">${esc(t("cz.unreliable"))}</p>` : "";
  return `
    <div class="cv-cz-top">
      ${chip(med, usMed, dec1, t("cz.chipAge"), t("cz.chipAgeTip"))}
      ${chip(ba, usBa, (v) => pct(v, 0), t("cz.chipUni"), t("cz.chipUniTip"))}
      ${chip(fb, usFb, (v) => pct(v, 0), t("cz.chipOther"), t("cz.chipOtherTip"))}
    </div>
    ${great}
    ${unreliable}
    <div class="cv-cz${row0.reliable === false ? " unreliable" : ""}">${rows}</div>
    <p class="cv-note">${esc(t("cz.note", { src: data.vintage || "TÜİK" }))}</p>`;
}

/** Paint the figure canvases and wire the read-outs. */
export function mountCitizens(host, m, data) {
  if (!host || !data?.cities?.[m.city.id]) return;
  const row0 = data.cities[m.city.id];
  const nat = data.national || {};
  const dpr = Math.min(3, Math.max(1, Math.round((devicePixelRatio || 1) * 2) / 2));
  const paintAll = () => {
    host.querySelectorAll(".cv-cz-row[data-row]").forEach((rowEl) => {
      const rid = rowEl.dataset.row;
      rowEl.querySelectorAll(".cv-fig").forEach((el) => {
        const src = figureCanvas(rid, el.dataset.k, 36, dpr);
        const cv = document.createElement("canvas");
        cv.width = src.width;
        cv.height = src.height;
        cv.getContext("2d").drawImage(src, 0, 0);
        el.replaceChildren(cv);
      });
    });
    const g = host.querySelector("[data-great]");
    if (g) {
      const [rid, k] = g.dataset.great.split("|");
      const src = figureCanvas(rid, k, 36, dpr);
      const cv = document.createElement("canvas");
      cv.width = src.width;
      cv.height = src.height;
      cv.getContext("2d").drawImage(src, 0, 0);
      g.replaceChildren(cv);
    }
  };
  paintAll();
  // Once the citizen painter (render/art/people.js) loads, repaint the figures.
  loadPainter().then(() => { if (host.isConnected) paintAll(); });

  host.querySelectorAll(".cv-cz-row[data-row]").forEach((rowEl) => {
    const rid = rowEl.dataset.row;
    const rd = ROWS.find((r) => r.id === rid);
    const row = row0[rid];
    const out = rowEl.querySelector(".cv-cz-out");
    if (!row || !out) return;
    const show = (k) => {
      rowEl.querySelectorAll("[data-k]").forEach((el) => el.classList.toggle("lit", el.dataset.k === k));
      rowEl.classList.toggle("focus", !!k);
      if (!k) {
        out.textContent = out.dataset.default;
        out.classList.remove("on");
        return;
      }
      const sh = row.shares?.[k], us = nat[rid]?.shares?.[k];
      out.innerHTML = `${esc(sentence(rid, k, sh, us, m.city.name, rd.noun))}<small>${esc(t("cz.here", { p: sh != null ? pct(sh, 1) : "–" }))}${us != null ? ` · ${esc(t("cz.inTr", { p: pct(us, 1) }))}` : ""}${row.counts?.[k] != null ? ` · ${esc(t("cz.people", { n: compact(row.counts[k]) }))}` : ""}</small>`;
      out.classList.add("on");
    };
    let pinned = null;
    rowEl.addEventListener("pointerover", (e) => {
      const el = e.target.closest("[data-k]");
      if (el && rowEl.contains(el)) show(el.dataset.k);
    });
    rowEl.addEventListener("pointerleave", () => show(pinned));
    rowEl.addEventListener("focusin", (e) => {
      const el = e.target.closest("[data-k]");
      if (el) show(el.dataset.k);
    });
    rowEl.addEventListener("focusout", () => show(pinned));
    // A tap pins the category (phones have no hover); another tap on it lets go.
    rowEl.addEventListener("click", (e) => {
      const el = e.target.closest("[data-k]");
      if (!el) return;
      pinned = pinned === el.dataset.k ? null : el.dataset.k;
      show(pinned);
    });
  });
}
