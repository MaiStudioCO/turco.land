import { css } from "../color.js";
import { esc, popShort } from "../format.js";
import { isCapital } from "../world.js";
import { t } from "../i18n/tr.js";
import { yieldGrid, indicators, indicatorRows, industries, gdpRow, popLine, growthSpan, showPanel } from "./infoPanel.js";

export { indicatorRows };

/**
 * Opens the panel for province `idx` (index into world.json states / states.json).
 * ctx: {w, nation, states (states.json or null), cities, onClose, onPedia, onCity(city)}
 */
export function openStatePanel(idx, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const geo = w.raw.states[idx] || {};
  // states.json (iller) is in the same order as world.json states; fall back to matching by plate (fips).
  let st = ctx.states?.[idx];
  if (st && geo.fips && st.fips && st.fips !== geo.fips) st = ctx.states.find((s) => s.fips === geo.fips);
  st = st || { ...geo };
  const name = st.name || geo.name || t("main.province");
  const plate = st.abbr || geo.abbr || "";
  const count = ctx.states?.length || w.raw.states.length;

  const cities = (ctx.cities || []).filter((c) => (c.states || []).includes(plate)).slice(0, 8);
  const cityRows = cities.length
    ? `<div class="city-list">${cities
        .map((c) => `<button class="city-row" data-city="${esc(c.id)}" title="${esc(c.full || c.name)}">
            <span class="cr-name">${isCapital(c) ? "★ " : ""}${esc(c.name)}${c.kind === "town" ? ` <span class="muted">· ${esc(t("panel.kindTown"))}</span>` : ""}</span>
            <span class="cr-pop">${popShort(c.population)}</span><span class="cr-go" aria-hidden="true">›</span></button>`)
        .join("")}</div>`
    : `<p class="muted">${esc(t("panel.noCities"))}</p>`;

  const hasEcon = st.population != null || st.yields;
  showPanel({
    kind: "state",
    stripe: css(w.stateColor[idx] || [190, 190, 190]),
    title: name,
    sub: esc(t("panel.plate", { plate })),
    headExtra: hasEcon ? popLine(st, growthSpan(st, n)) : "",
    sections: [
      st.yields && { title: esc(t("panel.yieldsRank", { n: count })), html: `<div class="yield-grid">${yieldGrid(nation, st.yields, st.ranks, count)}</div>` },
      hasEcon && { title: esc(t("panel.indicators")), html: indicators(st, n) + gdpRow(st) },
      st.jobs && { title: esc(t("panel.sectors")), html: industries(st, nation, 8) },
      { title: esc(t("panel.cities")), html: cityRows },
      !hasEcon && { title: esc(t("panel.data")), html: `<p class="muted">${esc(t("panel.noStates"))}</p>` },
    ],
    foot: esc(t("panel.footState", { src: nation.vintage, gdp: nation.gdp_vintage || "–", n: count })),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-city]").forEach((b) => {
        b.onclick = () => {
          const c = ctx.cities.find((x) => x.id === b.dataset.city);
          if (c) ctx.onCity(c);
        };
      });
    },
  });
}
