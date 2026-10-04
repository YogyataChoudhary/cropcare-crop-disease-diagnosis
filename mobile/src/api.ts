// API client (TDD 7.4, 10.1; Data Model 9). fetch only (no axios). Every farmer-side endpoint is wrapped
// here so screens never build URLs themselves. Types come from shared/types.ts (the contract).
import type {
  Advice, Crop, DiagnosisListItem, DiagnosisResult, Health, Lang, LoginResponse, Organ, Page, Plot, Region,
  Status, Taxonomy, User,
} from '@shared/types';

/** Server error codes (Data Model 9.5) plus client-side codes. */
export type ServerErrorCode =
  | 'invalid_input' | 'organ_disabled' | 'region_required' | 'unauthorised' | 'forbidden' | 'not_found'
  | 'username_taken' | 'already_reviewed' | 'image_too_large' | 'internal';
export type ClientErrorCode = 'network' | 'timeout' | 'no_server' | 'unknown';
export type ErrorCode = ServerErrorCode | ClientErrorCode;

const SERVER_CODES: readonly ServerErrorCode[] = [
  'invalid_input', 'organ_disabled', 'region_required', 'unauthorised', 'forbidden', 'not_found',
  'username_taken', 'already_reviewed', 'image_too_large', 'internal',
];

export class ApiError extends Error {
  /** HTTP status; 0 for network, timeout and other client-side failures. */
  readonly status: number;
  readonly code: ErrorCode;
  /** For invalid_input the server message names the field first: "password: ...". */
  readonly field: string | null;

  constructor(status: number, code: ErrorCode, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    const m = code === 'invalid_input' ? /^([a-z_.]+):/.exec(message) : null;
    this.field = m ? m[1] : null;
  }

  /** True when retrying the same request may help (network, timeout, 5xx). */
  get retryable(): boolean {
    return this.code === 'network' || this.code === 'timeout' || this.status >= 500;
  }

  /** i18n key for a user-facing message (keys live in i18n/<lang>/common.json under `error.*`). */
  get messageKey(): string {
    return `error.${this.code}`;
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError;
}

/** Any thrown value as an ApiError (unknown errors map to code 'unknown'). */
export function toApiError(e: unknown): ApiError {
  if (e instanceof ApiError) return e;
  return new ApiError(0, 'unknown', e instanceof Error ? e.message : String(e));
}

// ---------- configuration (set by ServerProvider and AuthProvider) ----------

let baseUrl: string | null = null;
let token: string | null = null;
let onUnauthorised: (() => void) | null = null;

export const DEFAULT_TIMEOUT_MS = 15_000;
/** POST /diagnoses: the analysing screen gives up after 30 s (FR-A26, TDD 10.2). */
export const UPLOAD_TIMEOUT_MS = 30_000;
export const HEALTH_TIMEOUT_MS = 5_000;

export function setBaseUrl(url: string | null): void { baseUrl = url ? normaliseServerUrl(url) : null; }
export function getBaseUrl(): string | null { return baseUrl; }
export function setToken(t: string | null): void { token = t; }
export function getToken(): string | null { return token; }
/** Called when an authenticated request returns 401 (expired or revoked token). */
export function setUnauthorisedHandler(fn: (() => void) | null): void { onUnauthorised = fn; }

/**
 * "192.168.0.6:8000" -> "http://192.168.0.6:8000"; trims spaces and trailing slashes.
 * Returns '' when the input is empty.
 */
export function normaliseServerUrl(input: string): string {
  let s = input.trim();
  if (!s) return '';
  if (!/^https?:\/\//i.test(s)) s = `http://${s}`;
  return s.replace(/\/+$/, '');
}

/** True for an http(s) URL with a host. */
export function isValidServerUrl(input: string): boolean {
  return /^https?:\/\/[^\s/:?#]+(:\d{1,5})?(\/[^\s]*)?$/i.test(normaliseServerUrl(input));
}

// ---------- core request ----------

type Query = Record<string, string | number | boolean | null | undefined>;

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  query?: Query;
  /** JSON body. */
  json?: unknown;
  /** Multipart body (do not set Content-Type: fetch adds the boundary). */
  form?: FormData;
  timeoutMs?: number;
  /** Abort from the caller (for example a Cancel button). Reported as code 'timeout' only on our timer. */
  signal?: AbortSignal;
  /** Override the configured server (health check of an address that is not saved yet). */
  baseUrl?: string;
  /** Send the bearer token (default true). */
  auth?: boolean;
}

function buildUrl(root: string, path: string, query?: Query): string {
  const qs = Object.entries(query ?? {})
    .filter(([, v]) => v !== undefined && v !== null && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
    .join('&');
  return `${root}${path}${qs ? `?${qs}` : ''}`;
}

export class AbortedError extends Error {
  constructor() { super('aborted'); this.name = 'AbortedError'; }
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const root = opts.baseUrl ? normaliseServerUrl(opts.baseUrl) : baseUrl;
  if (!root) throw new ApiError(0, 'no_server', 'Server address not set');

  const headers: Record<string, string> = { Accept: 'application/json' };
  const sendAuth = opts.auth !== false && token;
  if (sendAuth) headers.Authorization = `Bearer ${token}`;
  let body: string | FormData | undefined;
  if (opts.form) body = opts.form;
  else if (opts.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.json);
  }

  const ctrl = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; ctrl.abort(); }, opts.timeoutMs ?? DEFAULT_TIMEOUT_MS);
  const onCallerAbort = () => ctrl.abort();
  if (opts.signal) {
    if (opts.signal.aborted) ctrl.abort();
    else opts.signal.addEventListener('abort', onCallerAbort);
  }

