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


QUIZ_SETUP = """
    import * as Q from "{model}";
    import fs from "node:fs";
    const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
    const provs = Q.provinces(rd("states"), rd("cities"), rd("nation"));
    const by = (id) => provs.find((p) => p.id === id);
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class QuizTest(unittest.TestCase):
    """The games' rules (ext/quiz/model.js): question making, distance hints, the daily il, share text."""

    def run_quiz(self, body: str):
        return js_json(QUIZ_SETUP.format(model=js_url("ext/quiz/model.js")) + body)

    def test_provinces_have_every_stat(self):
        out = self.run_quiz("""
            console.log(JSON.stringify({ n: provs.length, stats: Q.STATS.map((s) => s.id),
              missing: provs.flatMap((p) => Q.STATS.filter((s) => !Number.isFinite(p.v[s.id])).map((s) => p.name + ":" + s.id)),
              noPlace: provs.filter((p) => !Number.isFinite(p.x) || !Number.isFinite(p.y)).map((p) => p.name),
              istRank: by("34").rank.population, ank: [by("06").name, by("06").idx] }));""")
        self.assertEqual(out["n"], 81)
        self.assertGreaterEqual(len(out["stats"]), 8)
        self.assertEqual(out["missing"], [])
        self.assertEqual(out["noPlace"], [])
        self.assertEqual(out["istRank"], 1)
        self.assertEqual(out["ank"], ["Ankara", 5])

    def test_rng_repeats_for_a_seed(self):
        out = self.run_quiz("""
            const a = Q.rng(7), b = Q.rng(7), c = Q.rng(8);
            const xs = [a(), a(), a()], ys = [b(), b(), b()], zs = [c(), c(), c()];
            console.log(JSON.stringify({ same: String(xs) === String(ys), other: String(xs) !== String(zs),
              unit: xs.every((x) => x >= 0 && x < 1) }));""")
        self.assertEqual(out, {"same": True, "other": True, "unit": True})

    def test_duel_answer_is_the_larger_value(self):
        out = self.run_quiz("""
            const rand = Q.rng(42);
            let bad = [], gaps = { early: [], late: [] }, repeats = 0, prev = null;
            for (let k = 0; k < 400; k++) {
              const round = k % 20;
              const q = Q.duelQuestion(provs, round, rand, prev);
              const va = q.a.v[q.stat.id], vb = q.b.v[q.stat.id];
              if (q.a === q.b || va === vb || q.answer !== (va > vb ? q.a.id : q.b.id)) bad.push([q.stat.id, q.a.name, q.b.name]);
              if (prev && q.stat.id === prev) repeats++;
              prev = q.stat.id;
              (round < 3 ? gaps.early : round >= 15 ? gaps.late : []).push(Math.abs(q.a.rank[q.stat.id] - q.b.rank[q.stat.id]));
            }
            const avg = (a) => a.reduce((p, q) => p + q, 0) / a.length;
            const again = Q.duelQuestion(provs, 0, Q.rng(5)), same = Q.duelQuestion(provs, 0, Q.rng(5));
            console.log(JSON.stringify({ bad, repeats, early: avg(gaps.early), late: avg(gaps.late),
              minEarly: Math.min(...gaps.early), det: again.a.id === same.a.id && again.b.id === same.b.id && again.stat.id === same.stat.id }));""")
        self.assertEqual(out["bad"], [])
        self.assertEqual(out["repeats"], 0)  # never the same gösterge twice in a row
        self.assertGreater(out["early"], out["late"] * 2)  # questions get harder: the two iller move closer in rank
        self.assertGreaterEqual(out["minEarly"], 20)
        self.assertTrue(out["det"])

    def test_distance_and_direction(self):
        out = self.run_quiz("""
            const f = (from, to) => Q.feedback(by(to), by(from));
            console.log(JSON.stringify({ ankIst: f("06", "34"), hakEdirne: f("30", "22"), sinHat: f("57", "31"),
              self: f("06", "06"), dirs: Q.DIRS.map((d) => d.arrow).join("") }));""")
        self.assertTrue(325 <= out["ankIst"]["km"] <= 375, out["ankIst"])  # kuş uçuşu about 350 km
        self.assertEqual(out["ankIst"]["dir"], "nw")  # İstanbul lies north-west of Ankara
        self.assertEqual(out["hakEdirne"]["dir"], "w")
        self.assertGreater(out["hakEdirne"]["km"], 1400)
        self.assertEqual(out["sinHat"]["dir"], "s")  # Hatay lies south of Sinop
        self.assertEqual(out["self"], {"km": 0, "dir": None, "heat": 0, "hit": True})
        self.assertEqual(out["dirs"], "↑↗→↘↓↙←↖")
        self.assertEqual([out[k]["heat"] for k in ("ankIst", "hakEdirne")], [2, 3])

    def test_daily_il(self):
        out = self.run_quiz("""
            const day = (k) => new Date(Date.UTC(2026, 10, 27 + k)).toISOString().slice(0, 10);
            const run = Array.from({ length: 81 }, (_, k) => Q.dailyIndex(day(k), 81));
            console.log(JSON.stringify({ same: Q.dailyIndex("2026-11-27", 81) === Q.dailyIndex("2026-11-27", 81),
              distinct: new Set(run).size, inRange: run.every((i) => Number.isInteger(i) && i >= 0 && i < 81),
              sorted: String(run) === String([...run].sort((a, b) => a - b)),
              late: Q.todayTR(new Date("2026-11-27T22:30:00Z")), early: Q.todayTR(new Date("2026-11-27T20:59:00Z")),
              no: [Q.dayNumber("2026-11-27"), Q.dayNumber("2026-11-28")] }));""")
        self.assertTrue(out["same"])
        self.assertEqual(out["distinct"], 81)  # no il comes twice within 81 days
        self.assertTrue(out["inRange"])
        self.assertFalse(out["sorted"])  # and not in plate order
        self.assertEqual([out["late"], out["early"]], ["2026-11-28", "2026-11-27"])  # the day turns at midnight in Türkiye
        self.assertEqual(out["no"][1] - out["no"][0], 1)

    def test_clues_do_not_name_the_il(self):
        out = self.run_quiz("""
            const all = provs.map((p) => ({ name: p.name, clues: Q.clues(p) }));
            const text = (c) => c.title + " " + c.rows.map((r) => r.join(" ")).join(" ");
            console.log(JSON.stringify({ counts: [...new Set(all.map((a) => a.clues.length))],
              leaks: all.filter((a) => a.clues.slice(0, -1).some((c) => text(c).includes(a.name))).map((a) => a.name),
              holes: all.filter((a) => a.clues.some((c) => /undefined|NaN|null|–/.test(text(c)))).map((a) => a.name),
              ankara: Q.clues(by("06")), last: all.map((a) => [a.name, text(a.clues.at(-1))]).filter(([n, s]) => !s.includes(n[0])).map(([n]) => n) }));""")
        self.assertEqual(out["counts"], [5])
        self.assertEqual(out["leaks"], [])
        self.assertEqual(out["holes"], [])
        self.assertEqual(out["last"], [])  # the last clue gives the first letter
        self.assertEqual(out["ankara"][0]["rows"][0], ["Orman", "%10"])
        self.assertIn(["Ortanca yaş", "36,4"], out["ankara"][1]["rows"])
        self.assertIn(["Nüfus", "5,9 mn (81 il içinde 2.)"], [r for c in out["ankara"] for r in c["rows"]])

    def test_share_text(self):
        out = self.run_quiz("""
            const g = (id) => Q.feedback(by("06"), by(id));
            console.log(JSON.stringify([
              Q.mysteryShare({ date: "2026-11-27", guesses: [g("30"), g("34"), g("71"), g("06")], won: true, max: 6 }),
              Q.mysteryShare({ date: "2026-11-27", guesses: [g("30"), g("30"), g("30"), g("30"), g("30"), g("30")], won: false, max: 6 }),
              Q.scoreShare("duel", 12), Q.scoreShare("find", 24, 30)]));""")
        self.assertEqual(out[0], "turco.land · Günün ili 27.11.2026\n4/6 🟥🟧🟨🟩\nhttps://turco.land/#oyun=gunun-ili")
        self.assertEqual(out[1], "turco.land · Günün ili 27.11.2026\nX/6 🟥🟥🟥🟥🟥🟥\nhttps://turco.land/#oyun=gunun-ili")
        self.assertEqual(out[2], "turco.land · Hangisi daha büyük?\n12 doğru\nhttps://turco.land/#oyun=hangisi")
        self.assertEqual(out[3], "turco.land · Haritada bul\n24/30 puan\nhttps://turco.land/#oyun=haritada-bul")

    def test_find_rounds(self):
        out = self.run_quiz("""
            const a = Q.findRounds(provs, 10, Q.rng(3)), b = Q.findRounds(provs, 10, Q.rng(3)), c = Q.findRounds(provs, 10, Q.rng(4));
            console.log(JSON.stringify({ n: a.length, distinct: new Set(a.map((p) => p.id)).size,
              same: String(a.map((p) => p.id)) === String(b.map((p) => p.id)), other: String(a.map((p) => p.id)) !== String(c.map((p) => p.id)),
              points: [0, 1, 2, 3].map((k) => Q.findPoints(k)) }));""")
        self.assertEqual(out, {"n": 10, "distinct": 10, "same": True, "other": True, "points": [3, 2, 1, 0]})


    def test_clash_deal(self):
        out = self.run_quiz("""
            const ids = (s) => [...s.hand.you, ...s.pile.you, ...s.hand.rival, ...s.pile.rival].map((p) => p.id);
            const a = Q.clashStart(provs, Q.rng(1)), b = Q.clashStart(provs, Q.rng(1)), c = Q.clashStart(provs, Q.rng(2));
            console.log(JSON.stringify({ hands: [a.hand.you.length, a.hand.rival.length], piles: [a.pile.you.length, a.pile.rival.length],
              distinct: new Set(ids(a)).size, same: String(ids(a)) === String(ids(b)), other: String(ids(a)) !== String(ids(c)),
              start: [a.leader, a.round, a.rounds, a.pot, a.won.you, a.won.rival, a.over], stats: Q.CARD_STATS }));""")
        self.assertEqual(out["hands"], [3, 3])
        self.assertEqual(out["piles"], [6, 6])
        self.assertEqual(out["distinct"], 18)
        self.assertTrue(out["same"] and out["other"])
        self.assertEqual(out["start"], ["you", 0, 9, 0, 0, 0, False])
        self.assertEqual(len(out["stats"]), 6)

    def test_clash_round(self):
        out = self.run_quiz("""
            const fake = (id, pop) => ({ id, name: id, v: { population: pop }, rank: {} });
            const s = { hand: { you: [by("34"), fake("a", 5), fake("c", 9)], rival: [by("69"), fake("b", 5), fake("d", 1)] },
              pile: { you: [by("06")], rival: [] }, won: { you: 0, rival: 0 }, pot: 0, leader: "rival", round: 0, rounds: 3, over: false, last: null };
            const log = [];
            const snap = () => log.push([s.last.winner, s.last.took, s.won.you, s.won.rival, s.pot, s.leader, s.hand.you.length, s.hand.rival.length, s.round, s.over]);
            Q.clashPlay(s, s.hand.you[0], s.hand.rival[0], "population"); snap();   // İstanbul beats Bayburt
            Q.clashPlay(s, s.hand.you[0], s.hand.rival[0], "population"); snap();   // 5 against 5: the cards wait in the middle
            Q.clashPlay(s, s.hand.you.find((p) => p.id === "c"), s.hand.rival[0], "population"); snap(); // 9 beats 1 and takes the middle too
            console.log(JSON.stringify({ log, result: Q.clashWinner(s), left: s.hand.you.map((p) => p.id) }));""")
        # the lead passes to the other side every round, whoever won
        self.assertEqual(out["log"], [["you", 2, 2, 0, 0, "you", 3, 2, 1, False],
                                      [None, 0, 2, 0, 2, "rival", 2, 1, 2, False],
                                      ["you", 4, 6, 0, 0, "you", 1, 0, 3, True]])
        self.assertEqual(out["result"], "you")
        self.assertEqual(out["left"], ["06"])  # the game ends after its rounds, whatever is still in a hand

    def test_clash_rival(self):
        out = self.run_quiz("""
            const zero = () => 0;
            const attack = Q.rivalAttack([by("69"), by("34"), by("62")], zero);
            const strong = Q.rivalDefend([by("69"), by("34"), by("62")], "population", zero);
            const weakHand = [by("63"), by("47"), by("76")];   // Şanlıurfa, Mardin, Iğdır: little forest
            const dump = Q.rivalDefend(weakHand, "forest", zero);
            const best = (p) => Math.max(...Q.CARD_STATS.map((id) => Q.strength(p, id)));
            const worst = [...weakHand].sort((a, b) => best(a) - best(b))[0];
            const str = provs.flatMap((p) => Q.CARD_STATS.map((id) => Q.strength(p, id)));
            // a whole game, the rival's rules on both sides
            const s = Q.clashStart(provs, Q.rng(9)), rand = Q.rng(10);
            let guard = 0;
            while (!s.over && guard++ < 50) {
              if (s.leader === "you") { const a = Q.rivalAttack(s.hand.you, rand); Q.clashPlay(s, a.card, Q.rivalDefend(s.hand.rival, a.stat, rand), a.stat); }
              else { const a = Q.rivalAttack(s.hand.rival, rand); Q.clashPlay(s, Q.rivalDefend(s.hand.you, a.stat, rand), a.card, a.stat); }
            }
            console.log(JSON.stringify({ attack: [attack.card.id, attack.stat], strong: strong.id, dump: dump.id, worst: worst.id,
              strength: [Math.min(...str), Math.max(...str), Q.strength(by("34"), "population")],
              game: [s.round, s.over, s.won.you + s.won.rival + s.pot, s.hand.you.length, s.hand.rival.length] }));""")
        self.assertEqual(out["attack"], ["34", "population"])  # its strongest card on that card's strongest gösterge
        self.assertEqual(out["strong"], "34")
        self.assertEqual(out["dump"], out["worst"])  # nothing good to answer with: it gives up its weakest card
        self.assertEqual(out["strength"], [0, 1, 1])
        self.assertEqual(out["game"], [9, True, 18, 0, 0])

    def test_clash_card_values_and_share(self):
        out = self.run_quiz("""
            console.log(JSON.stringify({ ankara: Q.CARD_STATS.map((id) => Q.cardValue(by("06"), id)),
              share: [Q.clashShare(12, 6), Q.clashShare(4, 12), Q.clashShare(8, 8)] }));""")
        self.assertEqual(out["ankara"], ["5,9 mn", "₺797 bin", "36,4", "2,9", "%10,2", "%41,4"])
        self.assertEqual(out["share"], ["turco.land · İl kapışması\n12–6 kazandım\nhttps://turco.land/#oyun=kapisma",
                                        "turco.land · İl kapışması\n4–12 kaybettim\nhttps://turco.land/#oyun=kapisma",
                                        "turco.land · İl kapışması\n8–8 berabere\nhttps://turco.land/#oyun=kapisma"])


