// Plot area (FR-A10, Data Model 9.1): hectares 0.01 to 100; acres converted at 1 acre = 0.4047 ha before
// sending. Numbers use en-IN digits in every language (shared/format.ts).
import { formatNumber } from '@shared/format';

export const HA_PER_ACRE = 0.4047;
export const AREA_MIN_HA = 0.01;
export const AREA_MAX_HA = 100;

export type AreaUnit = 'ha' | 'acre';

/** "1.5", "1,5" or " 2 " -> number; null when not a positive finite number. */
export function parseArea(text: string): number | null {
  const s = text.trim().replace(',', '.');
  if (!/^\d*\.?\d+$|^\d+\.$/.test(s)) return null;
  const n = Number(s);
  return Number.isFinite(n) && n > 0 ? n : null;
}

export function toHectares(value: number, unit: AreaUnit): number {
  return unit === 'acre' ? Math.round(value * HA_PER_ACRE * 1e4) / 1e4 : value;
}

export function areaValid(ha: number): boolean {
  return ha >= AREA_MIN_HA && ha <= AREA_MAX_HA;
}

/** 1.2 -> "1.2", 0.4047 -> "0.4" (for list rows), up to 2 decimals in detail. */
export function formatHa(ha: number, digits = 2): string {
  return formatNumber(ha, digits);
}

export function haToAcres(ha: number): number {
  return ha / HA_PER_ACRE;
}

/** Fixed decimals with en-IN digits: fixed(7, 1) -> "7.0", fixed(1, 1) -> "1.0". */
export function fixed(n: number, digits: number): string {
  return new Intl.NumberFormat('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
}
