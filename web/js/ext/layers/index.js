// Map-art extension: tile improvements (motorways and major roads, railways, ports, airports), simge yerler and
// protected land, and migration routes, each as a static layer drawn into the cached map (nothing animates; an idle
// map draws no frames), with a switch in the "Map" menu.
//
// Data: infrastructure.json, wonders.json and trade.json (loaded eagerly by main.js right after the first frame;
// app.loadData returns the same promise). A missing file (null) leaves its layers off and their switches harmless.
// Defaults: roads, rail, ports & airports and simge yerler on (roads, rail and hubs only from the region view in: see
// each layer's minRpx), migration routes off.
import { createModel } from "./model.js";
import { makeLayers } from "./layers.js";
import { tips } from "./tips.js";
import { seaLayers } from "./seas.js";

const TOGGLES = [
  { id: "roads", label: "Yollar", icon: "t-road", def: true, title: "Otoyollar ve devlet yolları (Natural Earth, harita çizimi olarak)", layers: ["roads"] },
  { id: "rail", label: "Demir yolları", icon: "t-rail", def: true, title: "Ana ve ikincil demir yolu hatları (Natural Earth, harita çizimi olarak)", layers: ["rail"] },
  { id: "hubs", label: "Limanlar ve havalimanları", icon: "d-harbor", def: true, title: "Elleçlenen yüke göre limanlar (UAB) ve yolcu sayısına göre havalimanları (DHMİ)", layers: ["hubs"] },
  { id: "wonders", label: "Simge yerler", icon: "w-landmark", def: true, title: "UNESCO Dünya Mirası alanları, en büyük millî parklar ve üniversiteler", layers: ["wonders", "protected", "plates"] },
  { id: "trade", label: "Göç akışları", icon: "t-trade", def: false, title: "İller arası en büyük 40 göç akışı (TÜİK); çizgi gerçek güzergâh değildir", layers: ["trade"] },
];

export function install(app) {
  const model = createModel(app.w);
  const on = Object.fromEntries(TOGGLES.map((t) => [t.id, t.def]));
  const layers = makeLayers(model, on, { tips, app });
  for (const l of layers) app.registerStaticLayer(l);
  for (const l of seaLayers(app)) app.registerStaticLayer(l); // sea names and straits: always on

  for (const t of TOGGLES) {
    app.ui.addMapToggle({
      id: t.id, label: t.label, icon: t.icon, title: t.title, default: t.def,
      get: () => on[t.id],
      set: (v) => {
        on[t.id] = !!v;
        app.requestDraw();
      },
    });
  }

  const apply = (name, data) => {
    model.setData(name, data);
    app.requestDraw();
  };
  for (const name of ["infrastructure", "wonders", "trade"]) {
    if (app.data[name] !== undefined) apply(name, app.data[name]);
    else app.loadData(name).then((d) => apply(name, d), (err) => console.warn(`map layers: ${name} failed to load`, err)); // copy-ok: developer log
  }

  // For debugging and the gallery: the model and switches.
  app.mapArt = { model, on, layers };
}
