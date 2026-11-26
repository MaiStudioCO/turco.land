// Turkish number style: comma decimals, dot thousands (1.234,5), percent sign first (%12,3), short scale in words
// (bin, mn = milyon, mr = milyar, tn = trilyon) and the lira sign first (₺1,2 mr).
const LOCALE = "tr-TR";
const dec = (x, d) => x.toFixed(d).replace(".", ",");

export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 999.5e9) return dec(n / 1e12, a >= 1e13 ? 1 : 2) + " tn";
  if (a >= 999.5e6) return dec(n / 1e9, a >= 1e11 ? 0 : 1) + " mr";
  if (a >= 999.5e3) return dec(n / 1e6, a >= 1e8 ? 0 : 1) + " mn";
  if (a >= 1e3) return dec(n / 1e3, a >= 1e5 ? 0 : 1).replace(/,0$/, "") + " bin";
  return String(Math.round(n));
}

export const money = (n) => (n == null ? "–" : "₺" + compact(n));
export const lira = (n) => (n == null ? "–" : "₺" + Math.round(n).toLocaleString(LOCALE));
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString(LOCALE));
export const pct = (x, d = 1) => (x == null || Number.isNaN(x) ? "–" : (x < 0 ? "−%" : "%") + dec(Math.abs(x) * 100, d));

export function yieldValue(y, v) {
  return y.unit === "usd" || y.unit === "try" ? money(v) : compact(v);
}

export function popShort(n) {
  if (n >= 1e7) return Math.round(n / 1e6) + " mn";
  if (n >= 999.5e3) return dec(n / 1e6, 1) + " mn"; // never "1000 bin"
  return Math.round(n / 1e3) + " bin";
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
