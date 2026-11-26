// Hover tooltips for the map-art layers (HTML strings; every data value is escaped). Each says where the number comes
// from and the caveat that matters for it (the migration arc is a drawing aid, not a route). trade.json is always
// TÜİK migration (kind "migration").
import { esc, compact, int } from "../../format.js";
import { WONDER_KINDS } from "../../render/art/sites.js";

const muted = (s) => `<span class="muted">${s}</span>`;
const num = (n, d = 1) => (n == null || !Number.isFinite(n) ? "–" : compact(n));
const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "±");

// infrastructure.json hub classes (pipeline/build/infrastructure.py hub_of): passengers a year.
const HUB_NAME = { L: "Büyük havalimanı (10 milyon yolcu ve üstü)", M: "Orta havalimanı (2–10 milyon yolcu)",
  S: "Küçük havalimanı (0,5–2 milyon yolcu)", N: "Bölgesel havalimanı (0,5 milyon yolcunun altında)" };
const provinceName = (m, plate) => m?.w?.raw?.states?.find((s) => s.fips === plate)?.name || plate || "";

export const tips = {
  port(p, m) {
    const yr = p.year ?? "";
    const lines = [
      `<b>${esc(p.name)}</b> ${muted(esc(provinceName(m, p.state)))}`,
      `Elleçlenen yük sıralamasında ${esc(p.rank)}. sıra · <b>${num(p.tons)}</b> ton (${esc(yr)})`,
    ];
    if (p.international != null || p.cabotage != null || p.transit != null) {
      lines.push(`Dış ticaret ${num(p.international)} · kabotaj ${num(p.cabotage)} · transit ${num(p.transit)} ton`);
    }
    lines.push(muted("UAB liman istatistikleri: liman başkanlığı bölgesine göre elleçlenen yük."));
    return lines.join("<br>");
  },
  airport(a, m) {
    const lines = [`<b>${esc(a.name)} Havalimanı</b> ${muted(esc(provinceName(m, a.state)))}`];
    if (a.hub) lines.push(esc(HUB_NAME[a.hub] || a.hub) + (a.private ? " · özel işletmeci" : ""));
    if (a.passengers != null) {
      let ch = "";
      if (a.passengers_prev > 0) {
        const r = a.passengers / a.passengers_prev - 1;
        ch = ` (${a.year - 1} yılına göre ${sign(r)}%${Math.abs(r * 100).toFixed(1).replace(".", ",")})`;
      }
      lines.push(`<b>${num(a.passengers)}</b> yolcu (${esc(a.year)}, gelen ve giden)${ch}`);
    }
    if (a.cargo_t != null) lines.push(`Kargo ${num(a.cargo_t)} ton`);
    lines.push(muted("DHMİ havalimanı istatistikleri, yıl sonu toplamları."));
    return lines.join("<br>");
  },
  wonder(x, m) {
    const k = WONDER_KINDS[x.kind]?.name || "Simge yer";
    const rule = m.data.wonders?.rules?.find((r) => r.id === x.rule);
    const mt = x.metrics || {};
    const place = m.w?.raw?.states?.find((s) => s.fips === x.state)?.name || x.state || "";
    const lines = [`<b>${esc(x.name)}</b> ${muted(esc(place))}`];
    if (x.rule === "unesco") {
      lines.push(`${esc(k)} · ${esc(mt.category || "")} · listeye giriş ${esc(mt.year ?? "")} (#${esc(x.rank)})`);
    } else if (x.rule === "national_park") {
      lines.push(`${esc(k)} · haritadaki millî parklar arasında yüzölçümü bakımından ${esc(x.rank)}. sıra`);
      if (mt.ha != null) lines.push(`<b>${int(mt.ha)}</b> hektar${mt.declared ? ` · ilan ${esc(String(mt.declared).slice(0, 4))}` : ""}`);
    } else if (x.rule === "university") {
      lines.push(`${esc(k)} (${esc(mt.type || "")}) · örgün öğretim öğrenci sayısında ${esc(x.rank)}. sıra`);
      if (mt.students != null) lines.push(`<b>${int(mt.students)}</b> örgün öğretim öğrencisi${mt.all_students > mt.students ? ` ${muted(`(açık ve uzaktan öğretim dâhil: ${int(mt.all_students)})`)}` : ""}`);
    }
    if (rule?.text) lines.push(muted(esc(rule.text)));
    return lines.join("<br>");
  },
  route(rt, m) {
    const r = rt.route;
    const tr = m.data.trade || {};
    const a = rt.a?.short || rt.a?.name || r.a, b = rt.b?.short || rt.b?.name || r.b;
    return [
      `<b>${esc(a)} ⇄ ${esc(b)}</b> ${muted(`göç akışı #${esc(r.rank)}`)}`,
      `<b>${num(r.people)}</b> kişi göç etti (${esc(tr.year ?? "")}): ${esc(a)} → ${esc(b)} ${num(r.a_to_b)}, ${esc(b)} → ${esc(a)} ${num(r.b_to_a)}`,
      muted(esc(tr.path_note || "")),
    ].join("<br>");
  },
};
