// API client for the portal (TDD 7.3/7.4, Data Model 9). Types come from shared/types.ts only.
//
// - Same origin: in production FastAPI serves the portal at /portal and the API at the root; in development
//   the Vite proxy forwards the API prefixes (vite.config.ts). VITE_API_BASE can point elsewhere if ever needed.
// - Bearer token from localStorage; a 401 on an authenticated call clears it and returns to Login.
// - Errors become ApiFailure {status, code, message} (Data Model 9.5); errorMessage() gives officer-facing text.
// - Images: <img> cannot send headers, so fileUrl() appends ?t=<token> (TDD 7.3).
import type {
  DiagnosisListItem, DiagnosisResult, Health, KbEntryOfficer, Lang, LoginResponse, MapPoint, ModelReport,
  OverviewStats, Page, Region, ReviewQueueItem, Taxonomy, TrendWeek, User,
} from '@shared/types'

export const API_BASE: string = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''
const TOKEN_KEY = 'cropcare.portal.token'

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // storage blocked: the session lasts until reload
  }
}

export class ApiFailure extends Error {
  status: number
  code: string
  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

let unauthorisedHandler: (() => void) | null = null
/** Called (once per failing request) when an authenticated request gets 401: the session is gone. */
export function onUnauthorised(fn: (() => void) | null): void {
  unauthorisedHandler = fn
}

export type Query = Record<string, string | number | boolean | null | undefined>

export function qs(query?: Query): string {
  if (!query) return ''
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null || v === '') continue
    sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

interface RequestOpts {
  query?: Query
  body?: unknown
  token?: string | null          // override (login flow); default: stored token
  signal?: AbortSignal
  raw?: boolean                  // return the Response (CSV download)
}

async function request<T>(method: string, path: string, opts: RequestOpts = {}): Promise<T> {
  const token = opts.token !== undefined ? opts.token : getToken()
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json'
  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}${qs(opts.query)}`, {
      method, headers, signal: opts.signal,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiFailure(0, 'network', 'Cannot reach the server. Check that it is running.')
  }
  if (!res.ok) {
    let code = 'http_error'
    let message = `${res.status} ${res.statusText}`
    try {
      const j = await res.json() as { error?: { code?: string; message?: string } }
      if (j.error?.code) code = j.error.code
      if (j.error?.message) message = j.error.message
    } catch {
      // not JSON (proxy error page): keep the status line
    }
    if (res.status === 401 && token && unauthorisedHandler) unauthorisedHandler()
    throw new ApiFailure(res.status, code, message)
  }
  if (opts.raw) return res as unknown as T
  if (res.status === 204) return undefined as T
  const ct = res.headers.get('content-type') ?? ''
  return (ct.includes('application/json') ? await res.json() : await res.text()) as T
}

export const get = <T>(path: string, query?: Query, signal?: AbortSignal) =>
  request<T>('GET', path, { query, signal })

/** Officer-facing text for an error (Data Model 9.5 codes). */
export function errorMessage(e: unknown): string {
  if (e instanceof ApiFailure) {
    switch (e.code) {
      case 'network': return e.message
      case 'unauthorised': return 'Your session has ended. Sign in again.'
      case 'forbidden': return 'This account cannot do that.'
      case 'not_found': return 'Not found. It may have been deleted.'
      case 'already_reviewed': return 'Another officer has already reviewed this diagnosis.'
      case 'invalid_input': return `Not accepted: ${e.message}`
      default: return e.message
    }
  }
  if (e instanceof Error) return e.message
  return 'Something went wrong.'
}

/** `/files/<name>` with the token as `?t=` for <img> (TDD 7.3). Null in, null out. */
export function fileUrl(path: string | null | undefined): string | null {
  if (!path) return null
  const token = getToken()
  const sep = path.includes('?') ? '&' : '?'
  return token ? `${API_BASE}${path}${sep}t=${encodeURIComponent(token)}` : `${API_BASE}${path}`
}

// ---------- filters accepted by the list and stats endpoints (Data Model 9.1) ----------

export interface StatsParams { crop?: string; organ?: string; state?: string; district?: string;
  from?: string; to?: string }
export interface DiagnosesParams extends StatsParams { class_id?: string; status?: string;
  referred?: string; reviewed?: string; sort?: string; page?: number; page_size?: number; lang?: Lang }

export type ReviewVerdict = 'confirmed' | 'corrected' | 'new_condition' | 'unusable'
export interface ReviewBody { verdict: ReviewVerdict; label_class_id?: string; note?: string }

export const api = {
  health: () => get<Health>('/health'),
  /** No stored token is sent: the caller decides what to keep (farmers are rejected by the portal). */
  login: (username: string, password: string) =>
    request<LoginResponse>('POST', '/auth/login', { body: { username, password }, token: null }),
  logout: (token?: string) => request<void>('POST', '/auth/logout', token ? { token } : {}),
  me: (signal?: AbortSignal) => request<User>('GET', '/me', { signal }),
  taxonomy: (signal?: AbortSignal) => get<Taxonomy>('/taxonomy', { lang: 'en' }, signal),
  states: (signal?: AbortSignal) => get<string[]>('/regions/states', undefined, signal),
  districts: (state: string, signal?: AbortSignal) => get<Region[]>('/regions', { state }, signal),

  diagnoses: (p: DiagnosesParams, signal?: AbortSignal) =>
    get<Page<DiagnosisListItem>>('/diagnoses', { lang: 'en', ...p } as Query, signal),
  /** Without lang the advice is rendered in the language the diagnosis was made in (as the farmer saw it). */
  diagnosis: (id: string, lang?: Lang, signal?: AbortSignal) =>
    get<DiagnosisResult>(`/diagnoses/${encodeURIComponent(id)}`, { lang }, signal),
  review: (id: string, body: ReviewBody, lang?: Lang) =>
    request<DiagnosisResult>('POST', `/diagnoses/${encodeURIComponent(id)}/review`, { body, query: { lang } }),
  reviewQueue: (page = 1, pageSize = 100, signal?: AbortSignal) =>
    get<Page<ReviewQueueItem>>('/review-queue', { page, page_size: pageSize, lang: 'en' }, signal),
  /** CSV of all reviews (FR-W41), fetched with the bearer header and returned as a Blob. */
  reviewsCsv: async (): Promise<Blob> => {
    const res = await request<Response>('GET', '/reviews/export.csv', { raw: true })
    return res.blob()
  },

  overview: (p: StatsParams, signal?: AbortSignal) => get<OverviewStats>('/stats/overview', { ...p }, signal),
  map: (p: StatsParams, signal?: AbortSignal) => get<MapPoint[]>('/stats/map', { ...p }, signal),
  trends: (p: StatsParams & { class_id?: string }, signal?: AbortSignal) =>
    get<TrendWeek[]>('/stats/trends', { ...p }, signal),
  modelReport: (signal?: AbortSignal) => get<ModelReport>('/model/report', undefined, signal),
  kb: (classId: string, lang: Lang = 'en', signal?: AbortSignal) =>
    get<KbEntryOfficer>(`/kb/${encodeURIComponent(classId)}`, { lang }, signal),
}

/** Saves a Blob as a file through a temporary link. */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
