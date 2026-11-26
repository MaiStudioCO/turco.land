// Ulaşım ve göç advisor: the 40 largest göç yolları between iller (trade.json, TÜİK), the busiest ports (UAB) and
// airports (DHMİ), and the road and rail art (infrastructure.json).
import { esc, fin, el as mk } from "../core/util.js";
import { int, count3, signedPct } from "../core/fmt.js";
import { barList, stackedBars, swatchLegend, sizeLegend } from "../core/charts.js";
import { section, tiles, segmented, mapPicker, sourcesHtml } from "../core/view.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { t } from "../../../i18n/tr.js";

export const SECTIONS = [t("com.sec.routes"), t("com.sec.ports"), t("com.sec.airports"), t("com.sec.map"), t("com.sec.network")];

const ROUTE_COLOR = "#c9a0e0", PORT_COLOR = "#4f9ad6", AIR_COLOR = "#e6cf86";

export async function mount(ctx) {
  const { app, el, link, data } = ctx;
  const [trade, infra] = await Promise.all([app.loadData("trade").catch(() => null), app.loadData("infrastructure").catch(() => null)]);
  if (!trade && !infra) {
    el.innerHTML = `<p class="adv-empty pad">${esc(t("com.none"))}</p>`;
    return {};
  }
  const grid = app.w.grid;
  const metros = data.levels.metros;
  const api = { hotRoute: null };

  // --- headline -------------------------------------------------------------------------------------------------
  const airports = (infra?.airports || []).map((a) => ({ ...a, key: `a${a.id}` }));
  const ports = (infra?.ports || []).map((p) => ({ ...p, key: `p${p.id}` }));
  const pax = airports.reduce((a, x) => a + (x.passengers || 0), 0);
  const tons = ports.reduce((a, x) => a + (x.tons || 0), 0);
  el.insertAdjacentHTML("beforeend", tiles([
    { label: t("com.tilePax"), value: count3(pax), sub: t("com.tilePaxSub", { year: airports[0]?.year || "" }) },
    { label: t("com.tileTons"), value: t("com.tons", { n: count3(tons) }), sub: t("com.tileTonsSub", { year: ports[0]?.year || "" }) },
    { label: t("com.tileMoves"), value: count3(trade?.national?.people), sub: t("com.tileMovesSub", { year: trade?.year || "" }) },
  ]));

  // --- the map: net göç hızı --------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  mapPicker(ctx, mapRow, {
    value: "migration",
    options: [{ value: "migration", label: t("pop.lensMigration"), lens: () => "migration" }, { value: "terrain", label: t("pop.lensTerrain"), lens: () => null }],
  });

  // --- göç yolları ----------------------------------------------------------------------------------------------
  let routes = [], routeCells = new Map(), routeBars = null;
  const st = { route: null };
  const rDetail = mk("div", "adv-detail");
  if (trade) {
    const zoneById = new Map((trade.zones || []).map((z) => [z.id, z]));
    const zName = (id) => zoneById.get(id)?.short || zoneById.get(id)?.name || id;
    routes = (trade.routes || []).map((r) => {
      const pts = (r.path || []).filter((c) => c >= 0 && c < grid.size).map((c) => [grid.cx(c), grid.cy(c)]);
      return { ...r, key: `${r.a}-${r.b}`, label: `${zName(r.a)} ⇄ ${zName(r.b)}`, pts, path2d: smoothPath(pts) };
    });
    routes.forEach((r) => { for (const c of r.path || []) { if (!routeCells.has(c)) routeCells.set(c, []); routeCells.get(c).push(r); } });
    for (const list of routeCells.values()) list.sort((a, b) => b.people - a.people);
    const vMax = Math.max(1, ...routes.map((r) => r.people));

    const rBody = section(el, { title: SECTIONS[0], kicker: esc(trade.vintage || ""), note: esc(trade.rule || "") });
    const rHost = mk("div");
    rBody.append(rHost, rDetail);
    rBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(trade.path_note || "")} ${esc(t("com.widthNote"))}</p>`);

    const routeHighlight = (r) => {
      const cells = new Set(), cities = new Set();
      for (const id of [r.a, r.b]) {
        const z = zoneById.get(id);
        if (z?.anchor?.city) cities.add(z.anchor.city);
        for (const c of metros.byKey.get(id)?.ref.footprint || []) cells.add(c);
      }
      return { cells, cities, label: r.label };
    };
    routeBars = barList(rHost, {
      rank: true, ariaLabel: SECTIONS[0], max: vMax,
      rows: routes.map((r) => ({
        key: r.key, label: r.label, value: r.people, text: t("pop.nPeople", { n: count3(r.people) }), color: ROUTE_COLOR,
        sub: `${zName(r.a)} → ${zName(r.b)} ${count3(r.a_to_b)} · ${zName(r.b)} → ${zName(r.a)} ${count3(r.b_to_a)}`,
      })),
      onHover: (row) => {
        const r = row ? routes.find((x) => x.key === row.key) : null;
        setHotRoute(r);
        link.hover(r ? routeHighlight(r) : null);
      },
      onClick: (row) => selectRoute(routes.find((x) => x.key === row.key)),
    });
    function selectRoute(r) {
      st.route = st.route === r ? null : r;
      routeBars?.setSelected(st.route?.key ?? null);
      drawRouteDetail();
      redraw();
      if (st.route) frameRoute(st.route);
    }
    function frameRoute(r) {
      if (!r.pts.length) return;
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const [x, y] of r.pts) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      const R = grid.R * 3;
      frameBox(app, { x0: x0 - R, y0: y0 - R, x1: x1 + R, y1: y1 + R }, { pad: 40, maxScale: 2.6 });
    }
    function drawRouteDetail() {
      const r = st.route;
      if (!r) { rDetail.innerHTML = ""; return; }
      const net = r.b_to_a - r.a_to_b; // > 0: a gains
      const gainer = net >= 0 ? zName(r.a) : zName(r.b);
      rDetail.innerHTML = `<div class="adv-card-detail">
        <h4 class="adv-h4">#${r.rank} ${esc(zName(r.a))} ⇄ ${esc(zName(r.b))}</h4>
        ${tiles([
          { label: t("com.moved"), value: count3(r.people), sub: t("com.bothWays") },
          { label: t("com.net"), value: count3(Math.abs(net)), sub: t("com.netTo", { name: gainer }) },
          { label: t("com.distance"), value: `${int(r.dist_km)} km`, sub: t("com.distanceSub") },
        ])}
        <button type="button" class="adv-mini" data-unpin>${esc(t("adv.close"))}</button></div>`;
      rDetail.querySelector("[data-unpin]").addEventListener("click", () => selectRoute(st.route));
    }

    // The routes overlay: all routes (unless the map-art layer already draws them), the hovered one on top.
    const tradeLayerOn = () => {
      try { return (app.staticLayers?.() || []).some((l) => /trade/i.test(l.id) && (typeof l.visible !== "function" || l.visible())); } catch { return false; }
    };
    const overlayOff = app.registerOverlay({
      id: "adv-commerce-routes", z: 18, space: "world",
      draw(ctx2, cam) {
        const s = cam.scale;
        ctx2.save();
        ctx2.lineCap = "round";
        ctx2.lineJoin = "round";
        const hot = api.hotRoute || st.route;
        if (!tradeLayerOn()) {
          for (const r of routes) {
            if (r === hot) continue;
            const wpx = 1.2 + 4.5 * Math.sqrt(r.people / vMax);
            ctx2.strokeStyle = "rgba(10,8,4,.55)";
            ctx2.lineWidth = (wpx + 2) / s;
            ctx2.stroke(r.path2d);
            ctx2.strokeStyle = "rgba(201,160,224,.85)";
            ctx2.lineWidth = wpx / s;
            ctx2.stroke(r.path2d);
          }
        }
        if (hot) {
          const wpx = 2.5 + 5 * Math.sqrt(hot.people / vMax);
          ctx2.strokeStyle = "rgba(10,8,4,.9)";
          ctx2.lineWidth = (wpx + 4) / s;
          ctx2.stroke(hot.path2d);
          ctx2.strokeStyle = "#ffd36a";
          ctx2.lineWidth = wpx / s;
          ctx2.stroke(hot.path2d);
          for (const p of [hot.pts[0], hot.pts[hot.pts.length - 1]]) {
            if (!p) continue;
            ctx2.beginPath();
            ctx2.arc(p[0], p[1], 5 / s, 0, Math.PI * 2);
            ctx2.fillStyle = "#fff3c4";
            ctx2.fill();
            ctx2.strokeStyle = "rgba(10,8,4,.9)";
            ctx2.lineWidth = 1.5 / s;
            ctx2.stroke();
          }
        }
        ctx2.restore();
      },
    });
    ctx.cleanup(() => overlayOff?.());
    api.selectRoute = selectRoute;
  }
  function setHotRoute(r) {
    if (api.hotRoute === r) return;
    api.hotRoute = r || null;
    redraw();
  }
  function redraw() { app.requestDraw(); }

  // --- ports and airports ---------------------------------------------------------------------------------------
  let portBars = null, airBars = null, portBubbles = null, airBubbles = null;
  const provinceName = (plate) => data.levels.states.byKey.get(plate)?.name || plate || "";
  if (infra) {
    const v = infra.vintage || {};
    const pBody = section(el, { title: SECTIONS[1], kicker: esc(v.ports || ""), note: `${esc(infra.rules?.ports || "")} ${esc(t("com.portsSplit"))}` });
    const PK = [{ key: "international", label: t("com.intl"), color: "#4f9ad6" }, { key: "cabotage", label: t("com.cabotage"), color: "#8fcbb8" }, { key: "transit", label: t("com.transit"), color: "#d9a457" }];
    const portHover = (p) => {
      link.hover(p ? { cells: new Set(p.cell != null ? [p.cell] : []), label: p.name } : null);
      portBubbles?.setHot(p ? p.key : null);
    };
    portBars = stackedBars(pBody, {
      rows: ports.slice(0, 15).map((p) => ({ key: p.key, label: p.name, sub: provinceName(p.state), parts: { international: p.international, cabotage: p.cabotage, transit: p.transit }, total: p.tons, text: t("com.tons", { n: count3(p.tons) }) })),
      keys: PK, fmt: (x) => t("com.tons", { n: count3(x) }), ariaLabel: SECTIONS[1],
      onHover: (x) => portHover(x ? ports.find((p) => p.key === x.row.key) : null),
      onClick: (x) => flyTo(ports.find((p) => p.key === x.row.key)),
    });
    pBody.insertAdjacentHTML("beforeend", swatchLegend(PK) + `<p class="adv-note">${esc(t("com.portsTop", { n: int(ports.length) }))}</p>`);

    const aBody = section(el, { title: SECTIONS[2], kicker: esc(v.airports || ""), note: esc(infra.rules?.airports || "") });
    let aMode = "pax";
    const aHost = mk("div");
    segmented(aBody, { label: t("adv.rankBy"), value: aMode, options: [{ value: "pax", label: t("com.passengers") }, { value: "cargo", label: t("com.cargo") }], onChange: (x) => { aMode = x; drawAir(); } });
    aBody.appendChild(aHost);
    const airHover = (a) => {
      link.hover(a ? { cells: new Set(a.cell != null ? [a.cell] : []), label: a.name } : null);
      airBubbles?.setHot(a ? a.key : null);
    };
    function drawAir() {
      aHost.innerHTML = "";
      const k = aMode === "pax" ? "passengers" : "cargo_t";
      const list = airports.filter((a) => fin(a[k])).sort((a, b) => b[k] - a[k]).slice(0, 15);
      airBars = barList(aHost, {
        rank: true, ariaLabel: SECTIONS[2],
        rows: list.map((a) => {
          const ch = aMode === "pax" && fin(a.passengers_prev) && a.passengers_prev > 0 ? a.passengers / a.passengers_prev - 1 : null;
          return {
            key: a.key, label: a.name, value: a[k],
            text: aMode === "pax" ? count3(a[k]) : t("com.tons", { n: count3(a[k]) }),
            sub: aMode === "pax" ? (fin(ch) ? t("com.vsYear", { ch: signedPct(ch), year: a.year - 1 }) : provinceName(a.state)) : provinceName(a.state),
            tone: fin(ch) ? (ch >= 0 ? "good" : "bad") : undefined, color: AIR_COLOR,
          };
        }),
        onHover: (r) => airHover(r ? airports.find((a) => a.key === r.key) : null),
        onClick: (r) => flyTo(airports.find((a) => a.key === r.key)),
      });
      aHost.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(aMode === "pax" ? t("com.paxNote") : t("com.cargoNote"))}</p>`);
    }
    drawAir();

    // On the map: circles for ports (tonnes) and airports (passengers).
    const mBody = section(el, { title: SECTIONS[3] });
    let show = "both";
    segmented(mBody, {
      label: t("land.showAs"), value: show,
      options: [{ value: "both", label: t("com.showBoth") }, { value: "ports", label: SECTIONS[1] }, { value: "air", label: SECTIONS[2] }, { value: "none", label: t("com.showRoutes") }],
      onChange: (x) => { show = x; drawSites(); },
    });
    const sizeBox = mk("div");
    mBody.appendChild(sizeBox);
    portBubbles = ctx.bubbles("ports", {
      rMax: 20, alpha: 0.5,
      tip: (b) => t("com.portTip", { name: esc(b.it.name), tons: count3(b.it.tons), year: esc(b.it.year), rank: esc(b.it.rank), intl: count3(b.it.international), cab: count3(b.it.cabotage), tr: count3(b.it.transit) }),
      onHover: (b) => portBars?.setHot(b ? b.key : null),
      onClick: (b) => { portBars?.setHot(b.key); flyTo(b.it); },
    });
    airBubbles = ctx.bubbles("airports", {
      rMax: 16, alpha: 0.5,
      tip: (b) => t("com.airTip", { name: esc(b.it.name), hub: esc(infra.hubs?.[b.it.hub] || ""), pax: count3(b.it.passengers) }),
      onHover: (b) => airBars?.setHot(b ? b.key : null),
      onClick: (b) => { airBars?.setHot(b.key); flyTo(b.it); },
    });
    function drawSites() {
      const pMax = Math.max(1, ...ports.map((p) => p.tons || 0)), aMax = Math.max(1, ...airports.map((a) => a.passengers || 0));
      portBubbles.set(show === "both" || show === "ports" ? ports.filter((p) => fin(p.tons)).map((p) => ({ key: p.key, x: p.x, y: p.y, value: p.tons, color: PORT_COLOR, it: p })) : [], { vMax: pMax });
      airBubbles.set(show === "both" || show === "air" ? airports.filter((a) => fin(a.passengers) && a.hub && a.hub !== "N").map((a) => ({ key: a.key, x: a.x, y: a.y, value: a.passengers, color: AIR_COLOR, it: a })) : [], { vMax: aMax });
      sizeBox.innerHTML = (show === "both" || show === "ports" ? sizeLegend([10e6, 50e6], (x) => 20 * Math.sqrt(x / pMax), (x) => t("com.tons", { n: count3(x) }), t("com.portsLegend")) : "")
        + (show === "both" || show === "air" ? sizeLegend([5e6, 40e6], (x) => 16 * Math.sqrt(x / aMax), (x) => count3(x), t("com.airLegend")) : "");
    }
    drawSites();

    // Roads and rail: the counts and rules (the map-art layers draw them; switches live in the Map menu).
    const nBody = section(el, { title: SECTIONS[4], open: false });
    const nRoad = [0, 0], nRail = [0, 0];
    for (const r of infra.roads || []) nRoad[r[2]] = (nRoad[r[2]] || 0) + 1;
    for (const r of infra.rail || []) nRail[r[2]] = (nRail[r[2]] || 0) + 1;
    const links = (n) => esc(t("com.hexLinks", { n: int(n) }));
    nBody.innerHTML = `<p class="adv-note">${(infra.road_classes || []).map((c, i) => `<b>${esc(c.name)}</b>: ${links(nRoad[i] || 0)}`).join(" · ")}<br>${(infra.rail_tiers || []).map((c, i) => `<b>${esc(c.name)}</b>: ${links(nRail[i] || 0)}`).join(" · ")}</p>
      <p class="adv-note">${esc(infra.rules?.roads || "")}</p><p class="adv-note">${esc(infra.rules?.rail || "")}</p>
      <p class="adv-note">${esc(t("com.mapMenu"))}</p>`;
  }
  function flyTo(p) {
    if (!p) return;
    focusPoint(app, p.x, p.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3)));
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [...new Set([...(trade?.sources || []), ...(infra?.sources || []), "tuik_nip"])], [
    esc(t("com.cavArcs")),
    esc(t("com.cavMoves")),
    esc(t("com.cavPorts")),
    esc(t("com.cavRoads")),
  ]));

  return {
    onMapHover(h) {
      if (!routes.length) return;
      const list = h.cell >= 0 ? routeCells.get(h.cell) || [] : [];
      const fromLayer = h.item?.kind === "route" ? routes.find((x) => x.a === h.item.data?.route?.a && x.b === h.item.data?.route?.b) : null;
      const r = fromLayer || list[0] || null;
      if (h.item?.kind === "port") portBars?.setHot(`p${h.item.data?.id}`);
      if (h.item?.kind === "airport") airBars?.setHot(`a${h.item.data?.id}`);
      routeBars?.setHot(r ? r.key : null);
      setHotRoute(r);
    },
    onMapClick(ev) {
      if (ev.item?.kind === "port" || ev.item?.kind === "airport") { flyTo(ev.item.data); return true; }
      const list = ev.item?.kind === "route" ? routes.filter((x) => x.a === ev.item.data?.route?.a && x.b === ev.item.data?.route?.b) : ev.cell >= 0 ? routeCells.get(ev.cell) || [] : [];
      const r = list[0];
      if (r && !ev.city) { api.selectRoute?.(r); return true; }
      return false;
    },
    onEscape() {
      if (st.route) { api.selectRoute?.(st.route); return true; }
      return false;
    },
  };
}

/** A smooth Path2D through hex-centre points (quadratic curves through the midpoints), in km. */
function smoothPath(pts) {
  const p = new Path2D();
  if (!pts.length) return p;
  p.moveTo(pts[0][0], pts[0][1]);
  if (pts.length === 2) { p.lineTo(pts[1][0], pts[1][1]); return p; }
  for (let i = 1; i < pts.length - 1; i++) {
    const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
    p.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
  }
  const l = pts[pts.length - 1];
  p.lineTo(l[0], l[1]);
  return p;
}
