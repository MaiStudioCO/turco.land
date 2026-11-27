// The games' rules, as pure functions (run in Node by tests/test_js.py): the il table the games draw on, question
// making, distance and direction hints, the daily il and the share texts. No DOM, no storage.
//
//   provinces(states, cities, nation) → [{id (plate), idx (states.json index), name, x, y (km, the il merkezi),
//                                         v: {statId: number}, rank: {statId: 1..81}, land, top, uni, growthFrom}]
//   STATS                               the göstergeler a question can ask about
//   duelQuestion(provs, round, rand, prevStatId) → {stat, a, b, answer (id)}      "Hangisi daha büyük?"
//   clues(p) → [{title, rows: [[label, value]]}]                                   "Günün ili": vague first
//   feedback(target, guess) → {km, dir, heat, hit}                                 distance hint after a guess
//   dailyIndex(date, n), todayTR(now), dayNumber(date)                             which il is today's
//   findRounds(provs, n, rand), findPoints(wrongTries)                             "Haritada bul"
//   clashStart(provs, rand), clashPlay(s, you, rival, statId), clashWinner(s)      "İl kapışması": the card game
//   rivalAttack(hand, rand), rivalDefend(hand, statId, rand), strength(p, statId)  how the computer plays it
//   mysteryShare(result), scoreShare(game, score, max), clashShare(you, rival)     texts for the share button
import { int, lira, money, pct, popShort } from "../../format.js";
import { t, ek } from "../../i18n/tr.js";

export const SITE = "https://turco.land/";
/** Game ids and the value each takes in the URL (#oyun=…). "mystery" is the daily il, "random" a free round of it. */
export const GAMES = { duel: "hangisi", mystery: "gunun-ili", random: "gizli-il", find: "haritada-bul", clash: "kapisma" };
export const MAX_GUESSES = 6;
export const FIND_ROUNDS = 10;
export const FIND_TRIES = 3;
export const DUEL_LIVES = 3;
export const CLASH_SIZE = 9; // cards each, so nine rounds
export const CLASH_HAND = 3;

const dec1 = (x) => x.toFixed(1).replace(".", ",");
const signed = (x, body) => (x < 0 ? "−" : "+") + body(Math.abs(x));
const signedPct = (x) => signed(x, (a) => pct(a));
const permille = (x) => signed(x, (a) => dec1(a) + "‰");

/** A small seeded generator (mulberry32): rng(seed)() → [0, 1). The same seed gives the same game. */
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let x = a;
    x = Math.imul(x ^ (x >>> 15), x | 1);
    x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
    return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
  };
}

// label: the gösterge's name; ask: the question "Hangisi daha büyük?" puts; fmt: its value as text.
export const STATS = [
  { id: "population", label: "quiz.stat.population", ask: "quiz.ask.population", get: (s) => s.population, fmt: int },
  { id: "gdp", label: "quiz.stat.gdp", ask: "quiz.ask.gdp", get: (s) => s.gdp, fmt: money },
  { id: "gdp_pc", label: "quiz.stat.gdpPc", ask: "quiz.ask.gdpPc", get: (s) => s.gdp_per_capita, fmt: lira },
  { id: "employed", label: "quiz.stat.employed", ask: "quiz.ask.employed", get: (s) => s.employed, fmt: int },
  { id: "median_age", label: "quiz.stat.age", ask: "quiz.ask.age", get: (s) => s.median_age, fmt: dec1 },
  { id: "growth", label: "quiz.stat.growth", ask: "quiz.ask.growth", get: (s) => s.growth, fmt: signedPct },
  { id: "migration", label: "quiz.stat.migration", ask: "quiz.ask.migration", get: (s) => s.net_migration_rate, fmt: permille },
  { id: "household", label: "quiz.stat.household", ask: "quiz.ask.household", get: (s) => s.household_size, fmt: dec1 },
  { id: "students", label: "quiz.stat.students", ask: "quiz.ask.students", get: (s) => s.universities?.students, fmt: int },
  { id: "forest", label: "quiz.stat.forest", ask: "quiz.ask.forest", get: (s) => s.land?.forest, fmt: (x) => pct(x) },
  { id: "crop", label: "quiz.stat.crop", ask: "quiz.ask.crop", get: (s) => s.land?.crop, fmt: (x) => pct(x) },
];
export const statById = (id) => STATS.find((s) => s.id === id) || null;

