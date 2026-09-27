// Western digits with Indian grouping in every language (TDD 10.4).
const LOCALE = 'en-IN';
const cache = new Map<string, Intl.NumberFormat>();

function nf(min: number, max: number): Intl.NumberFormat {
  const key = `${min}:${max}`;
  let f = cache.get(key);
  if (!f) {
    f = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: min, maximumFractionDigits: max });
    cache.set(key, f);
  }
  return f;
}

/** 123456.7 → "1,23,457" (digits = 0) or "1,23,456.7" (digits = 1). */
export function formatNumber(n: number, digits = 0): string {
  return nf(0, digits).format(n);
}

/** 123456 → "₹1,23,456". Negative values → "-₹1,23,456". */
export function formatRupees(n: number, digits = 0): string {
  const s = nf(0, digits).format(Math.abs(n));
  return `${n < 0 ? '-' : ''}₹${s}`;
}

/** Percentage given on a 0-100 scale: 12.5 → "13%" (digits = 0) or "12.5%" (digits = 1). */
export function formatPercent(pct: number, digits = 0): string {
  return `${nf(0, digits).format(pct)}%`;
}

/** Fraction on a 0-1 scale (probabilities, rates): 0.873 → "87%". */
export function formatFraction(frac: number, digits = 0): string {
  return formatPercent(frac * 100, digits);
}
