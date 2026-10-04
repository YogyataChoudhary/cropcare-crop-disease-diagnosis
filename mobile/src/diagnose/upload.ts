// POST /diagnoses for the diagnose flow (Data Model 9.2). Expo SDK 57 replaces the global fetch with
// expo/fetch, whose multipart encoder does not accept React Native's `{ uri, name, type }` file parts
// ("Unsupported FormDataPart implementation"); it accepts a Blob or an object with `bytes()`. The photo is
// therefore sent as its JPEG bytes (kept in base64 by preparePhoto), with the same fields as api.diagnose.
import type { DiagnosisResult } from '@shared/types';
import { request, UPLOAD_TIMEOUT_MS, type DiagnosisUpload } from '../api';

const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
const LOOKUP = (() => {
  const t = new Uint8Array(256);
  for (let i = 0; i < B64.length; i++) t[B64.charCodeAt(i)] = i;
  return t;
})();

export function base64ToBytes(b64: string): Uint8Array {
  const s = b64.replace(/[^A-Za-z0-9+/]/g, '');
  const n = Math.floor((s.length * 3) / 4);
  const out = new Uint8Array(n);
  let o = 0;
  for (let i = 0; i < s.length; i += 4) {
    const a = LOOKUP[s.charCodeAt(i)];
    const b = LOOKUP[s.charCodeAt(i + 1)];
    const c = i + 2 < s.length ? LOOKUP[s.charCodeAt(i + 2)] : 0;
    const d = i + 3 < s.length ? LOOKUP[s.charCodeAt(i + 3)] : 0;
    const v = (a << 18) | (b << 12) | (c << 6) | d;
    if (o < n) out[o++] = (v >> 16) & 255;
    if (o < n && i + 2 < s.length) out[o++] = (v >> 8) & 255;
    if (o < n && i + 3 < s.length) out[o++] = v & 255;
  }
  return out;
}

export interface PhotoUpload extends Omit<DiagnosisUpload, 'imageUri'> {
  /** JPEG bytes in base64. */
  base64: string;
}

export function uploadForm(u: PhotoUpload): FormData {
  const form = new FormData();
  const part = { name: 'photo.jpg', type: 'image/jpeg', bytes: async () => base64ToBytes(u.base64) };
  form.append('image', part as unknown as Blob);
  form.append('crop', u.crop);
  form.append('organ', u.organ);
  form.append('lang', u.lang);
  if (u.plotId != null) form.append('plot_id', String(u.plotId));
  if (u.lat != null && u.lon != null) {
    form.append('lat', u.lat.toFixed(4));
    form.append('lon', u.lon.toFixed(4));
  }
  return form;
}

/** Times out after 30 s with code 'timeout' (FR-A26). */
export function uploadDiagnosis(u: PhotoUpload, signal?: AbortSignal): Promise<DiagnosisResult> {
  return request<DiagnosisResult>('/diagnoses', { form: uploadForm(u), timeoutMs: UPLOAD_TIMEOUT_MS, signal });
}