/** The 81 iller as the games see them. A gösterge an il lacks stays out of its `v` (and no question asks it). */
export function provinces(states, cities, nation) {
  const seat = new Map((cities || []).filter((c) => c.scope === "province").map((c) => [c.id, c]));
  const industries = nation?.gdp_industries || {};
  const out = states.map((s, idx) => {
    const c = seat.get(s.abbr);
    const v = {};
    for (const st of STATS) {
      const x = st.get(s);
      if (Number.isFinite(x)) v[st.id] = x;
    }
    const parts = Object.entries(s.gdp_by_industry || {}).filter(([, x]) => Number.isFinite(x) && x > 0).sort((a, b) => b[1] - a[1]);
    return {
      id: s.abbr, idx, name: s.name, x: c?.x ?? s.label?.x, y: c?.y ?? s.label?.y, v, rank: {},
      land: s.land || null,
      top: parts.length && s.gdp ? { name: industries[parts[0][0]] || parts[0][0], share: parts[0][1] / s.gdp } : null,
      uni: s.universities || null,
      growthFrom: s.growth_years?.[0] ?? null,
    };
  });
  for (const st of STATS) {
    const order = out.filter((p) => st.id in p.v).sort((a, b) => b.v[st.id] - a.v[st.id] || a.idx - b.idx);
    order.forEach((p, k) => { p.rank[st.id] = k + 1; });
  }
  return out;
}

// --- Hangisi daha büyük? -----------------------------------------------------------------------------------------

/**
 * Two iller and a gösterge; the answer is the il with the larger value. The pair starts far apart in rank and
 * closes in as `round` grows (0-based), so the first questions are easy and the later ones are not. The gösterge
 * is never the previous one (prevStatId).
 */
export function duelQuestion(provs, round, rand, prevStatId = null) {
  const lo = Math.max(2, 30 - 2 * round);
  const hi = Math.max(lo + 8, 78 - 5 * round);
  const pool = STATS.filter((s) => s.id !== prevStatId);
  for (let attempt = 0; attempt < 50; attempt++) {
    const stat = pool[Math.floor(rand() * pool.length)];
    const order = provs.filter((p) => stat.id in p.v).sort((a, b) => a.rank[stat.id] - b.rank[stat.id]);
    if (order.length < 2) continue;
    const i = Math.floor(rand() * order.length);
    const others = order.filter((p, j) => {
      const gap = Math.abs(i - j);
      return gap >= Math.min(lo, order.length - 1) && gap <= hi && p.v[stat.id] !== order[i].v[stat.id];
    });
    if (!others.length) continue;
    const other = others[Math.floor(rand() * others.length)];
    const [a, b] = rand() < 0.5 ? [order[i], other] : [other, order[i]];
    return { stat, a, b, answer: a.v[stat.id] > b.v[stat.id] ? a.id : b.id };
  }
  throw new Error("duelQuestion: no pair found"); // copy-ok: developer error
}

// --- Günün ili ---------------------------------------------------------------------------------------------------

const rankOf = (p, id) => t("quiz.rank", { n: p.rank[id] });

/** The five clues for an il, the vaguest first; the last gives the first letter of its name. */
export function clues(p) {
  const out = [];
  const land = p.land || {};
  out.push({
    title: t("quiz.clue.land"),
    rows: [[t("quiz.clue.forest"), pct(land.forest ?? 0, 0)], [t("quiz.clue.crop"), pct(land.crop ?? 0, 0)], [t("quiz.clue.grass"), pct(land.grass ?? 0, 0)]],
  });
  out.push({
    title: t("quiz.clue.people"),
    rows: [
      [t("quiz.stat.age"), dec1(p.v.median_age)],
      [t("quiz.stat.household"), t("quiz.persons", { n: dec1(p.v.household) })],
      [t("quiz.stat.migration"), permille(p.v.migration)],
    ],
  });
  const eco = [];
  if (p.top) eco.push([t("quiz.clue.topIndustry"), `${p.top.name} (${pct(p.top.share, 0)})`]);
  eco.push([t("quiz.stat.gdpPc"), `${lira(p.v.gdp_pc)} (${rankOf(p, "gdp_pc")})`]);
  out.push({ title: t("quiz.clue.economy"), rows: eco });
  const pop = [[t("quiz.stat.population"), `${popShort(p.v.population)} (${rankOf(p, "population")})`]];
  if (p.growthFrom != null && "growth" in p.v) pop.push([t("quiz.clue.growth", { year: ek(p.growthFrom, "den") }), signedPct(p.v.growth)]);
  if (p.uni?.count != null) pop.push([t("quiz.clue.uni"), t("quiz.clue.uniValue", { n: int(p.uni.count), students: popShort(p.uni.students ?? 0) })]);
  out.push({ title: t("quiz.clue.population"), rows: pop });
  out.push({
    title: t("quiz.clue.last"),
    rows: [[t("quiz.clue.letter"), [...p.name][0]], [t("quiz.clue.letters"), String([...p.name.replace(/\s/g, "")].length)]],
  });
  return out;
}

