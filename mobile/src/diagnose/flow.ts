// Diagnose flow state shared by A5 (crop, organ, plot), A6 (photo, location), A7 (upload) and A8 (result).
// A module store read with useSyncExternalStore: the photo is kept until the user starts a new diagnosis
// (FR-A27), and the POST /diagnoses response is cached so the result screen does not fetch it again.
import { useSyncExternalStore } from 'react';
import type { Crop, DiagnosisResult, Organ } from '@shared/types';

export interface Photo {
  /** Local file URI of the resized JPEG (long side <= 1,280, JPEG 85; TDD 10.2). */
  uri: string;
  width: number;
  height: number;
  /** The same JPEG in base64 (the upload body; see upload.ts). */
  base64: string;
}

/** Where the location for the upload came from (FR-A25). */
export type LocationState = 'attached' | 'denied' | 'unavailable' | 'outside';

export interface FlowState {
  crop: Crop | null;
  organ: Organ | null;
  /** Selected plot, or null for "No plot". */
  plotId: number | null;
  photo: Photo | null;
  lat: number | null;
  lon: number | null;
  location: LocationState | null;
  /** The latest upload's response (keyed by id). */
  result: DiagnosisResult | null;
}

const INITIAL: FlowState = {
  crop: null, organ: null, plotId: null, photo: null, lat: null, lon: null, location: null, result: null,
};

let state: FlowState = INITIAL;
const listeners = new Set<() => void>();

function emit() {
  for (const l of listeners) l();
}

export const flow = {
  get: (): FlowState => state,
  set(patch: Partial<FlowState>) {
    state = { ...state, ...patch };
    emit();
  },
  /** Crop, organ or plot changed on A5: the previous photo and result no longer belong to the flow. */
  choose(patch: Partial<Pick<FlowState, 'crop' | 'organ' | 'plotId'>>) {
    state = { ...state, ...patch, photo: null, lat: null, lon: null, location: null, result: null };
    emit();
  },
  /** Cached result for an id (POST response or a later refer), else null. */
  cachedResult(id: string): DiagnosisResult | null {
    return state.result && state.result.id === id ? state.result : null;
  },
  subscribe(l: () => void) {
    listeners.add(l);
    return () => { listeners.delete(l); };
  },
};

export function useFlow(): FlowState {
  return useSyncExternalStore(flow.subscribe, flow.get, flow.get);
}
