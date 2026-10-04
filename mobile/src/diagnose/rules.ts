// Which blocks a result shows (FR-A30 to FR-A38, FR-A50 to FR-A56), shared by the result (A8) and advice (A9)
// screens, and the navigation helpers for Retake / Retry.
import { router } from 'expo-router';
import type { DiagnosisResult, Taxonomy } from '@shared/types';
import { findClass } from './taxonomy';
import { flow } from './flow';

export const isHealthy = (r: DiagnosisResult) => r.status === 'ok' && r.severity?.band === 'healthy';

/** ok, not healthy, severity measured: band header, severity meter, loss card (FR-A30). */
export const hasMeasuredSeverity = (r: DiagnosisResult) =>
  r.status === 'ok' && r.severity != null && r.severity.band !== 'healthy';

/** The loss card is shown only with a measured severity (FR-A32: no loss card when not measured). */
export const showLoss = hasMeasuredSeverity;

/**
 * Weather card (FR-A55, FR-A56): shown when the server sent a weather risk. When it did not, the card says
 * "not available" only for classes that normally carry a weather rule. /taxonomy does not expose
 * `weather_rule`, so this uses the class kind: fungal and bacterial classes with measured severity all have
 * one (Data Model 4.2). Other ruled classes (maize diseases) simply show no card when weather is missing.
 */
export function showWeather(r: DiagnosisResult, tax: Taxonomy | null): boolean {
  if (r.status !== 'ok' || isHealthy(r)) return false;
  if (r.weather) return true;
  if (r.seeded) return false;                                  // seeded rows never carry weather
  const cls = findClass(tax, r.top[0]?.class_id);
  return !!cls && (cls.kind === 'fungal' || cls.kind === 'bacterial') && cls.severity;
}

/** Back to the framing guide for the same crop and plant part (Retake). */
export function retake(r: Pick<DiagnosisResult, 'crop' | 'organ' | 'plot_id'>) {
  const f = flow.get();
  if (f.crop !== r.crop || f.organ !== r.organ || f.plotId !== r.plot_id) {
    flow.choose({ crop: r.crop, organ: r.organ, plotId: r.plot_id });
  } else {
    flow.set({ photo: null, result: null });
  }
  router.replace('/diagnose/capture');
}

/** Upload the kept photo again (error result, FR-A37); without a kept photo, retake. */
export function retryUpload(r: DiagnosisResult) {
  const f = flow.get();
  if (f.photo && f.result?.id === r.id) {
    flow.set({ result: null });
    router.replace('/diagnose/analysing');
  } else {
    retake(r);
  }
}