/** Compass directions, clockwise from north, as the map shows them (the map's up is north). */
export const DIRS = [
  { id: "n", arrow: "↑", name: "quiz.dir.n" }, { id: "ne", arrow: "↗", name: "quiz.dir.ne" },
  { id: "e", arrow: "→", name: "quiz.dir.e" }, { id: "se", arrow: "↘", name: "quiz.dir.se" },
  { id: "s", arrow: "↓", name: "quiz.dir.s" }, { id: "sw", arrow: "↙", name: "quiz.dir.sw" },
  { id: "w", arrow: "←", name: "quiz.dir.w" }, { id: "nw", arrow: "↖", name: "quiz.dir.nw" },
];
export const dirById = (id) => DIRS.find((d) => d.id === id) || null;
const HEAT_KM = [150, 400]; // closer than 150 km: warm; than 400 km: lukewarm; beyond: cold

/**
 * How a guess compares with the target: the distance between the two il merkezleri (km, to the nearest 10), the
 * direction from the guess to the target, and heat (0 = found, 1 = close … 3 = far).
 */
export function feedback(target, guess) {
  if (target.id === guess.id) return { km: 0, dir: null, heat: 0, hit: true };
  const dx = target.x - guess.x, dy = target.y - guess.y; // y grows southwards
  const raw = Math.hypot(dx, dy);
  const turn = (Math.atan2(dx, -dy) * 180) / Math.PI; // 0 = north, clockwise
  const dir = DIRS[((Math.round(turn / 45) % 8) + 8) % 8].id;
  return { km: Math.max(10, Math.round(raw / 10) * 10), dir, heat: raw < HEAT_KM[0] ? 1 : raw < HEAT_KM[1] ? 2 : 3, hit: false };
}

const DAY_MS = 864e5;
/** Today's date in Türkiye (UTC+3, no summer time) as "YYYY-MM-DD". */
export const todayTR = (now = new Date()) => new Date(now.getTime() + 3 * 36e5).toISOString().slice(0, 10);
/** Days since 1970-01-01 for a "YYYY-MM-DD" date. */
export const dayNumber = (date) => Math.floor(Date.parse(`${date}T00:00:00Z`) / DAY_MS);
/**
 * The index (0..n-1) of the il for a date: a fixed walk through all n that visits each one before repeating, so
 * no il comes twice within n days. (23 shares no factor with 81.)
 */
export function dailyIndex(date, n) {
  const step = [23, 29, 31, 37, 41].find((s) => gcd(s, n) === 1) || 1;
  return (((dayNumber(date) * step + 17) % n) + n) % n;
}
const gcd = (a, b) => (b ? gcd(b, a % b) : a);

// --- Haritada bul ------------------------------------------------------------------------------------------------

/** n different iller in a random order. */
export function findRounds(provs, n, rand) {
  const a = [...provs];
  for (let k = a.length - 1; k > 0; k--) {
    const j = Math.floor(rand() * (k + 1));
    [a[k], a[j]] = [a[j], a[k]];
  }
  return a.slice(0, n);
}
/** Points for a round by the number of wrong clicks before the right one (3 wrong = none). */
export const findPoints = (wrong) => Math.max(0, FIND_TRIES - wrong);

// --- İl kapışması ------------------------------------------------------------------------------------------------
// Each side gets nine il cards and holds three. The leader plays a card and names a gösterge; the other side answers
// with a card of its own; the larger value takes both cards (and any waiting in the middle after a tie). The lead
// passes to the other side every round, because leading is the stronger seat. Nine rounds; whoever took more
// cards wins.

/** The göstergeler printed on a card. The larger value always wins. */
export const CARD_STATS = ["population", "gdp_pc", "median_age", "household", "forest", "crop"];
const CARD_FMT = { population: popShort, gdp_pc: money, median_age: dec1, household: dec1, forest: (x) => pct(x), crop: (x) => pct(x) };
/** A card's value for a gösterge, short enough for the card. */
export const cardValue = (p, statId) => CARD_FMT[statId](p.v[statId]);

