// Sea and lake names, and the two straits: static layers drawn into the cached map, always on.
//
// The 8 km hexes make the İstanbul and Çanakkale straits land (world.json notes.water says why), so the Marmara would
// look like a lake; each strait is drawn as a water stroke along a hand polyline so it visibly joins the Black Sea and
// the Aegean. Labels sit at fixed lon/lat projected with world.json `projection` (the pipeline's Albers; keep in sync
// with pipeline/core/geo.py). Only Turkish waters are named; no foreign place is labelled.
import { LABEL_FONT } from "../../world.js";

const RAD = Math.PI / 180;
const RE = 6371.0088;

/** lon/lat → map km with the pipeline's Albers equal-area conic and MapProjection offsets; null without one. */
export function projector(projection) {
  if (!projection || !projection.albers) return null;
  const { lat1, lat2, lat0, lon0 } = projection.albers;
  const n = (Math.sin(lat1 * RAD) + Math.sin(lat2 * RAD)) / 2;
  const c = Math.cos(lat1 * RAD) ** 2 + 2 * n * Math.sin(lat1 * RAD);
  const rho0 = (RE * Math.sqrt(c - 2 * n * Math.sin(lat0 * RAD))) / n;
  return (lon, lat) => {
    const rho = (RE * Math.sqrt(c - 2 * n * Math.sin(lat * RAD))) / n;
    const th = n * (lon - lon0) * RAD;
    const x = rho * Math.sin(th), y = rho0 - rho * Math.cos(th);
    return [x - projection.min_x + projection.margin, projection.max_y - y + projection.margin];
  };
}

// name, lon, lat, kind (sea | lake), size (relative), angle (degrees; the Aegean reads upward along the open water
// west of Midilli and Sakız, so the name never runs over the islands or into the map's left edge)
const NAMES = [
  ["Karadeniz", 35.0, 42.6, "sea", 1.0],
  ["Marmara Denizi", 28.2, 40.75, "sea", 0.62],
  ["Ege Denizi", 25.45, 38.7, "sea", 0.72, -90],
  ["Akdeniz", 32.5, 35.6, "sea", 1.0],
  ["Van Gölü", 42.85, 38.65, "lake", 0.5],
  ["Tuz Gölü", 33.4, 38.8, "lake", 0.45],
];

// Hand polylines (lon, lat), from the outer sea into the Marmara.
const STRAITS = [
  { name: "İstanbul Boğazı", pts: [[29.14, 41.24], [29.11, 41.19], [29.07, 41.14], [29.06, 41.1], [29.04, 41.06], [29.01, 41.02], [28.99, 40.98]] },
  { name: "Çanakkale Boğazı", pts: [[26.15, 40.03], [26.26, 40.08], [26.36, 40.13], [26.4, 40.19], [26.46, 40.26], [26.58, 40.34], [26.68, 40.41], [26.78, 40.46]] },
];

const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export function seaLayers(app) {
  let cache = null; // {proj, labels:[{text,x,y,kind,size}], straits:[[x,y]...]}
  const prepared = () => {
    const p = app.w?.raw?.projection;
    if (cache && cache.p === p) return cache;
    const f = projector(p);
    cache = f ? {
      p,
      labels: NAMES.map(([text, lon, lat, kind, size, angle = 0]) => ({ text, kind, size, angle, xy: f(lon, lat) })),
      straits: STRAITS.map((s) => s.pts.map(([lon, lat]) => f(lon, lat))),
    } : { p, labels: [], straits: [] };
    return cache;
  };

  const straits = {
    id: "straits", z: 52,
    visible: () => prepared().straits.length > 0,
    sig: () => "v1",
    draw(ctx, vp, w, o) {
      const px = 1 / o.s;
      for (const line of prepared().straits) {
        ctx.beginPath();
        line.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.strokeStyle = "rgba(20,48,74,.55)"; // a darker bank under the water
        ctx.lineWidth = Math.max(4.2, 4.5 * px);
        ctx.stroke();
        ctx.strokeStyle = "#2d6d97"; // terrain.js "Coast" water
        ctx.lineWidth = Math.max(2.6, 2.8 * px);
        ctx.stroke();
      }
    },
  };

  const labels = {
    id: "sea-names", z: 59,
    visible: () => prepared().labels.length > 0,
    sig: () => "v1",
    draw(ctx, vp, w, o) {
      const Rpx = o.Rpx;
      const fade = 1 - smooth(22, 40, Rpx); // the names give way to the hexes up close
      if (fade <= 0) return;
      for (const l of prepared().labels) {
        if (l.kind === "lake" && Rpx < 2.2) continue;
        const [x, y] = l.xy;
        if (x < vp.x0 - 400 || x > vp.x1 + 400 || y < vp.y0 - 200 || y > vp.y1 + 200) continue;
        const sizePx = Math.min(34, Math.max(11, 9 * Math.sqrt(Rpx))) * l.size * (l.kind === "lake" ? 1.25 : 1);
        ctx.save();
        ctx.translate(x, y);
        ctx.scale(1 / o.s, 1 / o.s);
        if (l.angle) ctx.rotate(l.angle * RAD);
        ctx.font = `italic ${sizePx.toFixed(1)}px ${LABEL_FONT}`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.letterSpacing = `${(sizePx * (l.kind === "sea" ? 0.28 : 0.12)).toFixed(1)}px`;
        ctx.lineWidth = Math.max(1.5, sizePx * 0.08);
        ctx.strokeStyle = `rgba(8,22,38,${0.55 * fade})`;
        ctx.fillStyle = `rgba(196,222,240,${(l.kind === "sea" ? 0.78 : 0.86) * fade})`;
        ctx.strokeText(l.text, 0, 0);
        ctx.fillText(l.text, 0, 0);
        ctx.letterSpacing = "0px";
        ctx.restore();
      }
    },
  };
  return [straits, labels];
}
