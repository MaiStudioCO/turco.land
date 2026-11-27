// Games: three ways to test what you know about Türkiye, played on the map with the same il data the map shows.
//
//   Hangisi daha büyük?  two iller and a gösterge; pick the larger. Three wrong answers end the game.
//   Günün ili            find the il from its figures by clicking the map; each wrong guess gives the distance,
//                        the direction and one more clue. One il a day, the same for everyone ("Gizli il" = any il).
//   Haritada bul         the names leave the map (app.setBlindMap); click the il that is asked for.
//   İl kapışması         a card game against the computer: nine il cards each, a card and a gösterge per round,
//                        the larger value takes both cards.
// While a game runs the city banners and hover tooltips are off: they would give the figures away.
//
//   app mode "quiz", params {game}   game = "duel" | "mystery" | "random" | "find" | "clash" (none = the list)
//   URL hash: #oyun=<hangisi | gunun-ili | gizli-il | haritada-bul | kapisma | menu>
//   top-bar button "Oyunlar"; app.quiz = {open(game, {seed}), state(), provs} for the console and tests
// The rules live in model.js (pure, tested in Node); this file is the dock, the map marks and the clicks.
import { t, ek } from "../../i18n/tr.js";
import { esc } from "../../format.js";
import { icon } from "../../ui/icon.js";
import {
  provinces, rng, duelQuestion, clues, feedback, dirById, dailyIndex, todayTR, findRounds, findPoints, mysteryShare,
  scoreShare, GAMES, MAX_GUESSES, FIND_ROUNDS, FIND_TRIES, DUEL_LIVES, statById, clashStart, clashPlay, clashWinner,
  rivalAttack, rivalDefend, cardValue, clashShare, CARD_STATS,
} from "./model.js";

const STORE = "turco.oyun.v1";
const DOCK_W = 400;
const COLOR = { hit: "#46b36b", close: "#e6c84a", near: "#e88f38", far: "#d24a40", pick: "#ecd08e", shown: "#5aa7e0", known: "#d9d2bd" };
const HEAT = [COLOR.hit, COLOR.close, COLOR.near, COLOR.far];
const GAME_BY_HASH = new Map(Object.entries(GAMES).map(([game, value]) => [value, game]));

const EMBLEM = {
  duel: '<path d="M9 22V12h5v10zM18 22V6h5v16z" fill="currentColor"/>',
  mystery: '<path d="M12.2 12.4a4 4 0 1 1 5.6 3.7c-1 .5-1.6 1.1-1.6 2.3v.6" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/><circle cx="16.2" cy="22.6" r="1.5" fill="currentColor"/>',
  clash: '<rect x="8.5" y="9" width="9" height="13" rx="1.6" transform="rotate(-12 13 15.5)" fill="currentColor" opacity=".55"/><rect x="14.5" y="9" width="9" height="13" rx="1.6" transform="rotate(10 19 15.5)" fill="currentColor"/>',
  find: '<path d="M16 6.5a6 6 0 0 0-6 6c0 4.4 6 11 6 11s6-6.6 6-11a6 6 0 0 0-6-6zm0 8.2a2.2 2.2 0 1 1 0-4.4 2.2 2.2 0 0 1 0 4.4z" fill="currentColor"/>',
};
const hexEmblem = (kind, size) =>
  `<svg class="qz-emblem" width="${size}" height="${size}" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path d="M16 1.5 28.6 8.75v14.5L16 30.5 3.4 23.25V8.75z" fill="var(--qz)" stroke="#120d06" stroke-width="1.2"/><g color="#fbf3dc">${EMBLEM[kind]}</g></svg>`;
const TONE = { duel: "#b8862e", mystery: "#3a6fb5", find: "#3f9c82", clash: "#a8503f" };
const CARD_LABEL = { household: "quiz.card.household" }; // a shorter name where the gösterge's own is too long for a card

function readStore() {
  try {
    const v = JSON.parse(localStorage.getItem(STORE) || "{}");
    return v && typeof v === "object" ? v : {};
  } catch {
    return {}; // private mode or a damaged entry: the games still work, they just do not remember
  }
}
function writeStore(v) {
  try {
    localStorage.setItem(STORE, JSON.stringify(v));
  } catch {
    /* storage is full or forbidden */
  }
}

function injectCss() {
  if (document.getElementById("quiz-css")) return;
  const l = document.createElement("link");
  l.id = "quiz-css";
  l.rel = "stylesheet";
  l.href = new URL("../../../css/quiz.css", import.meta.url).href;
  document.head.appendChild(l);
}