export function clashStart(provs, rand, size = CLASH_SIZE) {
  const cards = findRounds(provs.filter((p) => CARD_STATS.every((id) => id in p.v)), size * 2, rand);
  const you = cards.slice(0, size), rival = cards.slice(size);
  return {
    hand: { you: you.slice(0, CLASH_HAND), rival: rival.slice(0, CLASH_HAND) },
    pile: { you: you.slice(CLASH_HAND), rival: rival.slice(CLASH_HAND) },
    won: { you: 0, rival: 0 }, pot: 0, leader: "you", round: 0, rounds: size, over: false, last: null,
  };
}

/**
 * Play a round: your card against the rival's on one gösterge. Changes `s` and returns it: the cards leave the
 * hands, the winner takes them (with the middle), both sides draw, and s.last = {you, rival, stat, winner, took}
 * (winner: "you" | "rival" | null for a tie).
 */
export function clashPlay(s, you, rival, statId) {
  s.hand.you = s.hand.you.filter((p) => p !== you);
  s.hand.rival = s.hand.rival.filter((p) => p !== rival);
  const a = you.v[statId], b = rival.v[statId];
  const winner = a > b ? "you" : b > a ? "rival" : null;
  let took = 0;
  if (winner) {
    took = 2 + s.pot;
    s.won[winner] += took;
    s.pot = 0;
  } else s.pot += 2;
  s.leader = s.leader === "you" ? "rival" : "you";
  for (const side of ["you", "rival"]) if (s.pile[side].length) s.hand[side].push(s.pile[side].shift());
  s.round++;
  s.over = s.round >= s.rounds || !s.hand.you.length || !s.hand.rival.length;
  s.last = { you, rival, stat: statId, winner, took };
  return s;
}
export const clashWinner = (s) => (s.won.you > s.won.rival ? "you" : s.won.rival > s.won.you ? "rival" : "draw");

/** How good a card is on a gösterge: 1 for the first of the 81 iller, 0 for the last. */
export const strength = (p, statId, n = 81) => 1 - (p.rank[statId] - 1) / (n - 1);

// The computer never looks at your hand, and it judges where an il ranks about as roughly as a person who knows
// the country well: `noise` is how far off its sense of a card's standing can be (0 = it knows every rank). At 0.7,
// simulated players with a fair sense of the rankings win about half their games, and sharper ones about two in three.
export const RIVAL_NOISE = 0.7;
/** Leading: the card and gösterge it believes are its strongest. → {card, stat} */
export function rivalAttack(hand, rand, noise = RIVAL_NOISE) {
  let best = null;
  for (const card of hand) {
    for (const stat of CARD_STATS) {
      const score = strength(card, stat) + (rand() + rand() - 1) * noise;
      if (!best || score > best.score) best = { card, stat, score };
    }
  }
  return { card: best.card, stat: best.stat };
}
/** Answering: its best card for the gösterge if that card stands a fair chance, else the card it will miss least. */
export function rivalDefend(hand, statId, rand) {
  const byStat = [...hand].sort((a, b) => strength(b, statId) - strength(a, statId));
  if (strength(byStat[0], statId) >= 0.45 + rand() * 0.2) return byStat[0];
  const best = (p) => Math.max(...CARD_STATS.map((id) => strength(p, id)));
  return [...hand].sort((a, b) => best(a) - best(b))[0];
}

// --- sharing -----------------------------------------------------------------------------------------------------

const HEAT_SQUARE = ["🟩", "🟨", "🟧", "🟥"];
const trDate = (date) => date.split("-").reverse().join(".");
const link = (game) => `${SITE}#oyun=${GAMES[game]}`;

/** The daily il's result as text: date, tries used (X = not found) and a square per guess, without the answer. */
export function mysteryShare({ date, guesses, won, max = MAX_GUESSES }) {
  const squares = guesses.map((g) => HEAT_SQUARE[g.heat] || HEAT_SQUARE[3]).join("");
  return `turco.land · ${t("quiz.mystery.name")} ${trDate(date)}\n${won ? guesses.length : "X"}/${max} ${squares}\n${link("mystery")}`;
}

/** A score game's result as text. game: "duel" | "find". */
export function scoreShare(game, score, max = null) {
  const line = game === "find" ? t("quiz.share.points", { score, max }) : t("quiz.share.correct", { n: score });
  return `turco.land · ${t(game === "find" ? "quiz.find.name" : "quiz.duel.name")}\n${line}\n${link(game)}`;
}

/** The card game's result as text, from your side: cards you took, cards the rival took. */
export function clashShare(you, rival) {
  const how = t(you > rival ? "quiz.clash.shareWon" : rival > you ? "quiz.clash.shareLost" : "quiz.clash.shareDraw");
  return `turco.land · ${t("quiz.clash.name")}\n${you}–${rival} ${how}\n${link("clash")}`;
}
