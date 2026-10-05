#!/usr/bin/env node
// Light portal check (phase 6), read-only. Run against a server with seeded data:
//   node scripts/portal_check.mjs [base]          base default http://localhost:8000 (`make serve` after `make portal`)
//   node scripts/portal_check.mjs http://localhost:5180     (Vite dev server; deep links come from Vite)
// Checks: every portal route returns index.html (deep links), the API shapes the pages rely on, image ?t= tokens,
// the CSV export, farmer rejection and logout. Passwords are read from the repository .env and never printed.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const base = (process.argv[2] ?? 'http://localhost:8000').replace(/\/$/, '')
const root = fileURLToPath(new URL('..', import.meta.url))
const env = Object.fromEntries(
  readFileSync(`${root}.env`, 'utf8').split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#') && l.includes('='))
    .map((l) => { const i = l.indexOf('='); return [l.slice(0, i).trim(), l.slice(i + 1).trim().replace(/^(['"])(.*)\1$/, '$2')] }),
)
const officerPw = process.env.SEED_OFFICER_PASSWORD ?? env.SEED_OFFICER_PASSWORD
const farmerPw = process.env.SEED_FARMER_PASSWORD ?? env.SEED_FARMER_PASSWORD

let failures = 0
const ok = (cond, what) => {
  console.log(`${cond ? 'PASS' : 'FAIL'}  ${what}`)
  if (!cond) failures++
}
const req = async (path, { token, method = 'GET', body } = {}) => {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body) headers['Content-Type'] = 'application/json'
  const res = await fetch(base + path, { method, headers, body: body ? JSON.stringify(body) : undefined })
  const ct = res.headers.get('content-type') ?? ''
  const data = ct.includes('json') ? await res.json() : ct.startsWith('text') ? await res.text() : await res.arrayBuffer()
  return { status: res.status, ct, data }
}
const has = (o, keys) => o && keys.every((k) => k in o)

// ---- API ----
const login = await req('/auth/login', { method: 'POST', body: { username: 'officer1', password: officerPw } })
ok(login.status === 200 && login.data.user?.role === 'officer', 'officer1 signs in (role officer)')
const token = login.data.token
const me = await req('/me', { token })
ok(me.status === 200 && me.data.username === 'officer1', '/me returns the officer')

const tax = await req('/taxonomy?lang=en', { token })
ok(tax.status === 200 && tax.data.classes.length > 0 && has(tax.data.classes[0], ['id', 'crop', 'organ', 'kind', 'name']),
  `/taxonomy: ${tax.data.classes?.length} classes with kind and name`)
const states = await req('/regions/states')
ok(states.status === 200 && states.data.length > 0, `/regions/states: ${states.data.length} states`)

const ov = await req('/stats/overview', { token })
ok(ov.status === 200 && has(ov.data, ['total', 'by_status', 'by_band', 'unknown_rate', 'top_classes', 'pending_reviews',
  'expert_agreement', 'latest']) && ov.data.latest.length <= 8, `/stats/overview: total ${ov.data.total}, latest ${ov.data.latest?.length}`)

const list = await req('/diagnoses?page_size=25&sort=severity_desc&lang=en', { token })
ok(list.status === 200 && has(list.data, ['items', 'page', 'page_size', 'total']) && list.data.items.length <= 25,
  `/diagnoses: ${list.data.items?.length} of ${list.data.total}`)
const item = list.data.items?.[0]
ok(item && has(item, ['thumb_url', 'farmer', 'region', 'status', 'top1', 'band', 'severity_pct', 'referred', 'reviewed', 'seeded']),
  'DiagnosisListItem has every FR-W50 column')

let id = item?.id
if (id) {
  const det = await req(`/diagnoses/${id}`, { token })
  ok(det.status === 200 && has(det.data.scores ?? {}, ['blur', 'brightness', 'plant_prob', 'ood_score', 'ood_threshold']),
    '/diagnoses/{id}: scores include ood_score and ood_threshold')
  const img = await req(`${item.thumb_url}?t=${encodeURIComponent(token)}`)
  ok(img.status === 200 && img.ct === 'image/jpeg', '/files thumbnail with ?t= token is a JPEG')
  const noTok = await req(item.thumb_url)
  ok(noTok.status === 401, '/files without a token is 401')
}

const q = await req('/review-queue?page_size=100&lang=en', { token })
const qi = q.data.items ?? []
ok(q.status === 200 && qi.every((x, i) => i === 0 || qi[i - 1].created_at <= x.created_at), `/review-queue: ${q.data.total} items, oldest first`)
ok(qi.every((x) => ['referred', 'unknown', 'uncertain'].includes(x.queue_reason) && Array.isArray(x.top) && 'cam_url' in x),
  'queue items carry queue_reason, top-3 and cam_url')

const csv = await req('/reviews/export.csv', { token })
ok(csv.status === 200 && typeof csv.data === 'string' && csv.data.startsWith('diagnosis_id,image_file,'), '/reviews/export.csv header')
ok((await req('/reviews/export.csv')).status === 401, 'export without a token is 401')

// W3 map, W4 trends, W8 model report, W9 knowledge base (shapes the pages rely on)
const mp = await req('/stats/map', { token })
ok(mp.status === 200 && Array.isArray(mp.data) && mp.data.every((m) => has(m, ['region', 'count', 'dominant_class_id', 'dominant_class_name', 'worst_band', 'unknown_rate'])
  && has(m.region, ['state', 'district', 'lat', 'lon'])), `/stats/map: ${mp.data.length} districts with centroid, count, worst band, unknown rate`)
const tr = await req('/stats/trends?from=2026-01-05&to=2026-03-01', { token })
const weeksOk = tr.status === 200 && Array.isArray(tr.data) && tr.data.every((w, i) => has(w, ['week_start', 'by_band', 'unknown', 'total', 'unknown_rate', 'by_class'])
  && (i === 0 || (new Date(w.week_start) - new Date(tr.data[i - 1].week_start)) === 7 * 86400000) && (w.total > 0 || w.unknown_rate === null))
ok(weeksOk && tr.data.length === 8, `/stats/trends: ${tr.data.length} contiguous Monday weeks, empty weeks have unknown_rate null`)
const cls0 = tax.data.classes?.[0]?.id
const trc = await req(`/stats/trends?class_id=${cls0}`, { token })
ok(trc.status === 200 && trc.data.every((w) => Object.keys(w.by_class).every((k) => k === cls0)), '/stats/trends?class_id narrows by_class')
const rep = await req('/model/report', { token })
ok(rep.status === 200 && has(rep.data, ['eval', 'accepted_fallbacks', 'expert_agreement', 'reviews', 'thresholds']),
  `/model/report: eval ${rep.data.eval ? rep.data.eval.model_version : 'missing'}, thresholds ${rep.data.thresholds ? 'present' : 'null'}`)
if (rep.data.eval) {
  const ev = rep.data.eval
  ok(has(ev, ['targets', 'results', 'status', 'heads']) && Object.values(ev.heads).every((h) => h.id_test?.confusion && h.calibration?.bins),
    'eval_report has targets, results, status and per-head confusion + reliability bins')
  ok(Object.entries(ev.status).filter(([, s]) => s === 'fail_accepted').every(([k]) => rep.data.accepted_fallbacks[k]?.action),
    'every fail_accepted target has an accepted fallback with its action')
}
if (rep.data.thresholds) ok(has(rep.data.thresholds, ['blur_min', 'confidence_min', 'plant_min', 'fg_min', 'ood_threshold']), 'thresholds carry every gate')
const kbs = await Promise.all(['en', 'hi', 'kn', 'ta'].map((l) => req(`/kb/${cls0}?lang=${l}`, { token })))
ok(kbs.every((k) => k.status === 200 && has(k.data, ['summary', 'cultural', 'chemical_policy', 'chemical', 'machine_translated', 'loss', 'control_efficacy', 'weather_rule', 'evidence', 'severity'])),
  `/kb/${cls0} officer entry in en/hi/kn/ta with loss, efficacy, weather rule, evidence`)
ok((await req('/kb/no_such_class?lang=en', { token })).status === 404, '/kb/{unknown} is 404')

// farmer rejected (FR-W01): the portal shows "This account cannot use the portal" on role != officer
const fl = await req('/auth/login', { method: 'POST', body: { username: 'sample_farmer', password: farmerPw } })
ok(fl.status === 200 && fl.data.user?.role === 'farmer', 'farmer login returns role farmer (portal rejects it client-side)')
ok((await req('/stats/overview', { token: fl.data.token })).status === 403, 'farmer token gets 403 on /stats/overview')
await req('/auth/logout', { token: fl.data.token, method: 'POST' })

// ---- portal deep links ----
const index = await req('/portal/')
const isIndex = (r) => r.status === 200 && r.ct.includes('text/html') && typeof r.data === 'string' && r.data.includes('id="root"')
ok(isIndex(index), '/portal/ serves index.html')
const dev = typeof index.data === 'string' && index.data.includes('/@vite/client')   // Vite dev has no /portal (no slash)
for (const p of [...(dev ? [] : ['/portal']), '/portal/login', `/portal/diagnoses/${id ?? 'x'}`, '/portal/diagnoses?crop=tomato', '/portal/review',
  '/portal/map', '/portal/trends', '/portal/model', '/portal/kb', '/portal/kb/tomato_leaf_late_blight']) {
  ok(isIndex(await req(p)), `deep link ${p}`)
}
const asset = typeof index.data === 'string' ? index.data.match(/src="(\/portal\/[^"]+\.(?:js|tsx))"/)?.[1] : null
if (asset) {
  const a = await req(asset)
  ok(a.status === 200 && /javascript/.test(a.ct), `entry script ${asset}`)
}

// ---- logout ----
ok((await req('/auth/logout', { token, method: 'POST' })).status === 204, 'logout 204')
ok((await req('/me', { token })).status === 401, 'token rejected after logout')

console.log(failures ? `\n${failures} check(s) failed` : '\nall checks passed')
process.exit(failures ? 1 : 0)