  let res: Response;
  try {
    res = await fetch(buildUrl(root, path, opts.query), {
      method: opts.method ?? (body !== undefined ? 'POST' : 'GET'), headers, body, signal: ctrl.signal,
    });
  } catch (e) {
    if (timedOut) throw new ApiError(0, 'timeout', 'Request timed out');
    if (opts.signal?.aborted) throw new AbortedError();
    throw new ApiError(0, 'network', e instanceof Error ? e.message : 'Network request failed');
  } finally {
    clearTimeout(timer);
    opts.signal?.removeEventListener('abort', onCallerAbort);
  }

  if (res.status === 204) return undefined as T;
  const text = await res.text().catch(() => '');
  let data: unknown = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = null; }
  }
  if (!res.ok) {
    const err = (data as { error?: { code?: string; message?: string } } | null)?.error;
    const raw = err?.code ?? '';
    const code: ErrorCode = (SERVER_CODES as readonly string[]).includes(raw)
      ? (raw as ServerErrorCode)
      : res.status >= 500 ? 'internal' : res.status === 401 ? 'unauthorised' : 'unknown';
    const apiErr = new ApiError(res.status, code, err?.message ?? `HTTP ${res.status}`);
    if (apiErr.code === 'unauthorised' && sendAuth && onUnauthorised) onUnauthorised();
    throw apiErr;
  }
  if (data === null && text) throw new ApiError(res.status, 'unknown', 'Response is not JSON');
  return data as T;
}

// ---------- images ----------