KIT_SETUP = """
    import {{ prepareWorld }} from "{world}";
    import {{ buildData }} from "{data}";
    import {{ createToolkit, resolveIl }} from "{tools}";
    import fs from "node:fs";
    const rd = (n) => JSON.parse(fs.readFileSync(`../data/${{n}}.json`, "utf8"));
    const raw = {{ world: rd("world"), cities: rd("cities"), states: rd("states"), nation: rd("nation"),
      counties: rd("counties"), resources: rd("resources"), sources: rd("sources") }};
    const w = prepareWorld(raw.world, raw.cities, {{ resources: raw.resources }});
    const d = buildData({{ w, data: raw, cityById: new Map(raw.cities.map((c) => [c.id, c])), lensById: new Map() }});
    const acts = [];
    const kit = createToolkit({{ levels: d.levels, states: raw.states, nation: raw.nation, resources: raw.resources,
      lenses: rd("lenses").lenses, load: async (n) => rd(n), act: (a) => {{ acts.push(a); return true; }} }});
    const call = async (name, input) => {{ const r = await kit.run(name, input); return {{ ...JSON.parse(r.content), is_error: !!r.is_error }}; }};
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AssistantToolsTest(unittest.TestCase):
    """The assistant's tools (ext/assistant/tools.js): what the model may look up, answered from the site's data."""

    def run_kit(self, body: str):
        return js_json(KIT_SETUP.format(world=js_url("world.js"), data=js_url("ext/advisors/core/data.js"),
                                        tools=js_url("ext/assistant/tools.js")) + body)

    def test_tool_definitions(self):
        out = self.run_kit("""
            console.log(JSON.stringify(kit.tools.map((t) => [t.name, !!t.description, t.input_schema.type,
              t.input_schema.additionalProperties, t.eager_input_streaming, Object.keys(t).sort().join()])));""")
        self.assertEqual([t[0] for t in out], ["tablo_sorgula", "il_profili", "depremler", "yerler", "goc_akislari", "haritada_goster"])
        for name, has_desc, kind, extra, eager, keys in out:
            self.assertEqual([has_desc, kind, extra, eager], [True, "object", False, True], name)
            self.assertEqual(keys, "description,eager_input_streaming,input_schema,name", name)

    def test_table_query(self):
        out = self.run_kit("""
            const top = await call("tablo_sorgula", { duzey: "iller", alanlar: ["population", "gdp_pc"], sirala: "population", limit: 3 });
            const forest = await call("tablo_sorgula", { duzey: "iller", alanlar: ["forest"], sirala: "forest", limit: 81,
              filtreler: [{ alan: "forest", islem: ">", deger: 0.5 }] });
            const ilce = await call("tablo_sorgula", { duzey: "ilceler", alanlar: ["population"], sirala: "population", il: "ankara", limit: 2 });
            const asc = await call("tablo_sorgula", { duzey: "iller", alanlar: ["population"], sirala: "population", azalan: false, limit: 1 });
            const named = await call("tablo_sorgula", { duzey: "iller", alanlar: ["median_age"], filtreler: [{ alan: "name", islem: "icerir", deger: "kara" }] });
            console.log(JSON.stringify({ top, forestN: forest.eslesen, forestMin: Math.min(...forest.satirlar.map((r) => r.forest)),
              forestRows: forest.satirlar.length, ilce, asc: asc.satirlar[0].ad, named: named.satirlar.map((r) => r.ad).sort(),
              natPop: raw.nation.nation.population }));""")
        top = out["top"]
        self.assertEqual([r["ad"] for r in top["satirlar"]], ["İstanbul", "Ankara", "İzmir"])
        self.assertEqual(top["eslesen"], 81)
        self.assertEqual(top["satirlar"][0]["population"], 15754053)
        self.assertEqual(top["ozet"]["population"]["toplam"], out["natPop"])  # sums come from code, not from the model
        self.assertIn("kişi", top["birimler"]["population"])
        self.assertGreater(out["forestMin"], 0.5)
        self.assertEqual(out["forestN"], out["forestRows"])
        self.assertEqual(out["ilce"]["eslesen"], 25)  # Ankara's ilçeler
        self.assertEqual([r["il"] for r in out["ilce"]["satirlar"]], ["Ankara", "Ankara"])
        self.assertEqual(out["ilce"]["satirlar"][0]["ad"], "Çankaya")
        self.assertEqual(out["asc"], "Bayburt")
        self.assertEqual(out["named"], ["Afyonkarahisar", "Ankara", "Karabük", "Karaman"])

    def test_bad_input_is_an_error_the_model_can_read(self):
        out = self.run_kit("""
            console.log(JSON.stringify([await call("tablo_sorgula", { duzey: "iller", alanlar: ["income"] }),
              await call("tablo_sorgula", { duzey: "mahalleler", alanlar: ["population"] }),
              await call("tablo_sorgula", { alanlar: ["population"] }), await call("il_profili", { il: "Atlantis" }),
              await call("yok_boyle_arac", {}), await call("tablo_sorgula", { duzey: "iller", alanlar: ["population"], limit: "çok" })]));""")
        for r in out:
            self.assertTrue(r["is_error"], r)
            self.assertTrue(r["hata"], r)
        self.assertIn("population", out[0]["hata"])  # the answer lists the fields that do exist
        self.assertIn("Atlantis", out[3]["hata"])

    def test_province_profile(self):
        out = self.run_kit("""
            const p = await call("il_profili", { il: "istanbul" });
            console.log(JSON.stringify({ p, by: [resolveIl(raw.states, "6")?.name, resolveIl(raw.states, "AĞRI")?.name,
              resolveIl(raw.states, "sanliurfa")?.name, resolveIl(raw.states, " İzmir ")?.name, resolveIl(raw.states, "x") ]}));""")
        p = out["p"]
        self.assertEqual([p["ad"], p["plaka"]], ["İstanbul", "34"])
        self.assertEqual(p["gostergeler"]["population"]["deger"], 15754053)
        self.assertEqual(p["gostergeler"]["population"]["sira"], 1)
        self.assertEqual(len(p["gsyh_faaliyet_kollari"]), 11)
        self.assertTrue(p["universiteler"]["sayi"] > 40)
        self.assertTrue(any(y["ad"].startswith("İstanbul") for y in p["simge_yerler"]))
        self.assertTrue(p["en_buyuk_ilceler"][0]["ad"])
        self.assertEqual(out["by"], ["Ankara", "Ağrı", "Şanlıurfa", "İzmir", None])

    def test_lists(self):
        out = self.run_kit("""
            const big = await call("depremler", { en_az_buyukluk: 7 });
            const izmit = await call("depremler", { il: "Kocaeli", yil_baslangic: 1999, yil_bitis: 1999, sirala: "tarih", limit: 50 });
            const unesco = await call("yerler", { tur: "unesco" });
            const uni = await call("yerler", { tur: "universite", il: "06" });
            const ports = await call("yerler", { tur: "liman", limit: 3 });
            const plants = await call("yerler", { tur: "santral", limit: 2 });
            const mig = await call("goc_akislari", { il: "Ankara", limit: 5 });
            console.log(JSON.stringify({ bigN: big.eslesen, bigMags: big.satirlar.map((r) => r.buyukluk), bigIl: big.satirlar[0].il,
              izmit: izmit.satirlar.map((r) => [r.tarih, r.buyukluk]), unesco: [unesco.eslesen, unesco.satirlar[0].ad],
              uni: uni.satirlar.map((r) => r.il), ports: ports.satirlar.map((r) => r.ad), plants: plants.satirlar.map((r) => [r.ad, r.tur]),
              mig: mig.satirlar.map((r) => [r.iller.includes("Ankara"), r.kisi]) }));""")
        self.assertTrue(out["bigN"] >= 5)
        self.assertEqual(out["bigMags"], sorted(out["bigMags"], reverse=True))
        self.assertTrue(all(m >= 7 for m in out["bigMags"]))
        self.assertIn(["1999-08-17", 7.6], out["izmit"])
        self.assertEqual(out["unesco"][0], 22)
        self.assertTrue(out["uni"] and all(x == "Ankara" for x in out["uni"]))
        self.assertEqual(out["ports"][0], "Aliağa")
        self.assertEqual(out["plants"][0], ["Afşin Elbistan Termik Santrali", "Kömür santrali"])
        self.assertTrue(out["mig"] and all(m[0] for m in out["mig"]))
        self.assertEqual([m[1] for m in out["mig"]], sorted([m[1] for m in out["mig"]], reverse=True))

    def test_map_action(self):
        out = self.run_kit("""
            const r = await call("haritada_goster", { iller: ["Rize", "53", "Narnia", "trabzon"], mercek: "forest" });
            const bad = await call("haritada_goster", { iller: ["Rize"], mercek: "olmayan" });
            console.log(JSON.stringify({ r, acts, bad }));""")
        self.assertEqual(out["acts"][0], {"type": "map", "states": ["53", "61"], "lens": "forest"})
        self.assertEqual(out["r"]["gosterilen"], ["Rize", "Trabzon"])
        self.assertEqual(out["r"]["bulunamayan"], ["Narnia"])
        self.assertTrue(out["bad"]["is_error"])

    def test_system_prompt(self):
        out = self.run_kit("""
            const a = kit.system(), b = kit.system();
            console.log(JSON.stringify({ same: a === b, n: a.length, a }));""")
        text = out["a"]
        self.assertTrue(out["same"])  # byte-stable, or the prompt cache never hits
        self.assertTrue(2500 < out["n"] < 14000, out["n"])
        for want in ("gdp_pc", "net_migration_rate", "ilceler", "haritada_goster", "forest", "TÜİK", "işsizlik"):
            self.assertIn(want, text)
        for bad in ("undefined", "NaN", "[object", "null"):
            self.assertNotIn(bad, text)


CLAUDE_SETUP = """
    import {{ runTurn, echoContent, ApiError, MODELS, requestBody }} from "{claude}";
    const sse = (events) => events.map((e) => `event: ${{e.type}}\\ndata: ${{JSON.stringify(e)}}\\n\\n`).join("");
    const start = (model = "claude-opus-5-5") => ({{ type: "message_start", message: {{ id: "msg_1", type: "message", role: "assistant",
      model, content: [], stop_reason: null, usage: {{ input_tokens: 10, cache_read_input_tokens: 500, cache_creation_input_tokens: 0, output_tokens: 1 }} }} }});
    const block = (index, content_block, deltas) => [{{ type: "content_block_start", index, content_block }},
      ...deltas.map((delta) => ({{ type: "content_block_delta", index, delta }})), {{ type: "content_block_stop", index }}];
    const end = (stop_reason, output_tokens = 20) => [{{ type: "message_delta", delta: {{ stop_reason }}, usage: {{ output_tokens }} }}, {{ type: "message_stop" }}];
    const calls = [];
    // answers each request with the next scripted reply; the body arrives in three ragged chunks, as a network would send it
    const fakeFetch = (replies) => async (url, init) => {{
      calls.push({{ url, headers: init.headers, body: JSON.parse(init.body) }});
      const r = replies.shift();
      if (r.status) return new Response(JSON.stringify(r.json), {{ status: r.status, headers: {{ "content-type": "application/json" }} }});
      const text = sse(r), cut = [Math.floor(text.length / 3), Math.floor(text.length / 2)];
      const enc = new TextEncoder();
      const body = new ReadableStream({{ start(c) {{ c.enqueue(enc.encode(text.slice(0, cut[0]))); c.enqueue(enc.encode(text.slice(cut[0], cut[1]))); c.enqueue(enc.encode(text.slice(cut[1]))); c.close(); }} }});
      return new Response(body, {{ status: 200, headers: {{ "content-type": "text/event-stream" }} }});
    }};
    const tools = [{{ name: "tablo_sorgula", description: "x", eager_input_streaming: true,
      input_schema: {{ type: "object", properties: {{ duzey: {{ type: "string" }} }}, required: ["duzey"], additionalProperties: false }} }}];
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AssistantClaudeTest(unittest.TestCase):
    """The Claude client (ext/assistant/claude.js): the request it sends, the stream it reads, the tool loop."""

    def run_claude(self, body: str):
        return js_json(CLAUDE_SETUP.format(claude=js_url("ext/assistant/claude.js")) + body)

    def test_turn_with_a_tool_call(self):
        out = self.run_claude("""
            const replies = [
              [start(), ...block(0, { type: "thinking", thinking: "", signature: "" }, [{ type: "signature_delta", signature: "SIG" }]),
               ...block(1, { type: "text", text: "" }, [{ type: "text_delta", text: "Bakı" }, { type: "text_delta", text: "yorum." }]),
               ...block(2, { type: "tool_use", id: "toolu_1", name: "tablo_sorgula", input: {} },
                 [{ type: "input_json_delta", partial_json: '{"duz' }, { type: "input_json_delta", partial_json: 'ey":"iller"}' }]),
               ...end("tool_use", 30)],
              [start(), ...block(0, { type: "text", text: "" }, [{ type: "text_delta", text: "İstanbul." }]), ...end("end_turn", 12)],
            ];
            const messages = [{ role: "user", content: "En kalabalık il?" }], seen = [], ran = [];
            const res = await runTurn({ key: "K", model: "claude-opus-5-5", system: "SYS", tools, messages, fetchImpl: fakeFetch(replies),
              runTool: async (name, input) => { ran.push([name, input]); return { content: '{"ok":1}' }; },
              onEvent: (e) => seen.push(e.type === "text" ? "text:" + e.text : e.type === "tool" ? "tool:" + e.name + ":" + e.phase : e.type) });
            console.log(JSON.stringify({ res, messages, seen, ran, n: calls.length, url: calls[0].url, headers: calls[0].headers,
              body0: { ...calls[0].body, messages: undefined }, second: calls[1].body.messages }));""")
        self.assertEqual(out["n"], 2)
        self.assertEqual(out["url"], "https://api.anthropic.com/v1/messages")
        h = {k.lower(): v for k, v in out["headers"].items()}
        self.assertEqual(h["x-api-key"], "K")
        self.assertEqual(h["anthropic-version"], "2026-10-21")
        self.assertEqual(h["anthropic-dangerous-direct-browser-access"], "true")
        self.assertEqual(h["anthropic-beta"], "server-side-fallback-2026-07-01")
        b = out["body0"]
        self.assertEqual([b["model"], b["stream"], b["fallbacks"], b["output_config"]], ["claude-opus-5-5", True, "default", {"effort": "medium"}])
        self.assertEqual(b["system"], [{"type": "text", "text": "SYS", "cache_control": {"type": "ephemeral"}}])
        self.assertNotIn("thinking", b)  # always on for these models; any explicit off-switch is a 400
        self.assertNotIn("temperature", b)
        self.assertNotIn("tool_choice", b)
        self.assertTrue(b["max_tokens"] >= 16000)
        # the assistant turn goes back exactly as it came (thinking block with its signature), then every tool result in one user message
        self.assertEqual(out["second"], [
            {"role": "user", "content": "En kalabalık il?"},
            {"role": "assistant", "content": [{"type": "thinking", "thinking": "", "signature": "SIG"}, {"type": "text", "text": "Bakıyorum."},
                                               {"type": "tool_use", "id": "toolu_1", "name": "tablo_sorgula", "input": {"duzey": "iller"}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": '{"ok":1}'}]}])
        self.assertEqual(out["messages"][-1], {"role": "assistant", "content": [{"type": "text", "text": "İstanbul."}]})
        self.assertEqual(out["ran"], [["tablo_sorgula", {"duzey": "iller"}]])
        self.assertEqual(out["seen"], ["text:Bakı", "text:yorum.", "tool:tablo_sorgula:start", "tool:tablo_sorgula:done", "text:İstanbul."])
        self.assertEqual(out["res"]["stop"], "end_turn")
        self.assertEqual(out["res"]["usage"], {"input": 20, "cache_read": 1000, "cache_write": 0, "output": 42})

    def test_api_error_is_typed(self):
        out = self.run_claude("""
            const tryIt = async (reply) => { try {
              await runTurn({ key: "K", model: "claude-opus-5-5", system: "S", tools, messages: [{ role: "user", content: "x" }],
                fetchImpl: fakeFetch([reply]), runTool: async () => ({ content: "{}" }) });
              return "no error"; } catch (e) { return [e instanceof ApiError, e.status, e.kind, e.message]; } };
            console.log(JSON.stringify([
              await tryIt({ status: 401, json: { type: "error", error: { type: "authentication_error", message: "invalid x-api-key" } } }),
              await tryIt({ status: 429, json: { type: "error", error: { type: "rate_limit_error", message: "slow down" } } }),
              await tryIt([start(), { type: "error", error: { type: "overloaded_error", message: "Overloaded" } }])]));""")
        self.assertEqual(out[0], [True, 401, "authentication_error", "invalid x-api-key"])
        self.assertEqual(out[1][:3], [True, 429, "rate_limit_error"])
        self.assertEqual(out[2][2], "overloaded_error")  # an error event in the middle of a stream

    def test_broken_or_cut_tool_input_never_runs(self):
        out = self.run_claude("""
            const ran = [];
            const turn = async (replies) => { const messages = [{ role: "user", content: "x" }];
              const res = await runTurn({ key: "K", model: "claude-haiku-5-5", system: "S", tools, messages, fetchImpl: fakeFetch(replies),
                runTool: async (n, i) => { ran.push(i); return { content: "{}" }; } });
              return { stop: res.stop, last: messages.at(-1), n: messages.length }; };
            const bad = await turn([[start(), ...block(0, { type: "tool_use", id: "t1", name: "tablo_sorgula", input: {} }, [{ type: "input_json_delta", partial_json: '{"duzey": iller' }]), ...end("tool_use")],
              [start(), ...block(0, { type: "text", text: "" }, [{ type: "text_delta", text: "ok" }]), ...end("end_turn")]]);
            const badResult = calls[1].body.messages[2].content[0];
            const missing = await turn([[start(), ...block(0, { type: "tool_use", id: "t2", name: "tablo_sorgula", input: {} }, [{ type: "input_json_delta", partial_json: '{}' }]), ...end("tool_use")],
              [start(), ...block(0, { type: "text", text: "" }, [{ type: "text_delta", text: "ok" }]), ...end("end_turn")]]);
            const missingResult = calls[3].body.messages[2].content[0];
            const cut = await turn([[start(), ...block(0, { type: "tool_use", id: "t3", name: "tablo_sorgula", input: {} }, [{ type: "input_json_delta", partial_json: '{"duzey":"iller"}' }]), ...end("max_tokens")]]);
            console.log(JSON.stringify({ ran, bad: bad.stop, badResult, missingResult, cut, haiku: [calls[0].body.fallbacks ?? null, calls[0].headers["anthropic-beta"] ?? null] }));""")
        self.assertEqual(out["ran"], [])
        self.assertEqual(out["bad"], "end_turn")
        self.assertTrue(out["badResult"]["is_error"])
        self.assertEqual(json.loads(out["badResult"]["content"]), {"INVALID_JSON": '{"duzey": iller'})
        self.assertTrue(out["missingResult"]["is_error"])  # valid JSON that misses a required field
        self.assertIn("duzey", out["missingResult"]["content"])
        self.assertEqual(out["cut"]["stop"], "max_tokens")
        # the cut-off call is still answered, so the conversation stays valid for the next question
        self.assertEqual(out["cut"]["last"]["content"][0]["tool_use_id"], "t3")
        self.assertTrue(out["cut"]["last"]["content"][0]["is_error"])
        self.assertEqual(out["haiku"], [None, None])  # no server-side fallback on Haiku

    def test_refusal_and_fallback_echo(self):
        out = self.run_claude("""
            const messages = [{ role: "user", content: "x" }];
            const res = await runTurn({ key: "K", model: "claude-opus-5-5", system: "S", tools, messages,
              fetchImpl: fakeFetch([[start(), ...end("refusal")]]), runTool: async () => ({ content: "{}" }) });
            const fb = { type: "fallback", from: { model: "a" }, to: { model: "b" } };
            console.log(JSON.stringify({ stop: res.stop, echo: echoContent([{ type: "thinking", thinking: "", signature: "S" }, { type: "text", text: "yarım" },
              { type: "tool_use", id: "t", name: "n", input: {} }, fb, { type: "thinking", thinking: "", signature: "S2" }, { type: "text", text: "tam" },
              { type: "tool_use", id: "u", name: "n", input: {} }]), plain: echoContent([{ type: "text", text: "a" }]).content,
              models: MODELS.map((m) => m.id), body: requestBody({ model: "claude-sonnet-5-5", system: "S", tools, messages: [] }).fallbacks }));""")
        self.assertEqual(out["stop"], "refusal")
        self.assertEqual([b["type"] for b in out["echo"]["content"]], ["text", "fallback", "thinking", "text", "tool_use"])
        self.assertEqual([c["id"] for c in out["echo"]["calls"]], ["u"])  # a call made before the model switch is not run
        self.assertEqual(out["plain"], [{"type": "text", "text": "a"}])
        self.assertEqual(out["models"], ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"])
        self.assertEqual(out["body"], "default")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AssistantMarkdownTest(unittest.TestCase):
    def test_markdown_is_escaped_and_small(self):
        out = js_json(f"""
            import {{ renderMarkdown as md }} from "{js_url("ext/assistant/markdown.js")}";
            console.log(JSON.stringify([md("**Kalın** ve <script>alert(1)</script> & `kod`"), md("- bir\\n- iki\\n\\n1. üç\\n2. dört"),
              md("| İl | Nüfus |\\n|---|---:|\\n| Rize | 350 bin |"), md("ilk satır\\nikinci satır\\n\\nyeni paragraf"),
              md("## Başlık\\nmetin"), md("[bağlantı](javascript:alert(1)) [site](https://turco.land/)"), md(""), md("*eğik* ve **kalın**, 3 * 4 * 5")]));""")
        self.assertEqual(out[0], "<p><b>Kalın</b> ve &lt;script&gt;alert(1)&lt;/script&gt; &amp; <code>kod</code></p>")
        self.assertEqual(out[1], "<ul><li>bir</li><li>iki</li></ul><ol><li>üç</li><li>dört</li></ol>")
        self.assertEqual(out[2], '<div class="ai-table"><table><thead><tr><th>İl</th><th class="num">Nüfus</th></tr></thead>'
                                 '<tbody><tr><td>Rize</td><td class="num">350 bin</td></tr></tbody></table></div>')
        self.assertEqual(out[3], "<p>ilk satır<br>ikinci satır</p><p>yeni paragraf</p>")
        self.assertEqual(out[4], "<h4>Başlık</h4><p>metin</p>")
        self.assertNotIn("<a", out[5])  # links stay text: nothing the model writes becomes clickable
        self.assertIn("javascript:alert(1)", out[5])
        self.assertEqual(out[6], "")
        self.assertEqual(out[7], "<p><i>eğik</i> ve <b>kalın</b>, 3 * 4 * 5</p>")  # a lone asterisk is just an asterisk


PROVIDER_SETUP = """
    import * as P from "{mod}";
    import {{ ApiError }} from "{http}";
    const sse = (events) => events.map((e) => `data: ${{JSON.stringify(e)}}\\n\\n`).join("");
    const calls = [];
    // answers each request with the next scripted reply, sent in ragged chunks
    const fakeFetch = (replies) => async (url, init) => {{
      calls.push({{ url, headers: init.headers, body: JSON.parse(init.body) }});
      const r = replies.shift();
      if (r.status) return new Response(JSON.stringify(r.json), {{ status: r.status, headers: {{ "content-type": "application/json" }} }});
      const text = sse(r), cut = Math.floor(text.length / 2), enc = new TextEncoder();
      const body = new ReadableStream({{ start(c) {{ c.enqueue(enc.encode(text.slice(0, cut))); c.enqueue(enc.encode(text.slice(cut))); c.close(); }} }});
      return new Response(body, {{ status: 200, headers: {{ "content-type": "text/event-stream" }} }});
    }};
    const tools = [{{ name: "tablo_sorgula", description: "Tablo", eager_input_streaming: true,
      input_schema: {{ type: "object", properties: {{ duzey: {{ type: "string", enum: ["iller", "ilceler"], description: "d" }}, limit: {{ type: "integer", minimum: 1, maximum: 100 }},
        filtreler: {{ type: "array", maxItems: 6, items: {{ type: "object", additionalProperties: false, required: ["deger"], properties: {{ deger: {{ description: "sayı ya da metin" }} }} }} }} }},
        required: ["duzey"], additionalProperties: false }} }}];
    const turn = async (model, replies, extra = {{}}) => {{
      const messages = [P.userMessage("En kalabalık il?")], seen = [], ran = [];
      const res = await P.runTurn({{ key: "KEY123", model, system: "SYS", tools, messages, fetchImpl: fakeFetch(replies),
        runTool: async (name, input) => {{ ran.push([name, input]); return {{ content: '{{"ok":1}}' }}; }},
        onEvent: (e) => seen.push(e.type === "text" ? "text:" + e.text : "tool:" + e.name + ":" + e.phase), ...extra }});
      return {{ res, messages, seen, ran }};
    }};
    const failure = async (model, reply) => {{ try {{ await turn(model, [reply]); return "no error"; }}
      catch (e) {{ return [e instanceof ApiError, e.status, e.reason]; }} }};
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AssistantOpenAITest(unittest.TestCase):
    """The OpenAI client (ext/assistant/openai.js): the Responses API, stateless, streamed, with function calls."""

    def run_js(self, body: str):
        return js_json(PROVIDER_SETUP.format(mod=js_url("ext/assistant/openai.js"), http=js_url("ext/assistant/http.js")) + body)

    def test_turn_with_a_function_call(self):
        out = self.run_js("""
            const reasoning = { type: "reasoning", id: "rs_1", summary: [], encrypted_content: "ENC" };
            const said = { type: "message", id: "msg_1", role: "assistant", status: "completed", content: [{ type: "output_text", text: "Bakıyorum.", annotations: [] }] };
            const fc = { type: "function_call", id: "fc_1", call_id: "call_1", name: "tablo_sorgula", arguments: '{"duzey":"iller"}', status: "completed" };
            const answer = { type: "message", id: "msg_2", role: "assistant", status: "completed", content: [{ type: "output_text", text: "İstanbul.", annotations: [] }] };
            const usage = (i, c, o) => ({ input_tokens: i, input_tokens_details: { cached_tokens: c }, output_tokens: o });
            const replies = [
              [{ type: "response.created", response: { id: "r1" } },
               { type: "response.output_item.added", output_index: 0, item: { type: "reasoning", id: "rs_1" } }, { type: "response.output_item.done", output_index: 0, item: reasoning },
               { type: "response.output_item.added", output_index: 1, item: { type: "message", id: "msg_1", role: "assistant", content: [] } },
               { type: "response.output_text.delta", output_index: 1, content_index: 0, delta: "Bakı" }, { type: "response.output_text.delta", output_index: 1, content_index: 0, delta: "yorum." },
               { type: "response.output_item.done", output_index: 1, item: said },
               { type: "response.output_item.added", output_index: 2, item: { type: "function_call", id: "fc_1", call_id: "call_1", name: "tablo_sorgula", arguments: "" } },
               { type: "response.function_call_arguments.delta", output_index: 2, delta: '{"duzey":' }, { type: "response.output_item.done", output_index: 2, item: fc },
               { type: "response.completed", response: { id: "r1", model: "gpt-6.2-sol", status: "completed", output: [reasoning, said, fc], usage: usage(100, 60, 30) } }],
              // the last event of this reply carries no output list: the items seen on the way are used instead
              [{ type: "response.output_text.delta", output_index: 0, content_index: 0, delta: "İstanbul." }, { type: "response.output_item.done", output_index: 0, item: answer },
               { type: "response.completed", response: { id: "r2", model: "gpt-6.2-sol", status: "completed", usage: usage(150, 100, 12) } }]];
            const t = await turn("gpt-6.2-sol", replies);
            console.log(JSON.stringify({ ...t, n: calls.length, url: calls[0].url, headers: calls[0].headers, body0: calls[0].body, input1: calls[1].body.input,
              expect: [reasoning, said, fc, answer] }));""")
        self.assertEqual(out["url"], "https://api.openai.com/v1/responses")
        h = {k.lower(): v for k, v in out["headers"].items()}
        self.assertEqual(h["authorization"], "Bearer KEY123")
        b = out["body0"]
        self.assertEqual([b["model"], b["stream"], b["store"]], ["gpt-6.2-sol", True, False])
        self.assertEqual(b["input"], [{"role": "developer", "content": "SYS"}, {"role": "user", "content": "En kalabalık il?"}])
        self.assertEqual(b["tools"][0], {"type": "function", "name": "tablo_sorgula", "description": "Tablo", "strict": False,
                                         "parameters": out["body0"]["tools"][0]["parameters"]})
        self.assertEqual(b["tools"][0]["parameters"]["required"], ["duzey"])
        for absent in ("temperature", "instructions", "previous_response_id"):
            self.assertNotIn(absent, b)
        reasoning, said, fc, answer = out["expect"]
        # every output item goes back in order, reasoning included, then the function's output under the same call_id
        self.assertEqual(out["input1"], [{"role": "developer", "content": "SYS"}, {"role": "user", "content": "En kalabalık il?"}, reasoning, said, fc,
                                         {"type": "function_call_output", "call_id": "call_1", "output": '{"ok":1}'}])
        self.assertEqual(out["messages"][-1], answer)
        self.assertEqual(out["ran"], [["tablo_sorgula", {"duzey": "iller"}]])
        self.assertEqual(out["seen"], ["text:Bakı", "text:yorum.", "tool:tablo_sorgula:start", "tool:tablo_sorgula:done", "text:İstanbul."])
        self.assertEqual(out["res"]["stop"], "end_turn")
        self.assertEqual(out["res"]["usage"], {"input": 90, "cache_read": 160, "cache_write": 0, "output": 42})

    def test_stops_and_errors(self):
        out = self.run_js("""
            const fc = (args) => ({ type: "function_call", id: "fc_1", call_id: "call_9", name: "tablo_sorgula", arguments: args, status: "completed" });
            const cut = await turn("gpt-6.2-sol", [[{ type: "response.incomplete", response: { status: "incomplete", incomplete_details: { reason: "max_output_tokens" }, output: [fc('{"duzey":"iller"}')] } }]]);
            const filtered = await turn("gpt-6.2-sol", [[{ type: "response.incomplete", response: { status: "incomplete", incomplete_details: { reason: "content_filter" }, output: [] } }]]);
            const refused = await turn("gpt-6.2-sol", [[{ type: "response.completed", response: { status: "completed", output: [{ type: "message", role: "assistant", content: [{ type: "refusal", refusal: "Hayır" }] }] } }]]);
            const broken = await turn("gpt-6.2-sol", [[{ type: "response.completed", response: { status: "completed", output: [fc('{"duzey": iller')] } }],
              [{ type: "response.completed", response: { status: "completed", output: [{ type: "message", role: "assistant", content: [{ type: "output_text", text: "ok" }] }] } }]]);
            console.log(JSON.stringify({ cut: [cut.res.stop, cut.ran, cut.messages.at(-1)], filtered: filtered.res.stop, refused: refused.res.stop,
              broken: [broken.res.stop, broken.ran, broken.messages[2]],
              errors: [await failure("gpt-6.2-sol", { status: 401, json: { error: { message: "Incorrect API key provided", type: "invalid_request_error", code: "invalid_api_key" } } }),
                await failure("gpt-6.2-sol", { status: 429, json: { error: { message: "You exceeded your current quota", type: "insufficient_quota", code: "insufficient_quota" } } }),
                await failure("gpt-6.2-sol", { status: 429, json: { error: { message: "Rate limit reached", type: "rate_limit_error", code: "rate_limit_exceeded" } } }),
                await failure("gpt-6.2-sol", { status: 404, json: { error: { message: "The model does not exist", code: "model_not_found" } } }),
                await failure("gpt-6.2-sol", [{ type: "error", code: "server_is_overloaded", message: "busy" }]),
                await failure("gpt-6.2-sol", [{ type: "response.failed", response: { status: "failed", error: { code: "server_error", message: "boom" } } }]),
                await failure("gpt-6.2-sol", [{ type: "response.output_text.delta", delta: "yarım" }])] }));""")
        self.assertEqual(out["cut"][:2], ["max_tokens", []])
        self.assertEqual(out["cut"][2]["call_id"], "call_9")  # the cut-off call is answered, not run
        self.assertEqual([out["filtered"], out["refused"]], ["refusal", "refusal"])
        self.assertEqual(out["broken"][:2], ["end_turn", []])
        self.assertEqual(json.loads(out["broken"][2]["output"]), {"INVALID_JSON": '{"duzey": iller'})
        self.assertEqual([e[2] for e in out["errors"]], ["auth", "credit", "rate_limit", "not_found", "overloaded", "request", "dropped"])
        self.assertEqual(out["errors"][0][:2], [True, 401])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AssistantGeminiTest(unittest.TestCase):
    """The Gemini client (ext/assistant/gemini.js): streamGenerateContent with function declarations."""

    def run_js(self, body: str):
        return js_json(PROVIDER_SETUP.format(mod=js_url("ext/assistant/gemini.js"), http=js_url("ext/assistant/http.js")) + body)

    def test_turn_with_a_function_call(self):
        out = self.run_js("""
            const call = { functionCall: { name: "tablo_sorgula", args: { duzey: "iller" }, id: "fc1" }, thoughtSignature: "SIG" };
            const chunk = (parts, more = {}) => ({ candidates: [{ content: { role: "model", parts }, ...more.candidate }], ...more.top });
            const replies = [
              [chunk([{ text: "Bakı" }]), chunk([{ text: "yorum." }]),
               chunk([call], { candidate: { finishReason: "STOP" }, top: { modelVersion: "gemini-3.8-flash", usageMetadata: { promptTokenCount: 100, cachedContentTokenCount: 40, candidatesTokenCount: 20, thoughtsTokenCount: 5 } } })],
              [chunk([{ text: "İstanbul." }], { candidate: { finishReason: "STOP" }, top: { usageMetadata: { promptTokenCount: 130, candidatesTokenCount: 10 } } })]];
            const t = await turn("gemini-3.8-flash", replies);
            console.log(JSON.stringify({ ...t, n: calls.length, url: calls[0].url, headers: calls[0].headers, body0: calls[0].body, contents1: calls[1].body.contents, call }));""")
        self.assertEqual(out["url"], "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:streamGenerateContent?alt=sse")
        self.assertNotIn("KEY123", out["url"])  # the key travels in a header, never in the address
        h = {k.lower(): v for k, v in out["headers"].items()}
        self.assertEqual(h["x-goog-api-key"], "KEY123")
        b = out["body0"]
        self.assertEqual(b["systemInstruction"], {"parts": [{"text": "SYS"}]})
        self.assertEqual(b["contents"], [{"role": "user", "parts": [{"text": "En kalabalık il?"}]}])
        self.assertNotIn("temperature", json.dumps(b))
        decl = b["tools"][0]["functionDeclarations"][0]
        self.assertEqual([decl["name"], decl["description"]], ["tablo_sorgula", "Tablo"])
        # the schema in the subset Gemini documents: upper-case types, nothing it may not know, a type for every property
        self.assertEqual(decl["parameters"], {"type": "OBJECT", "required": ["duzey"], "properties": {
            "duzey": {"type": "STRING", "enum": ["iller", "ilceler"], "description": "d"},
            "limit": {"type": "INTEGER"},
            "filtreler": {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["deger"], "properties": {"deger": {"type": "STRING", "description": "sayı ya da metin"}}}}}})
        # the model's parts go back as they came, the signature on its own part; only plain text pieces are joined
        self.assertEqual(out["contents1"], [
            {"role": "user", "parts": [{"text": "En kalabalık il?"}]},
            {"role": "model", "parts": [{"text": "Bakıyorum."}, out["call"]]},
            {"role": "user", "parts": [{"functionResponse": {"name": "tablo_sorgula", "id": "fc1", "response": {"ok": 1}}}]}])
        self.assertEqual(out["messages"][-1], {"role": "model", "parts": [{"text": "İstanbul."}]})
        self.assertEqual(out["ran"], [["tablo_sorgula", {"duzey": "iller"}]])
        self.assertEqual(out["seen"], ["text:Bakı", "text:yorum.", "tool:tablo_sorgula:start", "tool:tablo_sorgula:done", "text:İstanbul."])
        self.assertEqual(out["res"]["stop"], "end_turn")
        self.assertEqual(out["res"]["usage"], {"input": 190, "cache_read": 40, "cache_write": 0, "output": 35})

    def test_stops_and_errors(self):
        out = self.run_js("""
            const stop = async (chunk) => (await turn("gemini-3.8-flash", [[chunk]])).res.stop;
            const bad = await turn("gemini-3.8-flash", [[{ candidates: [{ content: { role: "model", parts: [{ functionCall: { name: "tablo_sorgula", args: {} } }] }, finishReason: "STOP" }] }],
              [{ candidates: [{ content: { role: "model", parts: [{ text: "ok" }] }, finishReason: "STOP" }] }]]);
            console.log(JSON.stringify({
              stops: [await stop({ candidates: [{ content: { role: "model", parts: [{ text: "yarım" }] }, finishReason: "MAX_TOKENS" }] }),
                await stop({ candidates: [{ finishReason: "SAFETY" }] }), await stop({ promptFeedback: { blockReason: "PROHIBITED_CONTENT" } }),
                await stop({ candidates: [{ finishReason: "MALFORMED_FUNCTION_CALL" }] })],
              bad: [bad.res.stop, bad.ran, bad.messages[2]],
              url: (await turn("models/özel model", [[{ candidates: [{ content: { role: "model", parts: [{ text: "ok" }] }, finishReason: "STOP" }] }]]), calls.at(-1).url),
              errors: [await failure("gemini-3.8-flash", { status: 400, json: { error: { code: 400, message: "API key not valid. Please pass a valid API key.", status: "INVALID_ARGUMENT", details: [{ reason: "API_KEY_INVALID" }] } } }),
                await failure("gemini-3.8-flash", { status: 429, json: { error: { code: 429, message: "Quota exceeded", status: "RESOURCE_EXHAUSTED" } } }),
                await failure("gemini-3.8-flash", { status: 503, json: [{ error: { code: 503, message: "overloaded", status: "UNAVAILABLE" } }] }),
                await failure("gemini-3.8-flash", { status: 404, json: { error: { code: 404, message: "model not found", status: "NOT_FOUND" } } }),
                await failure("gemini-3.8-flash", { status: 400, json: { error: { code: 400, message: "bad field", status: "INVALID_ARGUMENT" } } }),
                await failure("gemini-3.8-flash", [{ candidates: [{ content: { role: "model", parts: [{ text: "yarım" }] } }] }])] }));""")
        self.assertEqual(out["stops"], ["max_tokens", "refusal", "refusal", "failed"])
        self.assertEqual(out["bad"][:2], ["end_turn", []])  # an input that misses a required field is answered as an error, not run
        self.assertIn("duzey", json.dumps(out["bad"][2]["parts"][0]["functionResponse"]["response"], ensure_ascii=False))
        self.assertNotIn("id", out["bad"][2]["parts"][0]["functionResponse"])  # no id came with the call, none goes back
        self.assertIn("/models/%C3%B6zel%20model:streamGenerateContent", out["url"])  # a typed model name cannot bend the address
        self.assertEqual([e[2] for e in out["errors"]], ["auth", "rate_limit", "overloaded", "not_found", "request", "dropped"])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AssistantProvidersTest(unittest.TestCase):
    def test_provider_list(self):
        out = js_json(f"""
            import {{ PROVIDERS, providerById }} from "{js_url("ext/assistant/providers.js")}";
            console.log(JSON.stringify({{ list: PROVIDERS.map((p) => [p.id, p.host, p.keysUrl, p.models.map((m) => m.id), typeof p.runTurn, typeof p.userMessage,
              p.models.every((m) => m.id && m.name)]), fallback: providerById("yok").id,
              users: PROVIDERS.map((p) => p.userMessage("soru")) }}));""")
        self.assertEqual([p[0] for p in out["list"]], ["anthropic", "openai", "gemini"])
        self.assertEqual([p[1] for p in out["list"]], ["api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com"])
        self.assertEqual(out["list"][0][3], ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"])
        for p in out["list"]:
            self.assertTrue(p[2].startswith("https://"))
            self.assertEqual(len(p[3]), 3)
            self.assertEqual(p[4:], ["function", "function", True])
        self.assertEqual(out["fallback"], "anthropic")
        self.assertEqual(out["users"], [{"role": "user", "content": "soru"}, {"role": "user", "content": "soru"}, {"role": "user", "parts": [{"text": "soru"}]}])


if __name__ == "__main__":
    unittest.main()
