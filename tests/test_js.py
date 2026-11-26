"""Browser modules run in Node (pure functions only): Turkish formatting, search folding, tooltips, advisor data."""

import json
import shutil
import unittest
from pathlib import Path

from node_harness import js_url, run_node

ROOT = Path(__file__).resolve().parents[1]


def js_json(code: str):
    """Run module code that ends by printing one JSON value; return it parsed."""
    return json.loads(run_node(code).strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class FormatTest(unittest.TestCase):
    def test_node_harness_formats(self):
        out = run_node(f'import {{ int }} from "{js_url("format.js")}"; console.log(int(1234));')
        self.assertEqual(out.strip(), "1.234")


    def test_formats(self):
        out = js_json(f"""
            import {{ pct, money, lira, int }} from "{js_url("format.js")}";
            import {{ signedPct }} from "{js_url("ext/advisors/core/fmt.js")}";
            console.log(JSON.stringify([pct(0.123), pct(-0.012), money(1234567), lira(1234567), signedPct(0.012),
              signedPct(-0.012), pct(null), money(null), lira(null), int(null), signedPct(null)]));""")
        self.assertEqual(out, ["%12,3", "−%1,2", "₺1,2 mn", "₺1.234.567", "+%1,2", "−%1,2", "–", "–", "–", "–", "–"])

    def test_banner_growth_is_turkish(self):
        out = js_json(f"""
            import {{ growthLabel }} from "{js_url("render/banners.js")}";
            console.log(JSON.stringify([growthLabel(0.0189), growthLabel(-0.0204), growthLabel(0), growthLabel(null)]));""")
        self.assertEqual(out, ["+%1,9", "−%2,0", "+%0,0", ""])

    def test_no_thousand_of_a_unit(self):
        out = js_json(f"""
            import {{ compact, popShort }} from "{js_url("format.js")}";
            import {{ count3 }} from "{js_url("ext/advisors/core/fmt.js")}";
            console.log(JSON.stringify([compact(999600), popShort(999600), count3(999999), compact(999600000), count3(999700000),
              compact(999400), popShort(999400)]));""")
        self.assertEqual(out, ["1,0 mn", "1,0 mn", "1,00 mn", "1,0 mr", "1,00 mr", "999 bin", "999 bin"])

    def test_advisor_formats(self):
        out = js_json(f"""
            import {{ fmtValue, fmtShort, count3, parseNum }} from "{js_url("ext/advisors/core/fmt.js")}";
            console.log(JSON.stringify([fmtValue("lq", 1.25), fmtValue("years", 36.4), fmtValue("float", 3.14),
              count3(1234567), fmtShort("pct", 0.123), parseNum("%12", "pct"), parseNum("1,5 mn", "int"),
              parseNum("250 bin", "int"), parseNum("₺2,5 mr", "try"), fmtValue("float", -2.6), fmtValue("permille", -2.6),
              fmtValue("permille", 4.12), fmtValue("dec1", 3.1), fmtValue("dec1", 4.8)]));""")
        self.assertEqual(out, ["×1,25", "36,4 yaş", "3,14", "1,23 mn", "%12", 0.12, 1500000, 250000, 2500000000,
                               "−2,60", "−2,6‰", "+4,1‰", "3,1", "4,8"])

    def test_lens_values(self):
        out = js_json(f"""
            import {{ formatLensValue as f }} from "{js_url("ui/lenses.js")}";
            console.log(JSON.stringify([f({{format: "pct"}}, 0.5), f({{format: "years"}}, 36.4),
              f({{format: "int", unit: "kişi / km²"}}, 1234), f({{format: "try"}}, 250000), f({{format: "pct"}}, null),
              f({{format: "float", unit: "‰", domain: [-30, 30]}}, -27), f({{format: "float", unit: "‰", domain: [-30, 30]}}, 4.1),
              f({{format: "float", unit: "kişi", domain: [2, 5]}}, 3.1)]));""")
        self.assertEqual(out, ["%50", "36,4 yaş", "1.234 /km²", "₺250 bin", "veri yok", "−27 ‰", "+4,1 ‰", "3,1 kişi"])

    def test_turkish_sort(self):
        out = js_json('console.log(JSON.stringify(["Çorum", "Zonguldak", "Ağrı", "Ordu", "Iğdır", "İzmir"]'
                      '.sort((a, b) => a.localeCompare(b, "tr"))));')
        self.assertEqual(out, ["Ağrı", "Çorum", "Iğdır", "İzmir", "Ordu", "Zonguldak"])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class SearchTest(unittest.TestCase):
    def test_fold(self):
        out = js_json(f"""
            import {{ fold }} from "{js_url("app/search.js")}";
            console.log(JSON.stringify(["İSTANBUL", "Istanbul", "istanbul", "IĞDIR", "Iğdır", "igdir", "Şanlıurfa"].map(fold)));""")
        self.assertEqual(out, ["istanbul", "istanbul", "istanbul", "igdir", "igdir", "igdir", "sanliurfa"])

    def test_query_finds_places_by_any_spelling(self):
        out = js_json(f"""
            import {{ buildIndex, query }} from "{js_url("app/search.js")}";
            import fs from "node:fs";
            const cities = JSON.parse(fs.readFileSync("../data/cities.json", "utf8"));
            const states = JSON.parse(fs.readFileSync("../data/world.json", "utf8")).states;
            const idx = buildIndex({{ cities, states }});
            console.log(JSON.stringify(["urfa", "iğdır", "IGDIR", "Igdir", "İSTANBUL", "sanliurfa", "antep"]
              .map((q) => query(idx, q)[0]?.name)));""")
        self.assertEqual(out, ["Şanlıurfa", "Iğdır", "Iğdır", "Iğdır", "İstanbul", "Şanlıurfa", "Gaziantep"])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PanelTest(unittest.TestCase):
    def test_small_sector_share_is_not_zero(self):
        out = js_json(f"""
            import {{ industries }} from "{js_url("ui/infoPanel.js")}";
            import fs from "node:fs";
            const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
            const st = rd("states").find((s) => s.abbr === "62");  // Tunceli
            console.log(JSON.stringify(industries(st, rd("nation"))));""")
        self.assertNotIn("%0<", out)  # a non-zero share never reads %0
        self.assertRegex(out, r"%0,\d")

    def test_indicator_rows(self):
        out = js_json(f"""
            import {{ indicatorRows }} from "{js_url("ui/statePanel.js")}";
            import fs from "node:fs";
            const states = JSON.parse(fs.readFileSync("../data/states.json", "utf8"));
            const n = JSON.parse(fs.readFileSync("../data/nation.json", "utf8")).nation;
            const ankara = states.find((s) => s.fips === "06");
            console.log(JSON.stringify([indicatorRows(ankara, n), indicatorRows({{ fips: "99" }}, n)]));""")
        ankara, empty = out
        self.assertEqual([r["label"] for r in ankara],
                         ["Kişi başına GSYH", "Sigortalı çalışan", "Ortanca yaş", "Net göç hızı", "Hanehalkı büyüklüğü"])
        self.assertEqual(ankara[0]["note"], "il geneli")
        self.assertTrue(ankara[0]["value"].startswith("₺"))
        self.assertRegex(ankara[2]["value"], r"^\d{2},\d yaş$")
        self.assertTrue(all(r["value"] == "–" for r in empty))


    def test_yield_reports(self):
        out = js_json(f"""
            import {{ statDefs, buildReport }} from "{js_url("ui/yieldReport.js")}";
            import fs from "node:fs";
            const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
            const data = {{ nation: rd("nation"), states: rd("states"), cities: rd("cities"), lenses: rd("lenses").lenses }};
            const pop = buildReport("population", data), gold = buildReport("gold", data);
            const ankara = data.states.find((s) => s.fips === "06");
            console.log(JSON.stringify({{
              keys: statDefs(data.nation).map((d) => d.key),
              popTowns: pop.boards.modes[0].metros.map((r) => r.ref).slice(0, 3),
              goldPer: gold.boards.modes[1].states.find((r) => r.name === "Ankara")?.value, ankaraPer: ankara.gdp_per_capita,
              goldTowns: gold.boards.modes[0].metros.length, lens: gold.lens?.id, scope: pop.boards.statesNote,
              text: JSON.stringify([pop, gold]) }}));""")
        self.assertEqual(out["keys"], ["population", "food", "production", "gold", "science", "culture"])
        self.assertTrue(all(r.startswith("TUR") for r in out["popTowns"]))  # second tab: ilçe merkezleri
        self.assertEqual(out["goldPer"], out["ankaraPer"])  # same-year GDP per person
        self.assertEqual(out["goldTowns"], 0)  # towns have no GDP: no fake zeros
        self.assertEqual(out["lens"], "gdp_pc")
        self.assertEqual(out["scope"], "")
        for word in ("United States", " metro", "Census", "U.S."):  # prose only: "metros" is a field key
            self.assertNotIn(word, out["text"])



@unittest.skipUnless(shutil.which("node"), "node not installed")
class AlmanacTest(unittest.TestCase):
    def test_almanac_pages(self):
        out = js_json(f"""
            import {{ pageTitles, renderPage, PAGES }} from "{js_url("ui/pedia.js")}";
            import fs from "node:fs";
            const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
            const data = {{ world: rd("world"), nation: rd("nation"), lenses: rd("lenses"), sources: rd("sources"),
              resources: rd("resources"), states: rd("states"), infrastructure: rd("infrastructure"), trade: rd("trade"),
              earthquakes: rd("earthquakes"), wonders: rd("wonders"), districts: rd("districts") }};
            console.log(JSON.stringify({{ titles: pageTitles(), ids: PAGES.map((p) => p.id),
              pages: Object.fromEntries(PAGES.map((p) => [p.id, renderPage(p.id, data)])) }}));""")
        self.assertEqual(out["titles"], ["Bu harita hakkında", "Verimler", "Mercekler", "Harita katmanları",
                                         "Şehirler ve semtler", "Arazi", "Veri kaynakları"])
        pages = out["pages"]
        sources = json.loads((ROOT / "web" / "data" / "sources.json").read_text())
        for s in sources:
            self.assertIn(f'id="src-{s["id"]}"', pages["sources"])
        layers = pages["layers"]
        for f, key in (("infrastructure", "roads"), ("earthquakes", "events")):
            text = json.loads((ROOT / "web" / "data" / f"{f}.json").read_text())["rules"][key]
            self.assertIn(text.replace("'", "&#39;").replace('"', "&quot;")[:60], layers)
        self.assertIn("Başkent", pages["cities"])
        for word in ("United States", "Census", "county", "metro", "Alaska"):
            self.assertNotIn(word, json.dumps(pages, ensure_ascii=False))



@unittest.skipUnless(shutil.which("node"), "node not installed")
class CityViewTest(unittest.TestCase):
    def html(self, code):
        return js_json(f"""
            import fs from "node:fs";
            const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
            const cities = rd("cities"); const city = (id) => cities.find((c) => c.id === id);
            {code}""")

    def test_citizens_rows(self):
        out = self.html(f"""
            import {{ citizensHtml }} from "{js_url("ext/cityView/citizens.js")}";
            console.log(JSON.stringify(citizensHtml({{ city: city("34") }}, rd("citizens"))));""")
        self.assertIn('data-row="workforce"', out)
        self.assertNotIn('data-row="commute"', out)
        self.assertIn("Nüfusa kayıtlı olunan il", out)
        for word in ("US ", "U.S.", "ACS", "Census", "born"):
            self.assertNotIn(word, out)

    def test_semts_have_no_empty_columns(self):
        out = self.html(f"""
            import {{ districtsHtml }} from "{js_url("ext/cityView/districts.js")}";
            console.log(JSON.stringify(districtsHtml({{ city: city("16") }}, rd("districts"))));""")
        self.assertIn("Otomotiv", out)
        for word in ("PAY", "1 YR", "Pay", "QCEW", "BLS", "metro"):
            self.assertNotIn(word, out)

    def test_town_sections_say_why_they_are_empty(self):
        out = self.html(f"""
            import {{ economy, workforce, compare }} from "{js_url("ext/cityView/screen.js")}";
            const town = cities.find((c) => c.name === "Gebze");
            const m = {{ city: town, nation: rd("nation"), peers: [], province: city("41"), cityList: cities }};
            console.log(JSON.stringify([economy(m), workforce(m), compare(m)].join("")));""")
        self.assertIn("Kocaeli", out)  # points to the il merkezi for the province figures
        for bad in ("İldeki –", " 0 şehir", "₺804", "NaN"):
            self.assertNotIn(bad, out)

    def test_every_citizen_key_has_a_figure_and_a_colour(self):
        out = self.html(f"""
            import {{ citizenKind, CITIZEN_ROWS }} from "{js_url("render/art/people.js")}";
            import {{ CATEGORY_COLOR }} from "{js_url("ext/cityView/figures.js")}";
            const cz = rd("citizens"), groups = cz.groups;
            const bad = [];
            for (const [row, list] of Object.entries(groups)) if (cz.national[row]) for (const g of list) {{  // rows with data
              if (!citizenKind(g.key) && !citizenKind(g.icon)) bad.push(`figure ${{row}}.${{g.key}}`);
              if (!CATEGORY_COLOR[row]?.[g.key]) bad.push(`colour ${{row}}.${{g.key}}`);
              if (!(CITIZEN_ROWS[row] || []).includes(g.key)) bad.push(`row ${{row}}.${{g.key}}`);
            }}
            console.log(JSON.stringify({{ bad, rows: Object.keys(CITIZEN_ROWS) }}));""")
        self.assertEqual(out["bad"], [])
        self.assertNotIn("commute", out["rows"])  # no Turkish commute data

    def test_figure_art_has_no_unused_kinds(self):
        out = self.html(f"""
            import {{ CITIZEN_KINDS, CITIZEN_ROWS, citizenKind }} from "{js_url("render/art/people.js")}";
            const rows = Object.entries(CITIZEN_ROWS).flatMap(([r, ks]) => ks.map((k) => [r, k, CITIZEN_KINDS[citizenKind(k)]?.label]));
            console.log(JSON.stringify({{ kinds: Object.keys(CITIZEN_KINDS), unlabelled: rows.filter(([, , l]) => !l) }}));""")
        for gone in ("executive", "drove_alone", "carpool", "transit", "walk", "other", "home", "some_college",
                     "native_abroad", "foreign_born"):
            self.assertNotIn(gone, out["kinds"])
        self.assertEqual(out["unlabelled"], [])

    def test_member_districts_table(self):
        out = self.html(f"""
            import {{ countiesTable }} from "{js_url("ext/cityView/screen.js")}";
            console.log(JSON.stringify(countiesTable({{ city: city("34") }}, rd("counties"))));""")
        for col in ("İlçe", "Nüfus", "Yoğunluk"):
            self.assertIn(col, out)
        for word in ("Income", "Gelir", "ACS", "County"):
            self.assertNotIn(word, out)



@unittest.skipUnless(shutil.which("node"), "node not installed")
class AdvisorViewsTest(unittest.TestCase):
    """Each advisor view names its sections in SECTIONS (Turkish titles, in page order)."""

    WANT = {
        "economy": ["Sektörlere göre GSYH", "İl ekonomileri haritada", "Öne çıkan iller", "İllerin uzmanlık alanları",
                    "Büyüme ve üretim"],
        "people": ["Nüfus nasıl değişiyor?", "Nüfus yoğunluğu", "Yaş", "Göç", "Başka ile kayıtlı olanlar"],
        "land": ["Türkiye’nin arazi örtüsü", "Yer şekilleri", "İllerin arazisi", "Tarımda çalışanlar"],
        "prosperity": ["Kişi başına GSYH ve sigortalı çalışanların nüfusa oranı", "İllere göre refah", "Hanehalkı büyüklüğü"],
        "knowledge": ["Yükseköğretim", "Üniversiteler", "En çok öğrencisi olan iller", "Bilim verimi"],
        "commerce": ["Göç akışları", "Limanlar", "Havalimanları", "Haritada", "Yollar ve demir yolları"],
        "culture": ["Simge yerler", "Kültür verimi", "Sanat ve eğlence semtleri"],
        "energy": ["Santraller türe göre", "Haritayı filtrele", "Santraller", "İllere göre kurulu güç", "Simgeler ne anlatıyor"],
        "deprem": ["Büyük depremler", "İllere göre", "Son depremler"],
    }

    def test_deprem_view_data(self):
        out = js_json(f"""
            import {{ prepare }} from "{js_url("ext/advisors/views/deprem.js")}";
            import {{ readFileSync }} from "node:fs";
            const eq = JSON.parse(readFileSync("{(ROOT / "web" / "data" / "earthquakes.json").as_posix()}", "utf8"));
            const p = prepare(eq);
            console.log(JSON.stringify({{ dates: p.notable.map((q) => q.date), maras: p.provinces.find((r) => r.plate === "46"),
              antep: p.provinces.find((r) => r.plate === "27"),
              m5: p.totals.m5, m7: p.totals.m7, recent: p.totals.recent, latest: p.totals.latest,
              rows: eq.events.rows.length, recentLen: eq.recent.length }}));""")
        self.assertEqual(out["dates"], sorted(out["dates"], reverse=True))  # newest first
        # The 6 Şubat 2023 doublet: USGS puts the 7.8 epicentre in Gaziantep and the 7.5 in Kahramanmaraş.
        self.assertGreaterEqual(out["maras"]["m7"], 1)
        self.assertGreaterEqual(out["antep"]["m7"], 1)
        self.assertGreater(out["m5"], out["m7"])
        self.assertEqual(out["m7"], len(out["dates"]))  # the notable list is every M ≥ 7
        self.assertEqual(out["recent"], out["recentLen"])
        self.assertTrue(out["latest"].startswith("20"))

    def test_tips_have_no_us_fields(self):
        src = (ROOT / "web" / "js" / "ext" / "layers" / "tips.js").read_text(encoding="utf-8")
        for word in ("enplanements", "rd_usd", "visits", "cargo_lbs", "short tons", "FAF", "freight"):
            self.assertNotIn(word, src)
        out = js_json(f"""
            import {{ tips }} from "{js_url("ext/layers/tips.js")}";
            import {{ readFileSync }} from "node:fs";
            const trade = JSON.parse(readFileSync("{(ROOT / "web" / "data" / "trade.json").as_posix()}", "utf8"));
            const z = new Map(trade.zones.map((x) => [x.id, x]));
            const r = trade.routes[0];
            console.log(JSON.stringify(tips.route({{ route: r, a: z.get(r.a), b: z.get(r.b) }}, {{ data: {{ trade }} }})));""")
        self.assertIn("kişi", out)
        self.assertIn("⇄", out)

    def test_sections(self):
        from copy_scan import english_hits
        mods = ", ".join(f'{k}: (await import("{js_url(f"ext/advisors/views/{k}.js")}")).SECTIONS' for k in self.WANT)
        out = js_json(f"console.log(JSON.stringify({{ {mods} }}));")
        for k, want in self.WANT.items():
            self.assertEqual(out[k], want, k)
            for title in out[k]:
                self.assertEqual(english_hits(title), [], title)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class QuakesLayerTest(unittest.TestCase):
    def test_failed_load_retries_on_the_next_toggle(self):
        out = js_json(f"""
            import {{ install }} from "{js_url("ext/quakes/index.js")}";
            let calls = 0, layer = null, toggle = null;
            const app = {{
              data: {{ world: {{ states: [] }} }}, requestDraw() {{}},
              registerStaticLayer: (l) => (layer = l), ui: {{ addMapToggle: (tg) => (toggle = tg) }},
              loadData: () => (++calls === 1 ? Promise.reject(new Error("offline"))
                : Promise.resolve({{ events: {{ columns: ["t", "mag", "x", "y", "state"], rows: [] }}, recent: [], notable: [] }})),
            }};
            console.warn = () => {{}};
            install(app);
            toggle.set(true);
            await new Promise((r) => setTimeout(r, 10));
            const afterFail = layer.visible();
            toggle.set(false);
            toggle.set(true);
            await new Promise((r) => setTimeout(r, 10));
            console.log(JSON.stringify({{ calls, afterFail, afterRetry: layer.visible() }}));""")
        self.assertEqual(out, {"calls": 2, "afterFail": False, "afterRetry": True})


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AdvisorDataTest(unittest.TestCase):
    def test_advisor_data(self):
        out = js_json(f"""
            import {{ prepareWorld }} from "{js_url("world.js")}";
            import {{ buildData }} from "{js_url("ext/advisors/core/data.js")}";
            import fs from "node:fs";
            const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
            const data = {{ world: rd("world"), cities: rd("cities"), states: rd("states"), nation: rd("nation"),
              counties: rd("counties"), resources: rd("resources"), sources: rd("sources") }};
            const w = prepareWorld(data.world, data.cities, {{ resources: data.resources }});
            const app = {{ w, data, cityById: new Map(data.cities.map((c) => [c.id, c])), lensById: new Map() }};
            const d = buildData(app);
            const lv = Object.values(d.levels);
            console.log(JSON.stringify({{
              labels: lv.map((l) => l.label), rows: lv.map((l) => l.rows.length),
              fields: lv.flatMap((l) => l.fields.map((f) => f.key)),
              text: JSON.stringify(lv.map((l) => l.fields.map((f) => [f.label, f.description, f.unit, f.group]))),
              ankaraPc: d.levels.states.rows.find((r) => r.key === "06").v.gdp_pc,
              sameSub: d.levels.metros.rows.filter((r) => r.sub === r.name).map((r) => r.name),
              ilceGrowth: d.levels.counties.field("growth").format, natPc: d.natGdpPc,
              natPcWant: data.nation.nation.gdp_per_capita,
              panelPc: (await import("{js_url("ui/infoPanel.js")}")).indicatorRows({{}}, data.nation.nation)[0].national,
              household: d.levels.states.rows.find((r) => r.key === "06").v.household_size,
              householdJson: app.data.states.find((s) => s.abbr === "06").household_size }}));""")
        self.assertEqual(out["labels"], ["İller", "Şehirler", "İlçeler"])
        self.assertEqual(out["rows"], [81, 141, 973])
        for k in ("income", "median_income", "poverty", "home_value", "broadband", "commute", "faith", "amenities",
                  "veterans", "unemployment", "median_rent", "rent_burden"):
            self.assertNotIn(k, out["fields"])
        for word in ("ACS", "BEA", "Census", "county", "metro", "U.S."):
            self.assertNotIn(word, out["text"])
        self.assertGreater(out["ankaraPc"], 600_000)  # the same-year states.json figure
        # One national kişi başına GSYH everywhere: nation.json's same-year figure (GSYH 2024 ÷ population 2024).
        self.assertEqual(out["natPc"], out["natPcWant"])
        self.assertEqual(out["panelPc"], out["natPcWant"])
        self.assertIsNotNone(out["household"])  # states.json household_size reaches the advisor rows
        self.assertEqual(out["household"], out["householdJson"])
        self.assertEqual(out["ilceGrowth"], "signed")  # counties.json keeps the lens format "pct"; tables show the sign
        self.assertEqual(out["sameSub"], [])  # "İstanbul İstanbul": a city's province suffix only when it differs


if __name__ == "__main__":
    unittest.main()