/** Absolute URL for a relative `/files/...` URL from the API. */
export function fileUrl(relative: string): string {
  if (/^https?:\/\//i.test(relative)) return relative;
  return `${baseUrl ?? ''}${relative}`;
}

/** RN <Image source> for an API image. Expo Go 57 on Android drops `headers` on <Image>, so the token also
 *  goes in `?t=` (TDD 7.3; the server strips query strings from its access log). */
export function imageSource(relative: string): { uri: string; headers?: Record<string, string> } {
  if (!token) return { uri: fileUrl(relative) };
  const url = fileUrl(relative);
  const sep = url.includes('?') ? '&' : '?';
  return { uri: `${url}${sep}t=${encodeURIComponent(token)}`, headers: { Authorization: `Bearer ${token}` } };
}

// ---------- multipart upload ----------

export interface DiagnosisUpload {
  /** Local file URI of the resized JPEG (TDD 10.2). */
  imageUri: string;
  crop: Crop;
  organ: Organ;
  lang: Lang;
  plotId?: number | null;
  lat?: number | null;
  lon?: number | null;
}

/** Builds the multipart body for POST /diagnoses (Data Model 9.2). Never sends state or district (FR-A22). */
export function diagnosisForm(u: DiagnosisUpload): FormData {
  const form = new FormData();
  // React Native FormData file part: { uri, name, type }.
  form.append('image', { uri: u.imageUri, name: 'photo.jpg', type: 'image/jpeg' } as unknown as Blob);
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

// ---------- endpoints (Data Model 9.1) ----------

export interface RegisterBody {
  username: string; password: string; display_name: string; language: Lang; state: string; district: string;
}
export interface MePatch { display_name?: string; language?: Lang; state?: string; district?: string }
export interface PlotCreate {
  name: string; crop: Crop; state: string; district: string; area_ha: number; lat?: number; lon?: number;
}
export type PlotPatch = Partial<Omit<PlotCreate, 'crop'>>;
export interface DiagnosisQuery {
  crop?: Crop; organ?: Organ; status?: Status; class_id?: string; from?: string; to?: string;
  referred?: boolean; reviewed?: boolean; sort?: 'created_desc' | 'created_asc' | 'severity_desc';
  page?: number; page_size?: number;
}

export const api = {
  /** GET /health. Pass `baseUrl` to check an address before saving it (FR-A01). */
  health: (url?: string) =>
    request<Health>('/health', { baseUrl: url, auth: false, timeoutMs: HEALTH_TIMEOUT_MS }),

  login: (username: string, password: string) =>
    request<LoginResponse>('/auth/login', { json: { username, password }, auth: false }),
  register: (body: RegisterBody) => request<LoginResponse>('/auth/register', { json: body, auth: false }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  me: () => request<User>('/me'),
  patchMe: (patch: MePatch) => request<User>('/me', { method: 'PATCH', json: patch }),

  taxonomy: (lang: Lang) => request<Taxonomy>('/taxonomy', { query: { lang } }),
  states: () => request<string[]>('/regions/states', { auth: false }),
  districts: (state: string) => request<Region[]>('/regions', { query: { state }, auth: false }),
  /** 404 not_found when no district is near (for example outside India). */
  nearest: (lat: number, lon: number) =>
    request<Region>('/regions/nearest', { query: { lat: lat.toFixed(4), lon: lon.toFixed(4) }, auth: false }),

  plots: () => request<Plot[]>('/plots'),
  plot: (id: number) => request<Plot>(`/plots/${id}`),
  createPlot: (body: PlotCreate) => request<Plot>('/plots', { json: body, timeoutMs: 20_000 }),
  updatePlot: (id: number, patch: PlotPatch) =>
    request<Plot>(`/plots/${id}`, { method: 'PATCH', json: patch, timeoutMs: 20_000 }),
  deletePlot: (id: number) => request<void>(`/plots/${id}`, { method: 'DELETE' }),

  /** POST /diagnoses (multipart). Times out after 30 s with code 'timeout'. */
  diagnose: (u: DiagnosisUpload, signal?: AbortSignal) =>
    request<DiagnosisResult>('/diagnoses', { form: diagnosisForm(u), timeoutMs: UPLOAD_TIMEOUT_MS, signal }),
  diagnoses: (q: DiagnosisQuery = {}) =>
    request<Page<DiagnosisListItem>>('/diagnoses', { query: q as Query }),
  diagnosis: (id: string, lang?: Lang) =>
    request<DiagnosisResult>(`/diagnoses/${encodeURIComponent(id)}`, { query: { lang } }),
  refer: (id: string) =>
    request<DiagnosisResult>(`/diagnoses/${encodeURIComponent(id)}/refer`, { method: 'POST' }),

  kb: (classId: string, lang?: Lang) =>
    request<Advice>(`/kb/${encodeURIComponent(classId)}`, { query: { lang } }),
};
