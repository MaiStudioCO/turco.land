// The advisors' data model: three "levels" (İller, Şehirler, İlçeler; ids states, metros, counties) of
// rows with typed fields, plus the links
// between rows and the hex map (row → highlight, cell → row). Built once from app.data (counties.json optional).
//
//   level = {id, label, noun, rows: [row], fields: [field], field(key), value(row, key),
//            highlight(rows, opts) → app.state.highlight, rowAtCell(cell) → row | null, focus(row), byKey: Map}
//   row   = {key, name, sub, level, ref, v: {fieldKey: value}}
//   field = {key, label, format, unit, higher_is, source, description, lens?, group, derived?}
import { fin, ratio } from "./util.js";
import { frameBox } from "./frame.js";

// District (ilçe) columns with a map lens of their own.
const COUNTY_LENS = { density: "density", growth: "growth", forest: "forest", crop: "farmland", developed: "developed" };
// District measures rolled up to provinces and cities: density = Σ people ÷ Σ land; land shares area-weighted.
const ROLLUP = ["density", "forest", "crop", "developed"];
const LAND_KEYS = ["forest", "crop", "grass", "shrub", "wetland", "developed"];
export const LAND_LABEL = {
  forest: "Orman", crop: "Tarım alanı", grass: "Bozkır ve otlak", shrub: "Çalılık ve maki", wetland: "Sulak alan", developed: "Yapılaşma",
};
export const LAND_COLOR = {
  forest: "#3f7a3a", crop: "#d2c457", grass: "#b9b06a", shrub: "#c9a874", wetland: "#4f9a86", developed: "#9a8f9e",
};
export { LAND_KEYS };

