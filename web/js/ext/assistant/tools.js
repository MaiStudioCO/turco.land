// What the assistant may look up: tools the model calls, answered here from the data the site already has. No
// network and no DOM (tests/test_js.py runs it in Node); the one tool that changes the page, haritada_goster,
// hands an action to ctx.act and the extension carries it out.
//
//   createToolkit(ctx) → {tools, run(name, input) → Promise<{content, is_error?}>, system() → string}
//   ctx = {levels      the advisors' data model (ext/advisors/core/data.js): states, metros, counties
//          states      states.json rows (sector GSYH, sectors' workers, universities, energy)
//          nation      nation.json
//          resources   resources.json (power plants)
//          lenses      lenses.json lenses
//          load(name)  → Promise<data>   wonders, trade, earthquakes, infrastructure, fetched when first asked
//          act(action) → carries out {type: "map", states: [plate], lens?}}
// Tool names, descriptions and results are Turkish, like the answers the model writes from them. Every number is
// raw (rates as 0–1 fractions); the model formats them.
import { fold } from "../../app/search.js";
import { int, money } from "../../format.js";
import { checkInput } from "./schema.js";

const LEVEL = { iller: "states", sehirler: "metros", ilceler: "counties" };
const OPS = [">", ">=", "<", "<=", "=", "icerir"];
const ADDITIVE = new Set(["int", "money", "km2", "mw"]); // göstergeler a total makes sense for
const RATE_NOTE = "oran, 0–1 arası (0,102 = %10,2)";
const PLACE_KINDS = ["unesco", "milli_park", "universite", "santral", "liman", "havalimani"];
const fin = Number.isFinite;

const str = (description, extra = {}) => ({ type: "string", description, ...extra });
const whole = (description, minimum, maximum) => ({ type: "integer", description, minimum, maximum });
const tool = (name, description, properties, required = []) => ({
  name, description, eager_input_streaming: true,
  input_schema: { type: "object", properties, required, additionalProperties: false },
});