export function install(app) {
  if (!Array.isArray(app.data.states) || !app.data.states.length) return;
  injectCss();
  const provs = provinces(app.data.states, app.data.cities, app.data.nation);
  const byId = new Map(provs.map((p) => [p.id, p]));
  const byOwner = new Map();
  app.w.raw.states.forEach((s, owner) => {
    const p = byId.get(s.abbr);
    if (p) { p.owner = owner; byOwner.set(owner, p); }
  });
  const store = readStore();
  store.best ??= {};

  let root = null; // the .qz-root element inside the left dock while the mode is on
  let g = null; // the game being played, or null on the list of games
  let prevCam = null;

  // --- map marks -------------------------------------------------------------------------------------------------
  // marks: owner index → {color, label}. Filled hexes in the il's colour, and its name where `label` is set (the
  // only names on the blind map).
  const marks = new Map();
  let shapes = null, land = null, boxes = null;
  function buildShapes() {
    const { grid } = app.w, owner = app.w.raw.owner, C = grid.corners;
    shapes = new Map();
    boxes = new Map(); // owner → the il's own bounding box (km), for drawing it on a card
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let i = 0; i < grid.size; i++) {
      const o = owner[i];
      if (!(o >= 0)) continue;
      let path = shapes.get(o);
      if (!path) shapes.set(o, (path = new Path2D()));
      const x = grid.cx(i), y = grid.cy(i);
      path.moveTo(x + C[0][0], y + C[0][1]);
      for (let k = 1; k < 6; k++) path.lineTo(x + C[k][0], y + C[k][1]);
      path.closePath();
      x0 = Math.min(x0, x - grid.R); y0 = Math.min(y0, y - grid.R);
      x1 = Math.max(x1, x + grid.R); y1 = Math.max(y1, y + grid.R);
      const b = boxes.get(o) || { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
      b.x0 = Math.min(b.x0, x - grid.R); b.y0 = Math.min(b.y0, y - grid.R);
      b.x1 = Math.max(b.x1, x + grid.R); b.y1 = Math.max(b.y1, y + grid.R);
      boxes.set(o, b);
    }
    land = { x0, y0, x1, y1 };
  }
  // The il's outline on its card: every <canvas data-il="plate"> in the panel gets the il's hexes, fitted to it.
  function drawCards() {
    const list = root?.querySelectorAll("canvas[data-il]") || [];
    if (!list.length) return;
    if (!shapes) buildShapes();
    const k = Math.min(3, window.devicePixelRatio || 1);
    for (const cv of list) {
      const p = byId.get(cv.dataset.il), path = p && shapes.get(p.owner), b = p && boxes.get(p.owner);
      if (!path || !b) continue;
      const w = cv.clientWidth || cv.width, h = cv.clientHeight || cv.height;
      cv.width = Math.round(w * k);
      cv.height = Math.round(h * k);
      const ctx = cv.getContext("2d");
      const sc = Math.min((w - 6) / (b.x1 - b.x0), (h - 6) / (b.y1 - b.y0));
      ctx.setTransform(k * sc, 0, 0, k * sc, k * (w / 2 - ((b.x0 + b.x1) / 2) * sc), k * (h / 2 - ((b.y0 + b.y1) / 2) * sc));
      const fill = ctx.createLinearGradient(0, b.y0, 0, b.y1);
      fill.addColorStop(0, "#f1d690");
      fill.addColorStop(1, "#9c7633");
      ctx.fillStyle = fill;
      ctx.strokeStyle = fill; // the same paint closes the hairlines between neighbouring hexes
      ctx.lineWidth = 1 / sc;
      ctx.lineJoin = "round";
      ctx.fill(path);
      ctx.stroke(path);
    }
  }
  const fillLayer = {
    id: "quiz-marks", z: 40, space: "world",
    draw(ctx) {
      if (!marks.size) return;
      if (!shapes) buildShapes();
      ctx.globalAlpha = 0.62;
      for (const [owner, m] of marks) {
        const path = shapes.get(owner);
        if (!path) continue;
        ctx.fillStyle = m.color;
        ctx.fill(path);
      }
    },
  };
  const nameLayer = {
    id: "quiz-names", z: 120, space: "screen",
    draw(ctx, cam) {
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.lineJoin = "round";
      ctx.font = '600 13px "Palatino Linotype", Palatino, Georgia, serif';
      for (const [owner, m] of marks) {
        const p = m.label && byOwner.get(owner);
        if (!p) continue;
        const [x, y] = cam.toScreen(p.x, p.y);
        ctx.lineWidth = 3.5;
        ctx.strokeStyle = "rgba(12,16,24,.9)";
        ctx.strokeText(p.name, x, y);
        ctx.fillStyle = "#fbf3dc";
        ctx.fillText(p.name, x, y);
      }
    },
  };
  const mark = (p, color, label = false) => { marks.set(p.owner, { color, label }); app.requestDraw(); };
  function clearMap() {
    marks.clear();
    app.setHighlight(null);
    app.setBlindMap(null);
    app.requestDraw();
  }
  function frameLand(ms = 650) {
    if (!shapes) buildShapes();
    app.fitBounds(land.x0, land.y0, land.x1, land.y1, { padLeft: 18, padRight: 18, padTop: 18, padBottom: 18, maxScale: Infinity, ms });
  }
  function frameProvs(list) {
    const h = { states: new Set(list.map((p) => p.owner)), dimOthers: true, color: COLOR.pick };
    app.setHighlight(h);
    const b = app.highlightBounds(h);
    if (b) app.fitBounds(b.x0, b.y0, b.x1, b.y1, { padLeft: 46, padRight: 46, padTop: 46, padBottom: 46, maxScale: 2.4, ms: 650 });
  }

  // --- top-bar button --------------------------------------------------------------------------------------------
  const btn = app.ui.addTopButton({
    id: "btn-quiz", icon: "g-people", label: t("quiz.button"), title: t("quiz.buttonTitle"),
    onClick: () => (app.mode === "quiz" ? app.setMode(null) : app.setMode("quiz", {})),
  });
  if (btn) {
    btn.innerHTML = `<svg class="icon" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="3" y="3" width="18" height="18" rx="4" fill="currentColor"/><g fill="#223244"><circle cx="8" cy="8" r="1.7"/><circle cx="16" cy="8" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="8" cy="16" r="1.7"/><circle cx="16" cy="16" r="1.7"/></g></svg><span class="lbl">${esc(t("quiz.button"))}</span>`;
    btn.setAttribute("aria-pressed", "false");
  }
  app.on("mode", ({ name }) => btn?.setAttribute("aria-pressed", String(name === "quiz")));

  // --- shell -----------------------------------------------------------------------------------------------------
  const gameName = (kind) => t(kind === "duel" ? "quiz.duel.name" : kind === "find" ? "quiz.find.name" : kind === "clash" ? "quiz.clash.name" : kind === "random" ? "quiz.random.name" : "quiz.mystery.name");
  const kindOf = () => (g ? (g.kind === "mystery" && !g.daily ? "random" : g.kind) : null);

  function head() {
    const kind = kindOf();
    return `<header class="qz-head">
      ${kind ? `<button type="button" class="qz-back" data-act="menu" title="${esc(t("quiz.backTitle"))}"><span aria-hidden="true">‹</span> ${esc(t("quiz.back"))}</button>` : ""}
      <h2>${esc(kind ? gameName(kind) : t("quiz.title"))}</h2>
      <button type="button" class="icon-btn qz-close" data-act="close" aria-label="${esc(t("quiz.closeAria"))}" title="${esc(t("panel.close"))}">${icon("close", "✕", { size: 12 })}</button>
    </header>`;
  }
  function render() {
    if (!root) return;
    const body = !g ? menuHtml() : g.kind === "duel" ? duelHtml() : g.kind === "find" ? findHtml() : g.kind === "clash" ? clashHtml() : mysteryHtml();
    root.innerHTML = `${head()}<div class="qz-body" style="--qz:${TONE[g ? g.kind : "mystery"]}">${body}</div>`;
    drawCards();
    root.querySelector("[data-focus]")?.focus({ preventScroll: true });
  }
  const actions = (list) => `<div class="qz-actions">${list.filter(Boolean).join("")}</div>`;
  const button = (act, label, { focus = false, plain = false } = {}) =>
    `<button type="button" class="${plain ? "qz-link" : "btn"}" data-act="${act}"${focus ? " data-focus" : ""}>${esc(label)}</button>`;

  function menuHtml() {
    const daily = store.daily?.date === todayTR() ? store.daily : null;
    const card = (kind, blurb, note) => `<button type="button" class="qz-card" data-act="open" data-game="${kind}" style="--qz:${TONE[kind]}">
      ${hexEmblem(kind, 46)}<span class="tx"><b>${esc(gameName(kind))}</b><span class="d">${esc(blurb)}</span>${note ? `<span class="n">${esc(note)}</span>` : ""}</span></button>`;
    const best = (n) => (n > 0 ? t("quiz.best", { n }) : "");
    return `<div class="qz-intro"><div class="qz-kind">${esc(t("quiz.kind"))}</div><p>${esc(t("quiz.intro"))}</p></div>
      <div class="qz-cards">
        ${card("mystery", t("quiz.mystery.blurb"), daily?.done ? t("quiz.mystery.tomorrow") : "")}
        ${card("duel", t("quiz.duel.blurb"), best(store.best.duel))}
        ${card("find", t("quiz.find.blurb"), best(store.best.find))}
        ${card("clash", t("quiz.clash.blurb"), store.clash ? t("quiz.clash.record", { w: store.clash.w || 0, l: store.clash.l || 0 }) : "")}
      </div>
      <p class="qz-note">${esc(t("quiz.sourcesNote"))}</p>`;
  }

  // --- Hangisi daha büyük? ---------------------------------------------------------------------------------------
  function startDuel(seed = Date.now()) {
    clearMap();
    g = { kind: "duel", rand: rng(seed), round: 0, score: 0, lives: DUEL_LIVES, q: null, picked: null, over: false, prev: null, newBest: false };
    app.setBlindMap("figures"); // the city banners carry populations
    nextDuel();
  }
  function nextDuel() {
    g.q = duelQuestion(provs, g.round, g.rand, g.prev);
    g.prev = g.q.stat.id;
    g.picked = null;
    marks.clear();
    frameProvs([g.q.a, g.q.b]);
    render();
  }
  function pickDuel(id) {
    if (!g.q || g.picked || g.over || (id !== g.q.a.id && id !== g.q.b.id)) return;
    g.picked = id;
    g.round++;
    const right = id === g.q.answer;
    if (right) g.score++;
    else g.lives--;
    mark(byId.get(g.q.answer), COLOR.hit);
    if (!right) mark(byId.get(id), COLOR.far);
    if (g.lives <= 0) {
      g.over = true;
      if (g.score > (store.best.duel || 0)) { store.best.duel = g.score; g.newBest = true; writeStore(store); }
    }
    render();
  }
  function duelHtml() {
    const { q } = g;
    const hearts = "♥".repeat(g.lives) + "♡".repeat(DUEL_LIVES - g.lives);
    const side = (p) => {
      const cls = !g.picked ? "" : p.id === q.answer ? " is-right" : p.id === g.picked ? " is-wrong" : "";
      return `<button type="button" class="qz-il${cls}" data-act="pick" data-id="${p.id}"${g.picked ? " disabled" : ""} aria-label="${esc(g.picked ? p.name : t("quiz.duel.pick", { name: p.name }))}">
        <span class="qz-plate">${esc(p.id)}</span><b>${esc(p.name)}</b>
        <span class="qz-val">${g.picked ? esc(q.stat.fmt(p.v[q.stat.id])) : "?"}</span></button>`;
    };
    const ask = t(q.stat.ask, { year: q.a.growthFrom != null ? ek(q.a.growthFrom, "den") : "" });
    const right = g.picked === q.answer;
    return `<div class="qz-status"><span>${esc(t("quiz.duel.score", { n: g.score }))}</span>
        <span class="qz-lives" role="img" aria-label="${esc(t("quiz.duel.lives", { n: g.lives }))}">${hearts}</span>
        <span>${esc(t("quiz.best", { n: store.best.duel || 0 }))}</span></div>
      <h3 class="qz-ask">${esc(ask)}</h3>
      <div class="qz-duel">${side(q.a)}${side(q.b)}</div>
      <p class="qz-feedback${g.picked ? (right ? " ok" : " no") : ""}" role="status">${g.picked ? esc(t(right ? "quiz.duel.right" : "quiz.duel.wrong")) : ""}</p>
      ${g.over ? `<div class="qz-over"><h3>${esc(t("quiz.duel.over"))}</h3><div class="qz-big">${g.score}</div>
          <p>${esc(t("quiz.duel.result", { n: g.score }))}</p>${g.newBest ? `<p class="qz-new">${esc(t("quiz.duel.newBest"))}</p>` : ""}
          ${actions([button("again", t("quiz.again"), { focus: true }), button("share", t("quiz.share"))])}</div>`
        : g.picked ? actions([button("next", t("quiz.next"), { focus: true })]) : `<p class="qz-hint">${esc(t("quiz.duel.mapHint"))}</p>`}`;
  }

  // --- Günün ili / Gizli il --------------------------------------------------------------------------------------
  function startMystery(daily, seed = Date.now()) {
    clearMap();
    const date = todayTR();
    const target = daily ? provs[dailyIndex(date, provs.length)] : provs[Math.floor(rng(seed)() * provs.length)];
    g = { kind: "mystery", daily, date, target, clues: clues(target), guesses: [], selected: null, done: false, won: false };
    app.setBlindMap("figures");
    if (daily && store.daily?.date === date) {
      for (const id of store.daily.ids || []) {
        const p = byId.get(id);
        if (p && !g.done) applyGuess(p);
      }
    }
    frameLand();
    render();
  }
  function applyGuess(p) {
    const fb = feedback(g.target, p);
    g.guesses.push({ p, fb });
    mark(p, HEAT[fb.heat], true);
    if (fb.hit) { g.done = true; g.won = true; }
    else if (g.guesses.length >= MAX_GUESSES) {
      g.done = true;
      mark(g.target, COLOR.shown, true);
    }
  }
  function clickMystery(p) {
    if (g.done) return;
    if (g.guesses.some((x) => x.p === p)) return app.ui.toast(t("quiz.mystery.already", { name: p.name }));
    if (g.selected === p) return guessMystery();
    g.selected = p;
    app.setHighlight({ states: new Set([p.owner]), color: COLOR.pick });
    render();
  }
  function guessMystery() {
    const p = g.selected;
    if (!p || g.done) return;
    g.selected = null;
    app.setHighlight(null);
    applyGuess(p);
    if (g.daily) {
      store.daily = { date: g.date, ids: g.guesses.map((x) => x.p.id), done: g.done, won: g.won };
      writeStore(store);
    }
    render();
  }
  function mysteryHtml() {
    const open = (k) => g.done || k <= g.guesses.length;
    const clue = (c, k) => (open(k)
      ? `<li class="qz-clue"><h4><span class="no">${esc(t("quiz.mystery.clueNo", { n: k + 1 }))}</span>${esc(c.title)}</h4>
          <dl>${c.rows.map(([label, value]) => `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join("")}</dl></li>`
      : `<li class="qz-clue locked"><h4><span class="no">${esc(t("quiz.mystery.clueNo", { n: k + 1 }))}</span>${esc(t("quiz.mystery.locked", { n: k }))}</h4></li>`);
    const guess = ({ p, fb }) => {
      const dir = dirById(fb.dir);
      const where = fb.hit ? "" : t("quiz.mystery.guessRow", { km: fb.km, dir: t(dir.name) });
      return `<li${fb.hit ? ' class="hit"' : ""} aria-label="${esc(fb.hit ? p.name : t("quiz.mystery.guessAria", { name: p.name, km: fb.km, dir: t(dir.name) }))}">
        <i style="background:${HEAT[fb.heat]}"></i><b>${esc(p.name)}</b>${fb.hit ? "" : `<span><span class="arrow" aria-hidden="true">${dir.arrow}</span> ${esc(where)}</span>`}</li>`;
    };
    const name = g.target.name;
    const top = g.done
      ? `<div class="qz-over ${g.won ? "won" : "lost"}"><h3>${esc(t(g.won ? "quiz.mystery.won" : "quiz.mystery.lost", { name }))}</h3>
          <p>${esc(g.won ? t("quiz.mystery.wonIn", { n: g.guesses.length }) : t("quiz.mystery.lostNote"))}${g.daily ? ` ${esc(t("quiz.mystery.tomorrow"))}` : ""}</p>
          ${actions([g.daily ? button("share", t("quiz.share"), { focus: true }) : button("again", t("quiz.again"), { focus: true }), g.daily ? button("random", t("quiz.mystery.random")) : ""])}
          ${button("openIl", t("quiz.mystery.openIl", { name }), { plain: true })}</div>`
      : `<p class="qz-prompt">${esc(t("quiz.mystery.prompt"))}</p>
         ${g.selected ? `<div class="qz-select"><span>${esc(t("quiz.mystery.selected"))} <b>${esc(g.selected.name)}</b></span>${button("guess", t("quiz.mystery.guess"), { focus: true })}</div>` : ""}`;
    return `<div class="qz-status"><span>${esc(g.daily ? g.date.split("-").reverse().join(".") : t("quiz.random.name"))}</span>
        <span>${esc(t("quiz.mystery.guesses", { n: g.guesses.length, max: MAX_GUESSES }))}</span></div>
      ${top}
      ${g.guesses.length ? `<ol class="qz-guesses">${g.guesses.map(guess).join("")}</ol>` : ""}
      <ol class="qz-clues">${g.clues.map(clue).join("")}</ol>
      <p class="qz-note">${esc(t("quiz.mystery.distNote"))}</p>`;
  }

  // --- Haritada bul ----------------------------------------------------------------------------------------------
  function startFind(seed = Date.now()) {
    clearMap();
    g = { kind: "find", rounds: findRounds(provs, FIND_ROUNDS, rng(seed)), i: 0, wrong: 0, points: 0, first: 0, step: "ask", said: "", newBest: false };
    app.setBlindMap("names");
    frameLand();
    render();
  }
  function clickFind(p) {
    if (g.step !== "ask") return;
    const target = g.rounds[g.i];
    if (p === target) {
      const got = findPoints(g.wrong);
      g.points += got;
      if (!g.wrong) g.first++;
      mark(p, COLOR.hit, true);
      g.step = "right";
      g.said = t("quiz.find.right", { n: got });
    } else {
      g.said = t("quiz.find.wrong", { name: p.name });
      if (!marks.has(p.owner)) { // an il whose name is already on the map costs nothing
        g.wrong++;
        mark(p, COLOR.far, true);
        if (g.wrong >= FIND_TRIES) {
          mark(target, COLOR.shown, true);
          g.step = "missed";
          g.said = `${g.said} ${t("quiz.find.missed", { name: target.name })}`;
        }
      }
    }
    render();
  }
  function nextFind() {
    for (const m of marks.values()) if (m.color === COLOR.far || m.color === COLOR.shown) m.color = COLOR.known; // keep the names, drop the alarm
    g.i++;
    g.wrong = 0;
    g.said = "";
    if (g.i >= g.rounds.length) {
      g.step = "over";
      app.setBlindMap(null);
      for (const m of marks.values()) m.label = false; // the map's own names are back
      if (g.points > (store.best.find || 0)) { store.best.find = g.points; g.newBest = true; writeStore(store); }
    } else g.step = "ask";
    app.requestDraw();
    render();
  }
  function findHtml() {
    const all = g.rounds.length, max = all * FIND_TRIES;
    if (g.step === "over") {
      return `<div class="qz-over"><h3>${esc(t("quiz.find.over"))}</h3><div class="qz-big">${esc(t("quiz.find.total", { score: g.points, max }))}</div>
        <p>${esc(t("quiz.find.result", { all, n: g.first }))}</p>${g.newBest ? `<p class="qz-new">${esc(t("quiz.duel.newBest"))}</p>` : ""}
        ${actions([button("again", t("quiz.again"), { focus: true }), button("share", t("quiz.share"))])}</div>`;
    }
    const left = FIND_TRIES - g.wrong;
    return `<div class="qz-status"><span>${esc(t("quiz.find.round", { n: g.i + 1, all }))}</span><span>${esc(t("quiz.find.points", { n: g.points }))}</span>
        <span>${esc(t("quiz.best", { n: store.best.find || 0 }))}</span></div>
      <p class="qz-prompt">${esc(t("quiz.find.prompt"))}</p>
      <div class="qz-target">${esc(g.rounds[g.i].name)}</div>
      <div class="qz-tries" role="img" aria-label="${esc(t("quiz.find.tries", { n: left }))}">${"●".repeat(left)}${"○".repeat(g.wrong)}</div>
      <p class="qz-feedback${g.step === "right" ? " ok" : g.said ? " no" : ""}" role="status">${esc(g.said)}</p>
      ${g.step === "ask" ? "" : actions([button("next", t("quiz.next"), { focus: true })])}`;
  }

  // --- İl kapışması ----------------------------------------------------------------------------------------------
  // g.view: "pick" (choose a card; as the leader also its gösterge), "reveal" (the two cards side by side), "over".
  // g.attack: the rival's card and gösterge while it leads (only the gösterge is shown until you answer).
  function startClash(seed = Date.now()) {
    clearMap();
    g = { kind: "clash", s: clashStart(provs, rng(seed)), rand: rng(seed + 1), view: "pick", attack: null };
    app.setBlindMap("figures");
    frameLand();
    render();
  }
  function playClash(id, statId) {
    const { s } = g;
    const you = s.hand.you.find((p) => p.id === id);
    if (g.view !== "pick" || !you) return;
    if (g.attack && statId !== g.attack.stat) return;
    const rival = g.attack ? g.attack.card : rivalDefend(s.hand.rival, statId, g.rand);
    clashPlay(s, you, rival, statId);
    g.attack = null;
    g.view = "reveal";
    marks.clear();
    frameProvs([you, rival]);
    mark(you, s.last.winner === "you" ? COLOR.hit : s.last.winner ? COLOR.far : COLOR.pick, true);
    mark(rival, s.last.winner === "rival" ? COLOR.hit : s.last.winner ? COLOR.far : COLOR.pick, true);
    if (s.over) {
      const res = clashWinner(s);
      store.clash ??= { w: 0, l: 0, d: 0 };
      store.clash[res === "you" ? "w" : res === "rival" ? "l" : "d"]++;
      writeStore(store);
    }
    render();
  }
  function nextClash() {
    const { s } = g;
    marks.clear();
    app.setHighlight(null);
    if (s.over) g.view = "over";
    else {
      g.view = "pick";
      g.attack = s.leader === "rival" ? rivalAttack(s.hand.rival, g.rand) : null;
    }
    frameLand(); // back from the two iller of the last round to the whole country
    app.requestDraw();
    render();
  }
  const cardLabel = (statId) => t(CARD_LABEL[statId] || statById(statId).label);
  function clashHtml() {
    const { s } = g;
    const status = `<div class="qz-status"><span>${esc(t("quiz.clash.round", { n: Math.min(s.round + (g.view === "pick" ? 1 : 0), s.rounds), all: s.rounds }))}</span>
      <span class="qz-score">${esc(t("quiz.clash.score", { you: s.won.you, rival: s.won.rival }))}</span>
      <span>${s.pot ? esc(t("quiz.clash.pot", { n: s.pot })) : ""}</span></div>`;
    const face = (p, w, h) => `<canvas data-il="${p.id}" width="${w}" height="${h}" style="width:${w}px;height:${h}px" aria-hidden="true"></canvas>`;
    if (g.view === "over") {
      const res = clashWinner(s);
      return `<div class="qz-over ${res === "you" ? "won" : res === "rival" ? "lost" : ""}"><h3>${esc(t(res === "you" ? "quiz.clash.won" : res === "rival" ? "quiz.clash.lost" : "quiz.clash.draw"))}</h3>
        <div class="qz-big">${s.won.you} – ${s.won.rival}</div><p>${esc(t("quiz.clash.result", { you: s.won.you, rival: s.won.rival }))}</p>
        <p>${esc(t("quiz.clash.record", { w: store.clash?.w || 0, l: store.clash?.l || 0 }))}</p>
        ${actions([button("again", t("quiz.again"), { focus: true }), button("share", t("quiz.share"))])}</div>`;
    }
    if (g.view === "reveal") {
      const { you, rival, stat, winner, took } = s.last;
      const side = (p, who, mine) => `<div class="qz-kart${winner ? (winner === (mine ? "you" : "rival") ? " win" : " lose") : ""}">
        <span class="who">${esc(who)}</span>${face(p, 120, 78)}<span class="qz-plate">${esc(p.id)}</span><b>${esc(p.name)}</b>
        <span class="val">${esc(cardValue(p, stat))}</span><span class="rk">${esc(t("quiz.rank", { n: p.rank[stat] }))}</span></div>`;
      const said = winner === "you" ? t("quiz.clash.youTook", { n: took }) : winner === "rival" ? t("quiz.clash.rivalTook", { n: took }) : t("quiz.clash.tie");
      return `${status}<h3 class="qz-ask">${esc(cardLabel(stat))}</h3>
        <div class="qz-clash">${side(you, t("quiz.clash.you"), true)}${side(rival, t("quiz.clash.rival"), false)}</div>
        <p class="qz-feedback${winner === "you" ? " ok" : winner ? " no" : ""}" role="status">${esc(said)}</p>
        ${actions([button("next", t(s.over ? "quiz.clash.seeResult" : "quiz.clash.continue"), { focus: true })])}`;
    }
    const hand = s.hand.you, asked = g.attack?.stat || null;
    const heads = hand.map((p) => `<div class="qz-hcard">${face(p, 72, 46)}<span class="qz-plate">${esc(p.id)}</span><b>${esc(p.name)}</b></div>`).join("");
    const rows = CARD_STATS.map((id) => {
      const off = asked && asked !== id;
      return `<div class="qz-hlabel${asked === id ? " on" : ""}${off ? " off" : ""}">${esc(cardLabel(id))}</div>${hand.map((p) => {
        const value = cardValue(p, id);
        return `<button type="button" class="qz-cell${asked === id ? " on" : ""}" data-act="cell" data-id="${p.id}" data-stat="${id}"${off ? " disabled" : ""} aria-label="${esc(t("quiz.clash.cellAria", { name: p.name, stat: cardLabel(id), value }))}">${esc(value)}</button>`;
      }).join("")}`;
    }).join("");
    return `${status}
      <p class="qz-prompt">${asked ? t("quiz.clash.defend", { stat: `<b>${esc(cardLabel(asked))}</b>` }) : esc(t("quiz.clash.lead"))}</p>
      <div class="qz-hand" style="--n:${hand.length}"><div></div>${heads}${rows}</div>
      <p class="qz-note">${esc(t("quiz.clash.counts", { you: s.pile.you.length, hand: s.hand.rival.length, pile: s.pile.rival.length }))}</p>`;
  }

  // --- navigation, clicks, sharing -------------------------------------------------------------------------------
  function go(game, opts = {}) {
    if (game === "duel") startDuel(opts.seed);
    else if (game === "find") startFind(opts.seed);
    else if (game === "clash") startClash(opts.seed);
    else if (game === "mystery" || game === "random") startMystery(game === "mystery", opts.seed);
    else {
      clearMap();
      g = null;
      frameLand();
      render();
    }
    app.hash.soon();
  }
  async function share() {
    const text = g.kind === "duel" ? scoreShare("duel", g.score)
      : g.kind === "find" ? scoreShare("find", g.points, g.rounds.length * FIND_TRIES)
      : g.kind === "clash" ? clashShare(g.s.won.you, g.s.won.rival)
      : mysteryShare({ date: g.date, guesses: g.guesses.map((x) => x.fb), won: g.won });
    try {
      if (app.isMobile() && navigator.share) await navigator.share({ text });
      else {
        await navigator.clipboard.writeText(text);
        app.ui.toast(t("quiz.shared"));
      }
    } catch (err) {
      if (err?.name !== "AbortError") app.ui.toast(t("quiz.shareFailed")); // closing the share sheet is not a failure
    }
  }
  function onClick(e) {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    const act = b.dataset.act;
    if (act === "close") return app.setMode(null);
    if (act === "menu") return go(null);
    if (act === "open") return go(b.dataset.game);
    if (act === "random") return go("random");
    if (act === "share") return share();
    if (act === "again") return go(kindOf());
    if (act === "pick") return pickDuel(b.dataset.id);
    if (act === "next") return g.kind === "duel" ? nextDuel() : g.kind === "clash" ? nextClash() : nextFind();
    if (act === "cell") return playClash(b.dataset.id, b.dataset.stat);
    if (act === "guess") return guessMystery();
    if (act === "openIl") {
      const owner = g.target.owner;
      prevCam = null; // the il's own flight replaces the return to the earlier view
      app.setMode(null);
      app.selectState(owner);
    }
  }
  app.on("mapclick", (ev) => {
    if (app.mode !== "quiz") return false;
    const plate = ev.city?.states?.[0];
    const p = (plate && byId.get(plate)) || byOwner.get(ev.state);
    if (p && g) {
      if (g.kind === "duel") pickDuel(p.id);
      else if (g.kind === "find") clickFind(p);
      else if (g.kind !== "clash") clickMystery(p); // the card game is played in the panel
    }
    return true; // a game owns the map's clicks: no il panel opens behind it
  });

  // --- mode and URL ----------------------------------------------------------------------------------------------
  app.registerMode("quiz", {
    enter(params) {
      prevCam = { x: app.cam.x, y: app.cam.y, scale: app.cam.scale };
      app.clearSelection();
      const dock = app.ui.dock("left", { width: DOCK_W, label: t("quiz.title") });
      dock.classList.add("qz-dock");
      root = document.createElement("div");
      root.className = "qz-root";
      root.addEventListener("click", onClick);
      dock.appendChild(root);
      app.registerOverlay(fillLayer);
      app.registerOverlay(nameLayer);
      go(GAMES[params?.game] ? params.game : null, params);
    },
    exit() {
      clearMap();
      app.unregisterOverlay(fillLayer.id);
      app.unregisterOverlay(nameLayer.id);
      g = null;
      const dock = root?.parentElement;
      root?.remove();
      root = null;
      dock?.classList.remove("qz-dock");
      const back = prevCam;
      prevCam = null;
      // Once the switch has settled: give the dock back unless another mode has filled it, and return the camera
      // to where the games were opened from unless another mode is on.
      queueMicrotask(() => {
        if (dock && !dock.children.length) app.ui.undock("left");
        if (!back || app.mode != null) return;
        const fit = app.cam.fitScale;
        if (fit > 0 && Math.abs(back.scale / fit - 1) < 0.03) app.home();
        else { app.cam.flyTo(back.x, back.y, back.scale, 650); app.requestDraw(); }
      });
    },
  });

  app.hash.register("oyun", {
    get: () => (app.mode === "quiz" ? GAMES[kindOf()] || "menu" : null),
    set(v) {
      if (!v) {
        if (app.mode === "quiz") app.setMode(null);
        return;
      }
      const game = GAME_BY_HASH.get(v) || null;
      if (app.mode !== "quiz") app.setMode("quiz", { game });
      else if (game !== kindOf()) go(game);
    },
  });

  app.quiz = { open: (game = null, opts = {}) => (app.mode === "quiz" ? go(game, opts) : app.setMode("quiz", { game, ...opts })), state: () => g, provs };
}
