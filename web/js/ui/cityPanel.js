import { css } from "../color.js";
import { esc } from "../format.js";
import { isCapital } from "../world.js";
import { t } from "../i18n/tr.js";
import { yieldGrid, indicators, industries, gdpRow, popLine, growthSpan, showPanel, hidePanel } from "./infoPanel.js";

/**
 * A city (il merkezi: its figures are the whole province's, labelled "il geneli") or a town (ilçe merkezi: name,
 * population and province only).
 * ctx: {w, nation, states (states.json or null), onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);
  const town = city.kind === "town";

  // The city's province as a link to its panel.
  const provinces = (city.states || [])
    .map((plate) => ({ plate, i: w.raw.states.findIndex((s) => s.abbr === plate) }))
    .map(({ plate, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="${esc(t("panel.openProvince", { name: w.raw.states[i].name }))}">${esc(w.raw.states[i].name)}</button>`
      : `<span class="chip">${esc(plate)}</span>`))
    .join("");
  const province = (ctx.states || []).find((s) => (city.states || []).includes(s.fips)) || {};
  const rec = { ...province, ...city, gdp_per_capita: province.gdp_per_capita, gdp_per_capita_year: province.gdp_per_capita_year };

  showPanel({
    kind: town ? "town" : "city",
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="${esc(t("panel.capital"))}">★</span> ` : ""}${esc(city.name)}`,
    sub: `${esc(city.full || "")}${provinces ? `<div class="chips">${provinces}</div>` : ""}`,
    headExtra: popLine(city, town ? "" : growthSpan(city, n)),
    sections: town
      ? [{ title: esc(t("panel.townTitle")), html: `<p class="muted">${esc(t("panel.townNote", { province: province.name || "" }))}</p>` }]
      : [
        { title: esc(t("panel.yieldsProvince")), html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
        { title: esc(t("panel.indicators")), html: indicators(rec, n) + gdpRow(city) },
        { title: esc(t("panel.sectors")), html: industries(city, nation) },
      ],
    foot: esc(town ? t("panel.footTown", { src: nation.vintage }) : t("panel.footCity", { src: nation.vintage, gdp: nation.gdp_vintage || "–" })),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
