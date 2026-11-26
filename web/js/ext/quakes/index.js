// Earthquakes ("Depremler"): epicentres from earthquakes.json (USGS history, AFAD recent) as circles sized by
// magnitude, a static map layer with a Map-menu switch (off by default). The file loads the first time the switch is
// turned on. Larger events show at national zoom, smaller ones as hexes grow; named notable events get a ring.
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fmtMag = (m) => Number(m).toFixed(1).replace(".", ",");

export function install(app) {
  const state = { on: false, data: null, loading: false, events: [], notable: new Map() };
  const stateName = (plate) => (app.data.world?.states || []).find((s) => s.fips === plate)?.name || plate;
  const minMag = (Rpx) => (Rpx < 6 ? 6 : Rpx < 14 ? 5 : 4);
  const radiusKm = (mag) => 1.6 * Math.pow(1.75, mag - 4);

  function prepare(d) {
    const cols = d?.events?.columns || [];
    const at = (k) => cols.indexOf(k);
    const [it, im, ix, iy, ist] = ["t", "mag", "x", "y", "state"].map(at);
    state.events = (d?.events?.rows || []).map((r) => ({ t: r[it], mag: r[im], x: r[ix], y: r[iy], state: r[ist] }))
      .sort((a, b) => a.mag - b.mag); // big ones drawn last, on top
    state.recent = (d?.recent || []).map((r) => ({ t: r.t, mag: r.mag, x: r.x, y: r.y, state: r.state, recent: true }));
    state.notable = new Map((d?.notable || []).map((n) => [`${n.date}|${n.mag}`, n]));
    state.data = d;
  }

  function ensureData() {
    if (state.data || state.loading) return;
    state.loading = true;
    app.loadData("earthquakes").then((d) => {
      state.loading = false;
      prepare(d);
      app.requestDraw();
    }, (err) => {
      state.loading = false; // the next switch-on tries again
      console.warn("depremler: earthquakes.json failed to load", err); // copy-ok: developer warning
    });
  }

  app.registerStaticLayer({
    id: "quakes", z: 63,
    visible: () => state.on && !!state.data,
    sig: () => (state.data ? "v1" : "none"),
    draw(ctx, vp, w, o) {
      const lim = minMag(o.Rpx);
      const px = 1 / o.s;
      for (const e of [...state.events, ...(state.recent || [])]) {
        if (!e.recent && e.mag < lim) continue;
        if (e.x < vp.x0 - 20 || e.x > vp.x1 + 20 || e.y < vp.y0 - 20 || e.y > vp.y1 + 20) continue;
        const r = Math.max(radiusKm(e.mag), 2.2 * px);
        ctx.beginPath();
        ctx.arc(e.x, e.y, r, 0, Math.PI * 2);
        ctx.fillStyle = e.recent ? "rgba(255,170,40,.55)" : e.mag >= 7 ? "rgba(200,30,30,.55)" : e.mag >= 6 ? "rgba(215,70,40,.42)" : "rgba(220,110,60,.3)";
        ctx.fill();
        ctx.lineWidth = Math.max(0.6 * px, r * 0.08);
        ctx.strokeStyle = e.recent ? "rgba(140,70,0,.9)" : "rgba(110,20,10,.75)";
        ctx.stroke();
        if (state.notable.has(`${e.t}|${e.mag}`)) {
          ctx.beginPath();
          ctx.arc(e.x, e.y, r + 3 * px, 0, Math.PI * 2);
          ctx.lineWidth = 1.6 * px;
          ctx.strokeStyle = "rgba(255,240,210,.95)";
          ctx.stroke();
        }
      }
    },
    hit(x, y, Rpx) {
      const lim = minMag(Rpx);
      let best = null;
      for (const e of [...state.events, ...(state.recent || [])]) {
        if (!e.recent && e.mag < lim) continue;
        const d = Math.hypot(e.x - x, e.y - y);
        if (d <= Math.max(radiusKm(e.mag), 3) && (!best || e.mag > best.mag)) best = e;
      }
      return best;
    },
    tooltip(e) {
      const n = state.notable.get(`${e.t}|${e.mag}`);
      const head = n ? `<b>${esc(n.name)}</b><br>` : "";
      const when = String(e.t).slice(0, 10);
      const src = e.recent ? "AFAD, son günlerdeki depremler" : "USGS kataloğu";
      return `${head}M${fmtMag(e.mag)} · ${esc(when)} · ${esc(stateName(e.state))}<br><span class="muted">${src}</span>`;
    },
  });

  app.ui.addMapToggle({
    id: "quakes", label: "Depremler", icon: "l-disasters", default: false,
    title: "1900'den bugüne 4 ve üzeri büyüklükteki depremler (USGS) ve son günlerin depremleri (AFAD)",
    get: () => state.on,
    set: (v) => {
      state.on = !!v;
      if (state.on) ensureData();
      app.requestDraw();
    },
  });
}