export function buildData(app) {
  const { cities = [], states = [], nation = {}, counties, resources, sources = [] } = app.data;
  const w = app.w;
  const grid = w.grid;
  const owner = w.raw.owner;
  const countyOf = w.raw.county || [];
  const n = grid.size;

  // --- cell indexes ---------------------------------------------------------------------------------------------
  const stateCells = new Map();
  const countyCells = new Map();
  for (let i = 0; i < n; i++) {
    const o = owner[i];
    if (!(o >= 0)) continue;
    if (!stateCells.has(o)) stateCells.set(o, []);
    stateCells.get(o).push(i);
    const c = countyOf[i];
    if (c >= 0) {
      if (!countyCells.has(c)) countyCells.set(c, []);
      countyCells.get(c).push(i);
    }
  }
  // cell → metro: footprints, smaller metros first so a bigger metro's majority wins; then every city's own cell.
  const cellMetro = new Map();
  for (let k = cities.length - 1; k >= 0; k--) for (const cell of cities[k].footprint || []) cellMetro.set(cell, cities[k]);
  for (const c of cities) if (c.cell != null) cellMetro.set(c.cell, c);

  const srcTitle = new Map(sources.map((s) => [s.id, s]));
  const nat = nation.nation || {};
  const vintage = nation.vintage || "TÜİK ADNKS";
  const countyVintage = counties?.vintage || "TÜİK ADNKS";
  const stateByPlate = new Map((Array.isArray(states) ? states : []).map((s) => [s.fips, s]));

  // --- fields ---------------------------------------------------------------------------------------------------
  const F = (key, label, format, o = {}) => ({ key, label, format, unit: o.unit || null, higher_is: o.higher_is || "neutral", source: o.source || "", description: o.description || "", lens: o.lens || null, group: o.group || "Ekonomi", derived: !!o.derived });
  const yrs = (nat.growth_years || []).join("–");
  const econFields = () => [
    F("population", "Nüfus", "int", { unit: "kişi", source: "tuik_adnks_yas", group: "Nüfus", description: `Yerleşik nüfus (${vintage}).`, lens: "density" }),
    F("growth", "Nüfus artışı", "signed", { unit: "nüfus değişimi", source: "tuik_adnks_yas", group: "Nüfus", description: `Nüfus değişimi ${yrs} (TÜİK ADNKS, bugünkü sınırlarla).` }),
    F("gdp", "GSYH", "money", { unit: "₺ / yıl", source: "tuik_il_gsyh", description: `${nation.gdp_vintage || "TÜİK il GSYH"}: cari fiyatlarla gayrisafi yurt içi hasıla.` }),
    F("gdp_pc", "Kişi başına GSYH", "try", { unit: "₺ / kişi", higher_is: "good", source: "tuik_il_gsyh", description: "İl GSYH'si ÷ aynı yılın il nüfusu (şehirlerde ilin değeri).", lens: "gdp_pc" }),
    F("employed", "Sigortalı çalışan", "int", { unit: "SGK 4/1-a sigortalı", source: "sgk_yillik", description: "SGK 4/1-a sigortalı çalışanlar, iş yerinin bulunduğu ile göre (memurlar, esnaf ve çiftçiler hariç)." }),
    F("emp_rate", "Sigortalı çalışanların nüfusa oranı", "pct", { unit: "nüfusa oranı", higher_is: "good", source: "sgk_yillik", description: "SGK 4/1-a sigortalı çalışanlar ÷ nüfus.", derived: true }),
    ...(nation.yields || []).filter((y) => y.unit !== "usd" && y.unit !== "try").map((y) => F(`y_${y.key}`, `${y.label} (çalışan)`, "int", { unit: "çalışan", source: "sgk_yillik", group: "Verimler", description: y.description })),
  ];
  const provinceFields = () => [
    F("median_age", "Ortanca yaş", "years", { unit: "yaş", source: "tuik_nip", group: "Nüfus", description: "İl nüfusunun ortanca yaşı (TÜİK NIP).", lens: "age" }),
    F("net_migration_rate", "Net göç hızı", "permille", { unit: "‰", source: "tuik_nip", group: "Nüfus", description: "İlin aldığı ve verdiği iç göç farkının nüfusa oranı, binde (TÜİK NIP).", lens: "migration" }),
    F("household_size", "Hanehalkı büyüklüğü", "dec1", { unit: "kişi", source: "tuik_nip", group: "Nüfus", description: "Hanehalkı başına ortalama kişi sayısı (TÜİK NIP).", lens: "household" }),
  ];
  const rollupFields = () => counties ? ROLLUP.map((k) => {
    const f = counties.fields.find((x) => x.key === k);
    if (!f) return null;
    return F(k, f.label, f.format, {
      unit: f.unit, higher_is: f.higher_is, source: f.source || "tuik_adnks_ilce", group: groupOf(k), lens: COUNTY_LENS[k],
      description: k === "density" ? `İlçelerin toplam nüfusu ÷ toplam yüzölçümü (${countyVintage}).`
        : `${f.description} İlçe değerlerinin alan ağırlıklı ortalaması.`,
      derived: true,
    });
  }).filter(Boolean) : [];

  // --- roll-ups from districts (ilçeler) ------------------------------------------------------------------------
  const roll = { states: new Map(), metros: new Map() };
  const cRows = [];
  if (counties) {
    const col = Object.fromEntries(counties.columns.map((k, j) => [k, j]));
    counties.rows.forEach((r, i) => cRows.push({ r, i }));
    const add = (map, key, r) => {
      if (key == null) return;
      let a = map.get(key);
      if (!a) map.set(key, (a = { pop: 0, land: 0, s: {}, wt: {} }));
      const pop = r[col.population], land = r[col.land_km2];
      if (fin(pop)) a.pop += pop;
      if (fin(land)) a.land += land;
      for (const k of ROLLUP) {
        if (k === "density" || col[k] == null) continue;
        const v = r[col[k]];
        if (fin(v) && fin(land) && land > 0) {
          a.s[k] = (a.s[k] || 0) + v * land;
          a.wt[k] = (a.wt[k] || 0) + land;
        }
      }
    };
    for (const { r } of cRows) {
      add(roll.states, r[col.state], r);
      add(roll.metros, r[col.cbsa], r);
    }
  }
  const rolled = (map, key) => {
    const a = map.get(key);
    const out = {};
    if (!a) return out;
    out.density = a.land > 0 ? a.pop / a.land : null;
    out.land_km2 = a.land || null;
    for (const k of ROLLUP) if (k !== "density") out[k] = a.wt[k] ? a.s[k] / a.wt[k] : null;
    return out;
  };

  // A city's figures are its province's (il geneli); GDP per person is the province's same-year figure.
  const econValues = (o, province) => ({
    population: o.population ?? null,
    growth: o.growth ?? null,
    gdp: o.gdp ?? o.yields?.gold ?? null,
    gdp_pc: province?.gdp_per_capita ?? o.gdp_per_capita ?? null,
    employed: o.employed ?? null,
    emp_rate: ratio(o.employed, o.population),
    ...Object.fromEntries((nation.yields || []).filter((y) => y.unit !== "usd" && y.unit !== "try").map((y) => [`y_${y.key}`, o.yields?.[y.key] ?? null])),
  });
  const provinceValues = (p) => ({
    median_age: p?.median_age ?? null, net_migration_rate: p?.net_migration_rate ?? null, household_size: p?.household_size ?? null,
  });

  // --- resources by place ---------------------------------------------------------------------------------------
  const items = resources?.items || [];
  const typeById = new Map((resources?.types || []).map((t) => [t.id, t]));
  const mwByMetro = new Map();
  items.forEach((it) => {
    if (typeById.get(it.type)?.unit !== "MW" || !fin(it.value) || !it.cbsa) return;
    mwByMetro.set(it.cbsa, (mwByMetro.get(it.cbsa) || 0) + it.value);
  });

  // --- provinces (states) ---------------------------------------------------------------------------------------
  const stateRows = (Array.isArray(states) ? states : []).map((s, idx) => ({
    key: s.abbr, name: s.name, sub: s.abbr, level: "states", ref: idx,
    v: {
      name: s.name, abbr: s.abbr, ...econValues(s, s), ...provinceValues(s), ...rolled(roll.states, s.abbr),
      ...Object.fromEntries(LAND_KEYS.map((k) => [`land_${k}`, s.land?.[k] ?? null])),
      energy_mw: s.energy ? s.energy.total : null,
    },
  }));
  const landFields = LAND_KEYS.map((k) => F(`land_${k}`, LAND_LABEL[k], "pct", { unit: "arazi örtüsündeki pay", source: "worldcover", group: "Coğrafya", description: `İl genelinde ${LAND_LABEL[k].toLocaleLowerCase("tr")} payı (ESA WorldCover, altıgenlerin ortalaması).`, lens: k === "forest" ? "forest" : k === "developed" ? "developed" : k === "crop" ? "farmland" : null }));
  const energyField = F("energy_mw", "Haritadaki kurulu güç", "mw", { unit: "MW, haritadaki santraller", source: "wri_gppd", group: "Enerji", description: "Kaynak olarak haritalanan santrallerin kurulu gücü (her tür kendi eşiğinin üstünde): toplam kurulu güç değildir." });
  const states_ = makeLevel({
    id: "states", label: "İller", noun: "il",
    rows: stateRows,
    fields: [F("name", "İl", "text", { group: "Ad" }), ...econFields(), ...provinceFields(), ...rollupFields(), F("land_km2", "Alan", "km2", { unit: "km²", source: "hdx_cod_ab", group: "Coğrafya", derived: true }), ...landFields, energyField],
    highlight: (rows) => ({ states: new Set(rows.map((r) => r.ref)) }),
    rowAtCell: (cell) => (owner[cell] >= 0 ? stateRows[owner[cell]] || null : null),
    focus: (row) => app.selectState(row.ref, { fly: true }),
    cellsOf: (row) => stateCells.get(row.ref) || [],
  });

  // --- cities and towns (metros) --------------------------------------------------------------------------------
  const metroRows = cities.map((c) => {
    const prov = stateByPlate.get((c.states || [])[0]) || null;
    const town = c.kind === "town";
    const provName = prov?.name || (c.states || []).join("–");
    return {
      // An il merkezi shares its province's name ("İstanbul"): the suffix is shown only when it adds something.
      key: c.id, name: c.name, sub: provName === c.name ? "" : provName, level: "metros", ref: c,
      v: {
        name: c.name, states: prov?.name || (c.states || []).join("–"), kind: town ? "İlçe merkezi" : "İl merkezi",
        ...(town ? { population: c.population ?? null, growth: c.growth ?? null } : { ...econValues(c, prov), ...provinceValues(prov) }),
        ...rolled(roll.metros, c.id), energy_mw: mwByMetro.get(c.id) ?? 0,
      },
    };
  });
  const metroByCity = new Map(metroRows.map((r) => [r.ref, r]));
  const metros = makeLevel({
    id: "metros", label: "Şehirler", noun: "şehir",
    rows: metroRows,
    fields: [F("name", "Şehir", "text", { group: "Ad" }), F("states", "İl", "text", { group: "Ad" }), F("kind", "Tür", "text", { group: "Ad", description: "İl merkezi (sayıları il geneli) ya da 100.000'den kalabalık ilçe merkezi (yalnızca nüfus)." }), ...econFields(), ...provinceFields(), ...rollupFields(), F("land_km2", "Alan", "km2", { unit: "km²", source: "hdx_cod_ab", group: "Coğrafya", derived: true }), energyField],
    highlight: (rows, o = {}) => {
      const cells = new Set();
      for (const r of rows) for (const c of r.ref.footprint || [r.ref.cell]) cells.add(c);
      return { cells, cities: rows.length <= (o.ringMax ?? 30) ? new Set(rows.map((r) => r.key)) : undefined };
    },
    rowAtCell: (cell) => { const c = cellMetro.get(cell); return c ? metroByCity.get(c) : null; },
    focus: (row) => app.selectCity(row.ref, { fly: true }),
    cellsOf: (row) => row.ref.footprint || [row.ref.cell],
  });

  // --- counties ---------------------------------------------------------------------------------------------------
  let counties_ = null;
  if (counties) {
    const cols = counties.columns;
    const cityName = new Map(cities.map((c) => [c.id, c.name]));
    const countyRows = cRows.map(({ r, i }) => {
      const v = {};
      cols.forEach((k, j) => (v[k] = r[j]));
      v.metro = v.cbsa ? cityName.get(v.cbsa) || null : null;
      const plate = v.state;
      v.state = stateByPlate.get(plate)?.name || plate;
      return { key: v.geoid, name: v.name, full: v.name, sub: v.state, plate, level: "counties", ref: i, v };
    });
    // counties.json rows follow world.json counties; map by geoid anyway in case they ever diverge.
    const worldIdx = new Map((w.raw.counties || []).map((c, k) => [c.geoid, k]));
    for (const row of countyRows) row.ref = worldIdx.get(row.key) ?? row.ref;
    const rowByWorld = new Map(countyRows.map((r) => [r.ref, r]));
    // Districts smaller than a hex own no cell: counties.json `cell` (their representative hex) stands in.
    const cellsOfRow = (r) => countyCells.get(r.ref) || (Number.isInteger(r.v.cell) ? [r.v.cell] : []);
    const fields = counties.fields.filter((f) => f.key !== "cbsa" && f.key !== "geoid" && f.key !== "cell").map((f) => ({
      // counties.json keeps lens formats ("pct"); a change reads better signed in tables (+%1,6).
      ...F(f.key, f.label, f.key === "growth" ? "signed" : f.format, { unit: f.unit, higher_is: f.higher_is, source: f.source, description: f.description, lens: COUNTY_LENS[f.key], group: groupOf(f.key) }),
    }));
    fields.splice(2, 0, F("metro", "Şehir", "text", { group: "Ad", description: "İlçenin bağlı olduğu şehir ya da kendisi ilçe merkeziyse o." }));
    counties_ = makeLevel({
      id: "counties", label: "İlçeler", noun: "ilçe",
      rows: countyRows, fields,
      highlight: (rows) => {
        const cells = new Set();
        for (const r of rows) for (const c of cellsOfRow(r)) cells.add(c);
        return { cells };
      },
      rowAtCell: (cell) => (countyOf[cell] >= 0 ? rowByWorld.get(countyOf[cell]) || null : null),
      focus: (row) => {
        let cells = cellsOfRow(row);
        // A district smaller than a hex owns no cell: frame its city instead, or open its province.
        if (!cells.length && row.v.cbsa) cells = cities.find((c) => c.id === row.v.cbsa)?.footprint || [];
        if (!cells.length) return app.selectState(row.plate, { fly: true });
        let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
        for (const c of cells) {
          const x = grid.cx(c), y = grid.cy(c);
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
        const R = grid.R * 6;
        frameBox(app, { x0: x0 - R, y0: y0 - R, x1: x1 + R, y1: y1 + R }, { pad: 24, maxScale: 2.4 });
      },
      cellsOf: (row) => cellsOfRow(row),
    });
  }

  const countiesOffMap = counties_ ? counties_.rows.filter((r) => !counties_.cellsOf(r).length).length : 0; // no hex, not even a stand-in
  // Türkiye's GSYH per person in the GSYH's own year: ΣGSYH ÷ Σ(il GSYH ÷ il kişi başına), the same-year population
  // (nation.json's GSYH is 2024 while its population is 2025).
  const pcRows = (Array.isArray(states) ? states : []).filter((s) => fin(s.gdp) && fin(s.gdp_per_capita) && s.gdp_per_capita > 0);
  const pcPop = pcRows.reduce((a, s) => a + s.gdp / s.gdp_per_capita, 0);
  const natGdpPc = fin(nat.gdp_per_capita) ? nat.gdp_per_capita : pcPop > 0 ? pcRows.reduce((a, s) => a + s.gdp, 0) / pcPop : ratio(nat.gdp, nat.population);
  return {
    app, nation, nat, natGdpPc, vintage, countyVintage, countiesOffMap,
    levels: { states: states_, metros, counties: counties_ },
    stateCells, countyCells, cellMetro, metroByCity,
    items, typeById,
    source: (id) => srcTitle.get(id) || null,
  };
}

/** A district name for tight spaces: Turkish ilçe names need no shortening. */
export function shortCounty(name) {
  return String(name || "");
}

function groupOf(k) {
  if (["population", "density", "median_age", "growth"].includes(k)) return "Nüfus";
  if (["forest", "crop", "developed", "land_km2"].includes(k)) return "Coğrafya";
  if (["name", "state", "metro"].includes(k)) return "Ad";
  return "Diğer";
}

function makeLevel(def) {
  const fieldByKey = new Map(def.fields.map((f) => [f.key, f]));
  const byKey = new Map(def.rows.map((r) => [r.key, r]));
  return {
    ...def,
    byKey,
    field: (k) => fieldByKey.get(k) || null,
    value: (row, k) => row.v[k] ?? null,
    numericFields: () => def.fields.filter((f) => f.format !== "text"),
    /** Add fields after the fact (optional files that load on demand); a key already present is skipped. */
    addFields(list) {
      for (const f of list) {
        if (fieldByKey.has(f.key)) continue;
        def.fields.push(f);
        fieldByKey.set(f.key, f);
      }
    },
  };
}

// --- fields from files that load on demand ------------------------------------------------------------------------
// extendData(data, names) loads the named files (districts, citizens) through app.loadData and adds their
// columns to the levels once per data model. Missing files (null) add nothing. Returns the loaded files by name.
const F4 = (key, label, format, o = {}) => ({ key, label, format, unit: o.unit || null, higher_is: o.higher_is || "neutral", source: o.source || "", description: o.description || "", lens: o.lens || null, group: o.group || "Diğer", derived: !!o.derived });

export async function extendData(data, names) {
  const app = data.app;
  const files = Object.fromEntries(await Promise.all(names.map(async (n) => [n, await app.loadData(n).catch(() => null)])));
  data.extended ??= new Set();
  for (const n of names) {
    if (data.extended.has(n) || !files[n]) continue;
    data.extended.add(n);
    try {
      if (n === "districts") extendDistricts(data, files[n]);
      if (n === "citizens") extendCitizens(data, files[n]);
    } catch (err) {
      console.error(`advisors: could not add the ${n} columns`, err); // copy-ok: developer error
    }
  }
  return files;
}

function extendDistricts(data, d) {
  const { metros } = data.levels;
  const cat = new Map((d.catalog || []).map((c) => [c.id, c]));
  const vint = d.vintage || "SGK";
  metros.addFields([
    F4("city_type", "Şehir rozeti", "text", { source: "sgk_yillik", group: "Semtler", description: `Şehrin rozeti (${vint}). Boş değer, semt oluşturma ölçütlerini karşılayan sektör grubu bulunmadığını gösterir (çok yönlü ekonomi).` }),
    F4("districts", "Semtler", "text", { source: "sgk_yillik", group: "Semtler", description: `İlin ölçütleri karşıladığı semtler, uzmanlaşma sırasına göre. ${d.rule?.text || ""}` }),
    F4("n_districts", "Semt sayısı", "int", { source: "sgk_yillik", group: "Semtler", description: "Ölçütleri karşılayan semt sayısı (en çok 4)." }),
    F4("top_industry", "En çok uzmanlaşılan sektör", "text", { source: "sgk_yillik", group: "Semtler", description: "En az 500 çalışanı bulunan NACE bölümleri arasında uzmanlaşma katsayısı en yüksek olan bölüm." }),
    F4("top_lq", "Uzmanlaşma katsayısı", "lq", { unit: "× Türkiye payı", source: "sgk_yillik", group: "Semtler", description: "En çok uzmanlaşılan sektörün ildeki çalışan payı ÷ Türkiye payı." }),
  ]);
  for (const r of metros.rows) {
    const c = d.cities?.[r.key];
    const top = c?.top?.[0];
    Object.assign(r.v, {
      city_type: c?.badge?.label ?? null,
      districts: c ? (c.districts || []).map((x) => cat.get(x.id)?.name || x.id).join(", ") || null : null,
      n_districts: c ? (c.districts || []).length : null,
      top_industry: top ? d.industries?.[top.division]?.title || top.division : null,
      top_lq: top?.lq ?? null,
    });
  }
}

// Citizens: a few telling shares of each row (the City View draws the whole mix as figures).
const CZ = [
  ["workforce", "maker", "Sanayi çalışanları"], ["workforce", "service", "Ticaret ve hizmet çalışanları"],
  ["workforce", "engineer", "Bilişim, mesleki ve bilimsel faaliyetlerde çalışanlar"], ["workforce", "healer", "Sağlık çalışanları"],
  ["workforce", "farmer", "Tarım çalışanları"], ["workforce", "builder", "İnşaat çalışanları"],
  ["age", "child", "Çocuklar (0–14)"], ["age", "young", "Gençler (15–29)"], ["age", "elder", "65 yaş ve üstü"],
  ["education", "university", "Üniversite mezunları"], ["education", "graduate", "Lisansüstü mezunları"],
  ["nativity", "other_province", "Başka ile kayıtlı"],
];
function extendCitizens(data, cz) {
  const { metros } = data.levels;
  const vint = cz.vintage || "TÜİK";
  const label = new Map(Object.entries(cz.groups || {}).flatMap(([row, list]) => list.map((g) => [`${row}.${g.key}`, g.label])));
  const grp = { workforce: "Şehir halkı: çalışma alanları", age: "Şehir halkı: yaş", education: "Şehir halkı: eğitim", nativity: "Şehir halkı: nüfusa kayıtlı olunan il" };
  metros.addFields([
    ...CZ.map(([row, key, lbl]) => F4(`cz_${key}`, lbl, "pct", {
      unit: "payı", source: row === "workforce" ? "sgk_yillik" : "tuik_adnks_yas", group: grp[row],
      description: `${label.get(`${row}.${key}`) || lbl}: payı (${vint}). Boş: bu tablo yayımlanmamış.`,
    })),
    F4("cz_degree", "Yükseköğretim mezunu", "pct", { unit: "15 yaş ve üstü", source: "tuik_egitim", group: grp.education, description: "15 yaş ve üstü nüfusta ön lisans, lisans veya lisansüstü eğitim mezunlarının payı (TÜİK)." }),
    F4("cz_specialist", "En çok öne çıkan grup", "text", { source: "tuik_adnks_yas", group: "Şehir halkı", description: `Türkiye payına göre en çok öne çıkan grup (en az 1,5 katı). ${cz.rule?.text || ""}` }),
  ]);
  for (const r of metros.rows) {
    const c = cz.cities?.[r.key];
    for (const [row, key] of CZ) r.v[`cz_${key}`] = c?.[row]?.shares?.[key] ?? null;
    r.v.cz_degree = c?.education?.university_plus ?? null;
    const sp = (c?.specialists || []).find((x) => x.ratio >= 1);
    r.v.cz_specialist = sp ? `${label.get(`${sp.row}.${sp.key}`) || sp.key} ×${sp.ratio.toFixed(1).replace(".", ",")}` : null;
  }
}

/** The highlight for a set of rows of one level, with defaults (gold outline, other land dimmed when asked). */
export function rowsHighlight(level, rows, opts = {}) {
  if (!level || !rows || !rows.length) return null;
  const one = rows.length === 1 ? rows[0] : null;
  const label = opts.label ?? (one ? (one.level === "states" ? one.name : `${one.full || one.name}${one.sub ? `, ${one.sub}` : ""}`) : "");
  return { ...level.highlight(rows, opts), dimOthers: !!opts.dim, color: opts.color, label };
}
