import type { Band } from './tokens';
import type { Status } from './types';

/**
 * Severity band for a measured severity percentage (Data Model 4.3).
 * 0 → healthy; 1-10 mild; 11-25 moderate; 26-50 severe; 51-100 critical.
 * A diseased measurement between 0 and 1 is treated as 1 (mild).
 */
export function bandFor(pct: number): Band {
  if (!(pct > 0)) return 'healthy';
  const p = Math.min(100, Math.max(1, Math.round(pct)));
  if (p <= 10) return 'mild';
  if (p <= 25) return 'moderate';
  if (p <= 50) return 'severe';
  return 'critical';
}

// Design System 2.6: bands worst first, then uncertain, unknown, not_plant,
// bad_quality, error as their own groups. An ok result without a band
// (tuber, or severity not measured) sorts after the bands.
const bandRank: Record<Band, number> = { critical: 0, severe: 1, moderate: 2, mild: 3, healthy: 4 };
const statusRank: Record<Exclude<Status, 'ok'>, number> = {
  uncertain: 6, unknown: 7, not_plant: 8, bad_quality: 9, error: 10,
};

/** Ascending sort key: lower sorts first. */
export function statusSortKey(status: Status, band: Band | null): number {
  if (status === 'ok') return band ? bandRank[band] : 5;
  return statusRank[status];
}