const TOOLS = [
  tool("tablo_sorgula",
    "İl, şehir ya da ilçe tablosunu sorgular: istenen göstergeleri getirir, sıralar, süzer ve eşleşen bütün satırlar için toplam, basit ortalama, en küçük ve en büyük değeri hesaplar. Sıralama, karşılaştırma, \"en çok / en az\", toplam ve ortalama sorularında bunu kullan; sayıları kendin toplama.",
    {
      duzey: str("Hangi tablo: iller (81 il), sehirler (141 şehir) ya da ilceler (973 ilçe).", { enum: Object.keys(LEVEL) }),
      alanlar: { type: "array", maxItems: 12, items: { type: "string" }, description: "Getirilecek göstergelerin anahtarları (sistem iletisindeki listeden), örneğin [\"population\", \"gdp_pc\"]." },
      sirala: str("Sıralanacak göstergenin anahtarı. Verilmezse satırlar ada göre gelir."),
      azalan: { type: "boolean", description: "Büyükten küçüğe sırala (varsayılan true)." },
      limit: whole("En çok kaç satır dönsün (varsayılan 10). Özet her zaman eşleşen bütün satırları kapsar.", 1, 100),
      il: str("Yalnızca bu ilin satırları (ad ya da plaka). Şehir ve ilçe tablolarında bir ilin içine bakmak için."),
      filtreler: {
        type: "array", maxItems: 6, description: "Satır süzgeçleri; hepsi birden sağlanmalı.",
        items: {
          type: "object", additionalProperties: false, required: ["alan", "islem", "deger"],
          properties: {
            alan: str("Gösterge anahtarı ya da ad için \"name\"."),
            islem: str("Karşılaştırma; \"icerir\" yalnızca metinler içindir.", { enum: OPS }),
            // No type on purpose: a number for a gösterge, text for a name. (Not every provider takes a union of types.)
            deger: { description: "Karşılaştırılacak değer: göstergeler için sayı, ad için metin. Oranlar 0–1 arasıdır." },
          },
        },
      },
    }, ["duzey", "alanlar"]),
  tool("il_profili",
    "Bir ilin bütün göstergelerini 81 il içindeki sırasıyla, GSYH'nin ve sigortalı çalışanların faaliyet kollarına dağılımını, üniversitelerini, arazi örtüsünü, santrallerini, limanlarını, havalimanlarını, simge yerlerini, en büyük ilçelerini, deprem özetini ve en büyük göç akışlarını getirir. Tek bir il hakkındaki sorularda ve iki ili ayrıntılı karşılaştırırken kullan.",
    { il: str("İlin adı ya da plaka kodu, örneğin \"Rize\" ya da \"53\".") }, ["il"]),
  tool("depremler",
    "1900'den bugüne 4 ve üzeri büyüklükteki depremleri arar (USGS kataloğu). Büyüklüğe ya da tarihe göre sıralı döner.",
    {
      il: str("Yalnızca bu ile yazılan depremler (ad ya da plaka)."),
      en_az_buyukluk: { type: "number", description: "En az bu büyüklükte (örneğin 6).", minimum: 4, maximum: 9 },
      yil_baslangic: whole("Bu yıldan itibaren.", 1900, 2100),
      yil_bitis: whole("Bu yıla kadar (dâhil).", 1900, 2100),
      sirala: str("buyukluk (varsayılan) ya da tarih (en yeni önce).", { enum: ["buyukluk", "tarih"] }),
      limit: whole("En çok kaç deprem dönsün (varsayılan 10).", 1, 50),
    }),
  tool("yerler",
    "Haritadaki yerleri listeler: UNESCO Dünya Mirası alanları, millî parklar, en büyük üniversiteler, büyük santraller, limanlar ya da havalimanları. Büyükten küçüğe sıralı döner.",
    {
      tur: str("Hangi yerler.", { enum: PLACE_KINDS }),
      il: str("Yalnızca bu ildekiler (ad ya da plaka)."),
      limit: whole("En çok kaç yer dönsün (varsayılan 20).", 1, 60),
    }, ["tur"]),
  tool("goc_akislari",
    "İller arasındaki en büyük göç akışlarını getirir (TÜİK, iki yönde taşınan kişi sayısı; en büyük 40 il çifti).",
    { il: str("Yalnızca bu ilin yer aldığı akışlar (ad ya da plaka)."), limit: whole("En çok kaç akış dönsün (varsayılan 10).", 1, 40) }),
  tool("haritada_goster",
    "Ziyaretçinin haritasında illeri işaretler ve onlara yaklaşır; istenirse haritayı bir mercekle boyar. Yanıtın belirli illerle ilgili olduğunda kullan.",
    {
      iller: { type: "array", maxItems: 81, items: { type: "string" }, description: "İşaretlenecek iller (ad ya da plaka). Boş liste işaretleri kaldırır." },
      mercek: str("Haritayı boyayacak merceğin kimliği (sistem iletisindeki listeden) ya da merceği kapatmak için \"yok\"."),
    }, ["iller"]),
];

/** The il (states.json row) a name or plate code means: "Rize", "rize", "53", "6" → Ankara; null when none. */
export function resolveIl(states, ref) {
  const text = String(ref ?? "").trim();
  if (!text) return null;
  if (/^\d{1,2}$/.test(text)) return states.find((s) => s.abbr === text.padStart(2, "0")) || null;
  const key = fold(text);
  return states.find((s) => fold(s.name) === key) || null;
}

const fail = (hata) => ({ content: JSON.stringify({ hata }), is_error: true });
const ok = (value) => ({ content: JSON.stringify(value) });
const round = (x) => (fin(x) ? Math.round(x * 1e6) / 1e6 : x); // drop float dust, keep every meaningful digit

