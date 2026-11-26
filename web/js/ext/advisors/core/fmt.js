// Number formatting for the advisor kit, built on web/js/format.js, in Turkish style (1.234,5; %12,3; ₺1,2 mn).
// Formats follow lenses.json / counties.json: int | try | pct (0..1 fraction) | float | years | km2 | text,
// plus a few of our own: money (compact ₺), signed (signed %), lq (×1,23), mw, count, ratio (×4,2).
import { compact, lira, int, money, pct } from "../../../format.js";
import { fin } from "./util.js";

export { compact, lira, int, money, pct };

const dec = (x, d) => x.toFixed(d).replace(".", ",");

export const signedPct = (g, d = 1) => (fin(g) ? `${g >= 0 ? "+" : "−"}%${dec(Math.abs(g * 100), d)}` : "–");

// Counts to three significant figures (1,12 mn vs 1,11 mn rather than 1,1 mn twice).
export function count3(n) {
  if (!fin(n)) return "–";
  const a = Math.abs(n);
  const sig = (d, unit) => dec(n / d, a / d >= 100 ? 0 : a / d >= 10 ? 1 : 2) + unit;
  if (a >= 999.5e9) return sig(1e12, " tn");
  if (a >= 999.5e6) return sig(1e9, " mr");
  if (a >= 999.5e3) return sig(1e6, " mn");
  if (a >= 1e4) return sig(1e3, " bin");
  return int(n);
}

export const mw = (v) => (fin(v) ? (Math.abs(v) >= 10000 ? `${dec(v / 1000, v >= 1e5 ? 0 : 1)} GW` : `${int(v)} MW`) : "–");

/** Full-ish text for a value in a given format (tables, tooltips). */
// Turkish typesetting uses the minus sign (−), not the hyphen, before a negative number.
const minus = (s) => String(s).replace(/^-/, "−");

export function fmtValue(format, v, unit) {
  if (format === "text") return v == null || v === "" ? "–" : String(v);
  if (!fin(v)) return "–";
  switch (format) {
    case "int": case "count": return Math.abs(v) >= 1e6 ? count3(v) : int(v);
    case "usd": case "try": return Math.abs(v) >= 1e6 ? money(v) : lira(v);
    case "money": return money(v);
    case "pct": return pct(v);
    case "signed": return signedPct(v);
    case "lq": return `×${dec(v, 2)}`;
    case "ratio": return `×${dec(v, 1)}`;
    case "years": return `${dec(v, 1)} yaş`;
    case "km2": return `${int(v)} km²`;
    case "mw": return mw(v);
    case "float": return minus(Math.abs(v) >= 100 ? int(v) : Math.abs(v) >= 10 ? dec(v, 1) : dec(v, 2));
    case "dec1": return minus(dec(v, 1)); // published to one decimal (hanehalkı büyüklüğü)
    case "permille": return `${v > 0 ? "+" : v < 0 ? "−" : ""}${dec(Math.abs(v), 1)}‰`; // net göç hızı, binde (TÜİK: one decimal)
    default:
      if (unit === "MW") return mw(v);
      return minus(Math.abs(v) >= 1e4 ? count3(v) : Math.abs(v) >= 100 ? int(v) : dec(v, 2));
  }
}

/** Compact text for a table cell, so numbers fit narrow columns: ₺121 bin, 9,4 mn, +%2,1, %12,3, 4.210 km². */
export function fmtCell(format, v, unit) {
  if (format === "text") return v == null || v === "" ? "–" : String(v);
  if (!fin(v)) return "–";
  const a = Math.abs(v);
  switch (format) {
    case "int": case "count": return a >= 1e4 ? count3(v) : int(v);
    case "usd": case "try": return a >= 1e4 ? `₺${count3(v)}` : lira(v);
    case "money": return money(v);
    case "km2": return a >= 1e5 ? `${count3(v)} km²` : `${int(v)} km²`;
    case "float": return a >= 1e4 ? count3(v) : fmtValue(format, v, unit);
    default: return fmtValue(format, v, unit);
  }
}

/** Short text for axis ticks and chips. */
export function fmtShort(format, v) {
  if (!fin(v)) return "–";
  switch (format) {
    case "usd": case "try": case "money": return money(v);
    case "pct": return `%${String(+(v * 100).toFixed(Math.abs(v) < 0.1 && v !== 0 ? 1 : 0)).replace(".", ",")}`;
    case "signed": return `${v > 0 ? "+" : v < 0 ? "−" : ""}%${String(+Math.abs(v * 100).toFixed(1)).replace(".", ",")}`;
    case "lq": case "ratio": return `×${String(+v.toFixed(1)).replace(".", ",")}`;
    case "mw": return mw(v);
    case "years": return String(+v.toFixed(0));
    case "permille": return `${v > 0 ? "+" : v < 0 ? "−" : ""}${String(+Math.abs(v).toFixed(1)).replace(".", ",")}‰`;
    default: return minus(Math.abs(v) >= 1000 ? compact(v) : String(+v.toPrecision(3)).replace(".", ","));
  }
}

const UNITS = { "": 1, bin: 1e3, k: 1e3, mn: 1e6, m: 1e6, mr: 1e9, b: 1e9, tn: 1e12, t: 1e12 };

/** Parse Turkish-style input ("1,5 mn", "250 bin", "%12", "₺2,5 mr", "1.234", "−3") into a number in the field's
 * units (pct → fraction). A comma is the decimal mark; dots are thousands separators. */
export function parseNum(text, format) {
  if (text == null) return null;
  let s = String(text).trim().toLocaleLowerCase("tr").replace(/[₺\s]/g, "").replace(/^[−–]/, "-");
  if (!s) return null;
  let isPct = false;
  if (s.startsWith("%") || s.endsWith("%")) { isPct = true; s = s.replace(/%/g, ""); }
  const m = /^(-?[\d.]*,?\d+)(bin|mn|mr|tn|[kmbt]?)$/.exec(s);
  if (!m) return null;
  let v = parseFloat(m[1].replace(/\./g, "").replace(",", ".")) * UNITS[m[2]];
  if ((format === "pct" || format === "signed") && (isPct || Math.abs(v) > 1)) v /= 100;
  return v;
}
