"""Göç yolları (trade.json): the largest migration flows between provinces, drawn like strategy-map trade routes.

Every route has "kind": "migration": zones are provinces anchored on their city banners, routes are people moving in
both directions between two provinces.
"""

from __future__ import annotations

import heapq
import json
import math
from pathlib import Path

from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["tuik_goc", "cities.json", "infrastructure.json", "world.json"]
PRODUCES = ["trade.json"]

TOP_N = 40
MIN_KM = 150
STEP_COST = {"otoyol": 1.0, "devlet": 1.4, "rail": 1.8, "land": 4.0, "water": 10.0}
RULE = (f"İki il arasında iki yönde taşınan kişi sayısına göre en büyük {TOP_N} göç akışı; şehirleri birbirine "
        f"{MIN_KM} km'den yakın il çiftleri atlanır (TÜİK, iller arası göç).")
PATH_NOTE = ("TÜİK kimin nereden nereye taşındığını kaydeder, hangi yolu kullandığını değil: çizgi iki şehir "
             "arasında bir çizim yardımıdır, bir güzergâh değildir.")


def road_graph(infra: dict | None) -> dict:
    cost: dict = {}
    if not infra:
        return cost
    classes = [c["id"] for c in infra.get("road_classes", [])]
    for a, b, *_ in infra.get("rail", []):
        cost[(a, b)] = STEP_COST["rail"]
    for a, b, cls, *_ in infra.get("roads", []):
        cost[(a, b)] = min(cost.get((a, b), 99), STEP_COST.get(classes[cls] if cls < len(classes) else "devlet", 1.4))
    return cost


def shortest_path(grid: HexGrid, owner: list, links: dict, src: int, dst: int) -> list[int]:
    """Cheapest chain of neighbouring cells from src to dst (Dijkstra with an A* bound)."""
    def h(c):
        x0, y0 = grid.center(*grid.col_row(c))
        x1, y1 = grid.center(*grid.col_row(dst))
        return math.hypot(x1 - x0, y1 - y0) / (math.sqrt(3) * grid.radius) * STEP_COST["otoyol"]

    best, prev = {src: 0.0}, {}
    heap = [(h(src), 0.0, src)]
    while heap:
        _, d, c = heapq.heappop(heap)
        if c == dst:
            break
        if d > best.get(c, math.inf):
            continue
        for n in grid.neighbours(c):
            step = links.get((c, n) if c < n else (n, c))
            if step is None:
                step = STEP_COST["land"] if owner[n] >= 0 else STEP_COST["water"]
            nd = d + step
            if nd < best.get(n, math.inf):
                best[n], prev[n] = nd, c
                heapq.heappush(heap, (nd + h(n), nd, n))
    if dst not in best:
        return []
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    return path[::-1]


def make_routes(flows: list[dict], anchor: dict[str, int], grid: HexGrid, owner: list, links: dict,
                top_n: int = TOP_N, min_km: float = MIN_KM) -> list[dict]:
    pair: dict[tuple[str, str], dict] = {}
    for f in flows:
        a, b = sorted((f["from"], f["to"]))
        p = pair.setdefault((a, b), {"a_to_b": 0, "b_to_a": 0})
        p["a_to_b" if f["from"] == a else "b_to_a"] += f["people"]
    out = []
    for (a, b), p in pair.items():
        if a not in anchor or b not in anchor:
            continue
        ca, cb = anchor[a], anchor[b]
        dist = math.dist(grid.center(*grid.col_row(ca)), grid.center(*grid.col_row(cb)))
        if dist < min_km:
            continue
        out.append({"a": a, "b": b, "people": p["a_to_b"] + p["b_to_a"], "a_to_b": p["a_to_b"], "b_to_a": p["b_to_a"],
                    "net_to_b": p["a_to_b"] - p["b_to_a"], "dist_km": round(dist)})
    out.sort(key=lambda r: -r["people"])
    out = out[:top_n]
    for rank, r in enumerate(out, 1):
        r["rank"] = rank
        r["path"] = shortest_path(grid, owner, links, anchor[r["a"]], anchor[r["b"]])
    return out


def national_people(flows: list[dict]) -> int:
    """Everyone who moved from one il to another in the year (a move within an il is not in the table, but skip it)."""
    return sum(f["people"] for f in flows if f["to"] != f["from"])


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    infra_path = WEB_DATA / "infrastructure.json"
    infra = json.loads(infra_path.read_text(encoding="utf-8")) if infra_path.exists() else None
    grid = HexGrid(**world["grid"])
    goc = load_interim("tuik_goc")
    city = {c["id"]: c for c in cities if c["kind"] == "city"}
    anchor = {p: c["cell"] for p, c in city.items()}
    routes = make_routes(goc["flows"], anchor, grid, world["owner"], road_graph(infra))
    zones = [{"id": p, "name": c["name"], "short": c["name"],
              "anchor": {"cell": c["cell"], "x": c["x"], "y": c["y"], "city": p}} for p, c in sorted(city.items())]
    print(f"    {len(routes)} routes, largest {routes[0]['people']:,} people" if routes else "    no routes")
    write_web("trade.json", {
        "version": 1, "kind": "migration", "vintage": f"TÜİK iller arası göç {goc['year']}", "year": goc["year"],
        "sources": ["tuik_goc", "natural_earth_roads"], "rule": RULE, "path_note": PATH_NOTE,
        "units": {"people": "kişi"}, "national": {"people": national_people(goc["flows"])}, "zones": zones,
        "routes": routes,
    })


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = Path(web_dir) / "trade.json"
    if not p.exists():
        return [("NOTE", "trade.json missing")]
    d = json.loads(p.read_text())
    if d.get("kind") != "migration":
        return [("NOTE", "trade.json: not a migration file")]
    ranks = [r["rank"] for r in d["routes"]]
    ok = ranks == list(range(1, len(ranks) + 1)) and all(r["people"] == r["a_to_b"] + r["b_to_a"] for r in d["routes"])
    return [("PASS" if ok else "FAIL", f"trade.json: {len(ranks)} migration routes, ranks and sums consistent"
             if ok else "trade.json: ranks or both-direction sums are inconsistent")]