export function createToolkit(ctx) {
  const { levels, states, nation } = ctx;
  const plateName = new Map(states.map((s) => [s.abbr, s.name]));
  const il = (ref) => resolveIl(states, ref);
  const noIl = (ref) => fail(`"${ref}" adında bir il bulunamadı. İl adını ya da plaka kodunu (01–81) kullan.`);
  const unitOf = (f) => (f.format === "pct" || f.format === "signed" ? RATE_NOTE : f.unit || f.label);
  const rowPlate = (row) => row.plate || (row.level === "states" ? row.key : row.ref?.states?.[0]) || null;

  // --- tablo_sorgula ---------------------------------------------------------------------------------------------
  function table(input) {
    const level = levels[LEVEL[input.duzey]];
    const fields = new Map(level.fields.map((f) => [f.key, f]));
    const known = () => [...fields.values()].filter((f) => f.key !== "name").map((f) => f.key).join(", ");
    const wanted = [...new Set(input.alanlar)].filter((k) => k !== "name");
    const used = [...wanted, ...(input.sirala ? [input.sirala] : []), ...(input.filtreler || []).map((f) => f.alan)];
    const unknown = used.filter((k) => !fields.has(k));
    if (unknown.length) return fail(`Bu tabloda şu göstergeler yok: ${unknown.join(", ")}. Var olanlar: ${known()}.`);
    let rows = level.rows;
    if (input.il != null) {
      const s = il(input.il);
      if (!s) return noIl(input.il);
      rows = rows.filter((r) => rowPlate(r) === s.abbr);
    }
    for (const f of input.filtreler || []) {
      const text = fields.get(f.alan).format === "text";
      if (f.islem === "icerir") {
        const needle = fold(f.deger);
        rows = rows.filter((r) => fold(r.v[f.alan]).includes(needle));
      } else if (text) {
        if (f.islem !== "=") return fail(`"${f.alan}" bir metin alanı: yalnızca "=" ya da "icerir" kullanılabilir.`);
        const needle = fold(f.deger);
        rows = rows.filter((r) => fold(r.v[f.alan]) === needle);
      } else {
        const x = Number(f.deger);
        if (!fin(x)) return fail(`"${f.alan}" için sayı gerekir; "${f.deger}" bir sayı değil.`);
        const test = { ">": (v) => v > x, ">=": (v) => v >= x, "<": (v) => v < x, "<=": (v) => v <= x, "=": (v) => v === x }[f.islem];
        rows = rows.filter((r) => fin(r.v[f.alan]) && test(r.v[f.alan]));
      }
    }
    const down = input.azalan !== false;
    const sorted = [...rows];
    if (input.sirala && fields.get(input.sirala).format !== "text") {
      const k = input.sirala;
      sorted.sort((a, b) => (fin(a.v[k]) ? 0 : 1) - (fin(b.v[k]) ? 0 : 1) || (down ? b.v[k] - a.v[k] : a.v[k] - b.v[k]) || a.name.localeCompare(b.name, "tr"));
    } else sorted.sort((a, b) => a.name.localeCompare(b.name, "tr"));
    const ozet = {}, birimler = {};
    for (const k of wanted) {
      const f = fields.get(k);
      birimler[k] = unitOf(f);
      if (f.format === "text") continue;
      const vals = rows.map((r) => r.v[k]).filter(fin);
      if (!vals.length) continue;
      const total = vals.reduce((a, b) => a + b, 0);
      ozet[k] = {
        ...(ADDITIVE.has(f.format) ? { toplam: round(total) } : {}),
        basit_ortalama: round(total / vals.length), en_kucuk: Math.min(...vals), en_buyuk: Math.max(...vals), deger_sayisi: vals.length,
      };
    }
    const satirlar = sorted.slice(0, input.limit ?? 10).map((r) => {
      const out = { ad: r.name };
      if (r.level === "counties") out.il = r.v.state;
      else if (r.level === "metros") out.il = r.v.states;
      for (const k of wanted) out[k] = typeof r.v[k] === "number" ? round(r.v[k]) : r.v[k] ?? null;
      return out;
    });
    return ok({ duzey: input.duzey, eslesen: rows.length, satirlar, ozet, birimler, not: "basit_ortalama satırların düz ortalamasıdır; nüfus ağırlıklı değildir." });
  }

  // --- il_profili ------------------------------------------------------------------------------------------------
  let ranks = null;
  function rankOf(key, plate) {
    ranks ??= new Map();
    if (!ranks.has(key)) {
      const order = levels.states.rows.filter((r) => fin(r.v[key])).sort((a, b) => b.v[key] - a.v[key]);
      ranks.set(key, new Map(order.map((r, k) => [r.key, k + 1])));
    }
    return ranks.get(key).get(plate) ?? null;
  }
  async function profile(input) {
    const s = il(input.il);
    if (!s) return noIl(input.il);
    const row = levels.states.byKey.get(s.abbr) || levels.states.rows.find((r) => r.key === s.abbr);
    const gostergeler = {};
    for (const f of levels.states.fields) {
      if (f.format === "text" || !fin(row?.v[f.key])) continue;
      gostergeler[f.key] = { ad: f.label, deger: round(row.v[f.key]), birim: unitOf(f), sira: rankOf(f.key, s.abbr) };
    }
    const share = (parts, labels, valueKey) => Object.entries(parts || {}).filter(([, v]) => fin(v) && v > 0).sort((a, b) => b[1] - a[1])
      .map(([k, v], _, all) => ({ ad: labels?.[k] || k, [valueKey]: v, pay: round(v / all.reduce((p, q) => p + q[1], 0)) }));
    // A file that fails to load leaves its part of the profile empty; the rest still answers.
    const [wonders, infra, quakes, trade] = await Promise.all(["wonders", "infrastructure", "earthquakes", "trade"].map((n) => ctx.load(n).catch(() => null)));
    const here = (x) => x.state === s.abbr;
    const types = new Map((ctx.resources?.types || []).map((x) => [x.id, x.name]));
    const q = quakes?.states?.[s.abbr];
    const ilceler = levels.counties.rows.filter((r) => rowPlate(r) === s.abbr).sort((a, b) => (b.v.population || 0) - (a.v.population || 0));
    return ok({
      ad: s.name, plaka: s.abbr, sira_notu: "sira: 81 il içinde büyükten küçüğe (1 = en yüksek değer)", gostergeler,
      gsyh_faaliyet_kollari: share(s.gdp_by_industry, nation.gdp_industries, "tl"),
      sigortali_calisanlar_sektorler: share(s.jobs, nation.industries, "kisi").slice(0, 8),
      universiteler: s.universities ? { sayi: s.universities.count, ogrenci: s.universities.students } : {},
      enerji: s.energy ? { haritadaki_kurulu_guc_mw: s.energy.total, not: s.energy.note } : {},
      santraller: (ctx.resources?.items || []).filter(here).map((x) => ({ ad: x.name, tur: types.get(x.type) || x.type, kurulu_guc_mw: x.value })),
      simge_yerler: (wonders?.wonders || []).filter(here).map((x) => ({ ad: x.name, tur: x.rule === "unesco" ? "UNESCO Dünya Mirası" : x.rule === "national_park" ? "Millî park" : "Üniversite" })),
      limanlar: (infra?.ports || []).filter(here).map((x) => ({ ad: x.name, ton: x.tons, yil: x.year })),
      havalimanlari: (infra?.airports || []).filter(here).map((x) => ({ ad: x.name, yolcu: x.passengers, yil: x.year })),
      ilce_sayisi: ilceler.length,
      en_buyuk_ilceler: ilceler.slice(0, 5).map((r) => ({ ad: r.name, nufus: r.v.population })),
      depremler: q ? { buyukluk_5_ve_uzeri: q.m5, buyukluk_6_ve_uzeri: q.m6, buyukluk_7_ve_uzeri: q.m7, en_buyuk: q.max, son_5_ve_uzeri: q.last } : {},
      en_buyuk_goc_akislari: (trade?.routes || []).filter((r) => r.a === s.abbr || r.b === s.abbr).slice(0, 3).map(route),
    });
  }

  // --- depremler, yerler, goc_akislari ---------------------------------------------------------------------------
  async function earthquakes(input) {
    const data = await ctx.load("earthquakes");
    const col = Object.fromEntries(data.events.columns.map((c, k) => [c, k]));
    let rows = data.events.rows;
    if (input.il != null) {
      const s = il(input.il);
      if (!s) return noIl(input.il);
      rows = rows.filter((r) => r[col.state] === s.abbr);
    }
    const year = (r) => +String(r[col.t]).slice(0, 4);
    if (input.en_az_buyukluk != null) rows = rows.filter((r) => r[col.mag] >= input.en_az_buyukluk);
    if (input.yil_baslangic != null) rows = rows.filter((r) => year(r) >= input.yil_baslangic);
    if (input.yil_bitis != null) rows = rows.filter((r) => year(r) <= input.yil_bitis);
    const sorted = [...rows].sort(input.sirala === "tarih"
      ? (a, b) => String(b[col.t]).localeCompare(String(a[col.t]), "tr")
      : (a, b) => b[col.mag] - a[col.mag] || String(b[col.t]).localeCompare(String(a[col.t]), "tr"));
    return ok({
      eslesen: rows.length,
      satirlar: sorted.slice(0, input.limit ?? 10).map((r) => ({ tarih: r[col.t], buyukluk: r[col.mag], derinlik_km: r[col.depth], il: plateName.get(r[col.state]) || "" })),
      kural: data.rules?.events || "", kapsam: data.vintage?.usgs || "",
    });
  }

  async function places(input) {
    let s = null;
    if (input.il != null) {
      s = il(input.il);
      if (!s) return noIl(input.il);
    }
    const name = (plate) => plateName.get(plate) || "";
    let rows, kaynak;
    if (input.tur === "santral") {
      const types = new Map((ctx.resources?.types || []).map((x) => [x.id, x.name]));
      rows = (ctx.resources?.items || []).map((x) => ({ plate: x.state, size: x.value, row: { ad: x.name, il: name(x.state), tur: types.get(x.type) || x.type, kurulu_guc_mw: x.value } }));
      kaynak = ctx.resources?.summary?.note || "";
    } else if (input.tur === "liman" || input.tur === "havalimani") {
      const infra = await ctx.load("infrastructure");
      rows = input.tur === "liman"
        ? infra.ports.map((x) => ({ plate: x.state, size: x.tons, row: { ad: x.name, il: name(x.state), ton: x.tons, yil: x.year } }))
        : infra.airports.map((x) => ({ plate: x.state, size: x.passengers, row: { ad: x.name, il: name(x.state), yolcu: x.passengers, yil: x.year } }));
      kaynak = infra.vintage?.[input.tur === "liman" ? "ports" : "airports"] || "";
    } else {
      const w = await ctx.load("wonders");
      const rule = { unesco: "unesco", milli_park: "national_park", universite: "university" }[input.tur];
      rows = w.wonders.filter((x) => x.rule === rule).map((x) => ({
        plate: x.state,
        size: rule === "unesco" ? -x.rank : rule === "national_park" ? x.metrics?.ha : x.metrics?.students,
        row: rule === "unesco" ? { ad: x.name, il: name(x.state), kategori: x.metrics?.category, listeye_giris_yili: x.metrics?.year }
          : rule === "national_park" ? { ad: x.name, il: name(x.state), hektar: x.metrics?.ha, ilan_tarihi: x.metrics?.declared }
          : { ad: x.name, il: name(x.state), ogrenci: x.metrics?.students, tur: x.metrics?.type },
      }));
      kaynak = w.vintage?.[{ unesco: "unesco", milli_park: "parks", universite: "universities" }[input.tur]] || "";
    }
    if (s) rows = rows.filter((x) => x.plate === s.abbr);
    rows.sort((a, b) => (b.size ?? -Infinity) - (a.size ?? -Infinity));
    return ok({ tur: input.tur, eslesen: rows.length, satirlar: rows.slice(0, input.limit ?? 20).map((x) => x.row), kaynak });
  }

  const route = (r) => {
    const a = plateName.get(r.a) || r.a, b = plateName.get(r.b) || r.b;
    return { iller: [a, b], kisi: r.people, yonler: { [`${a} → ${b}`]: r.a_to_b, [`${b} → ${a}`]: r.b_to_a }, uzaklik_km: r.dist_km };
  };
  async function migration(input) {
    const data = await ctx.load("trade");
    let rows = data.routes;
    if (input.il != null) {
      const s = il(input.il);
      if (!s) return noIl(input.il);
      rows = rows.filter((r) => r.a === s.abbr || r.b === s.abbr);
    }
    rows = [...rows].sort((a, b) => b.people - a.people);
    return ok({ eslesen: rows.length, satirlar: rows.slice(0, input.limit ?? 10).map(route), kural: data.rule || "", kaynak: data.vintage || "" });
  }

  // --- haritada_goster -------------------------------------------------------------------------------------------
  function showOnMap(input) {
    const plates = [], shown = [], missing = [];
    for (const ref of input.iller) {
      const s = il(ref);
      if (!s) missing.push(ref);
      else if (!plates.includes(s.abbr)) { plates.push(s.abbr); shown.push(s.name); }
    }
    const action = { type: "map", states: plates };
    let lensName = null;
    if (input.mercek != null) {
      if (input.mercek === "yok") action.lens = null;
      else {
        const lens = (ctx.lenses || []).find((l) => l.id === input.mercek);
        if (!lens) return fail(`"${input.mercek}" adında bir mercek yok. Var olanlar: ${(ctx.lenses || []).map((l) => l.id).join(", ")}.`);
        action.lens = lens.id;
        lensName = lens.name;
      }
    }
    const done = ctx.act(action) !== false;
    return ok({ gosterilen: shown, bulunamayan: missing, ...(lensName ? { mercek: lensName } : {}), ...(done ? {} : { not: "Harita şu anda güncellenemedi." }) });
  }

  const RUN = { tablo_sorgula: table, il_profili: profile, depremler: earthquakes, yerler: places, goc_akislari: migration, haritada_goster: showOnMap };

  async function run(name, input) {
    const def = TOOLS.find((x) => x.name === name);
    if (!def) return fail(`"${name}" adında bir araç yok.`);
    const problems = checkInput(def.input_schema, input);
    if (problems.length) return fail(`Girdi hatalı: ${problems.join("; ")}.`);
    try {
      return await RUN[name](input);
    } catch (err) {
      return fail(`Veri okunamadı (${err?.message || err}).`);
    }
  }

  // --- the system prompt -----------------------------------------------------------------------------------------
  // Built once and never changed: the API caches it by its exact bytes, and a thinking block the model returns is
  // tied to the prompt it was written under.
  let prompt = null;
  function system() {
    if (prompt) return prompt;
    const fieldList = (id) => levels[id].fields.filter((f) => f.key !== "name" && f.format !== "text")
      .map((f) => `${f.key} (${f.label}${f.format === "pct" || f.format === "signed" ? ", oran" : f.unit ? `, ${f.unit}` : ""})`).join("; ");
    const n = nation.nation || {};
    prompt = [
      "Sen turco.land'in veri asistanısın. turco.land, Türkiye'yi gerçek kamu verileriyle bir strateji oyunu haritası gibi gösteren bir sitedir; ziyaretçi sana Türkiye'nin illeri, şehirleri ve ilçeleri hakkında soru sorar.",
      "",
      "Nasıl çalışırsın",
      "- Sayıları araçlardan al; ezberden sayı verme. Sıralama, toplam ve ortalama için tablo_sorgula'nın sıraladığı satırları ve \"ozet\" alanını kullan, kendin toplama.",
      "- Bir şey verilerde yoksa bunu açıkça söyle ve eldeki en yakın göstergeyi öner. Verilerde olmayanlar: gelir, kira, konut fiyatı ve işsizlik; seçim ve siyaset, askerî konular, etnik köken, dil ve din.",
      "- Yanıtın belirli illerle ilgiliyse haritada_goster ile onları haritada işaretle; soru bir merceğin gösterdiği konuysa merceği de aç.",
      "- Türkçe yaz ve sayıları Türkçe biçimde ver: 1.234,5, %12,3, ₺1,2 milyar. Kısa ve net ol; işe yarıyorsa küçük bir tablo ya da madde listesi kullan, başlık kullanma.",
      "- Araçlardan oranlar 0–1 arası gelir (0,102 = %10,2), net göç hızı binde (‰) olarak gelir, para değerleri Türk lirasıdır (cari fiyatlarla).",
      "- Verinin dönemini ve kaynağını yanıtta bir kez belirt. \"Sigortalı çalışan\" yalnızca SGK 4/1-a kapsamındakilerdir; toplam istihdam değildir.",
      "",
      "tablo_sorgula için tablolar ve gösterge anahtarları",
      `- iller (81 il): ${fieldList("states")}`,
      `- sehirler (141 şehir: il merkezleri ve nüfusu 100 bini aşan bazı ilçe merkezleri; il merkezlerinin sayıları il genelidir): ${fieldList("metros")}`,
      `- ilceler (973 ilçe): ${fieldList("counties")}`,
      "",
      "Öteki araçlar",
      "- il_profili: bir ilin her şeyi (sıralar, faaliyet kolları, üniversiteler, santraller, limanlar, havalimanları, simge yerler, ilçeler, depremler, göç).",
      "- depremler: 1900'den bugüne 4 ve üzeri büyüklükteki depremler (USGS).",
      `- yerler: ${PLACE_KINDS.join(", ")}.`,
      "- goc_akislari: iller arası en büyük göç akışları.",
      `- haritada_goster mercekleri: ${(ctx.lenses || []).map((l) => `${l.id} (${l.name})`).join(", ")}.`,
      "",
      "Türkiye geneli",
      `- Nüfus ${int(n.population)}; sigortalı çalışan ${int(n.employed)}; GSYH ${money(n.gdp)} (${n.gdp_year}); kişi başına GSYH ₺${int(n.gdp_per_capita)}.`,
      `- Dönem ve kaynak: ${nation.vintage}; ${nation.gdp_vintage}. Nüfus ve göç TÜİK'ten, çalışan sayıları SGK'den, arazi örtüsü ESA WorldCover'dan gelir.`,
    ].join("\n");
    return prompt;
  }

  return { tools: TOOLS, run, system };
}
