#!/usr/bin/env node
// i18n key parity for the farmer app (TDD 10.4, 13; Data Model 10).
// Layout: mobile/src/i18n/<lang>/<area>.json, flat dot-separated keys; keys starting with "_" are metadata
// (for example "_status": "source" | "machine_draft" | "reviewed").
// Fails (exit 1) when:
//   - an area file is missing for a language, or is not valid JSON object of strings;
//   - a key in English is missing or empty in another language, or a language has a key English lacks;
//   - the {placeholders} of a string differ from English;
//   - the same key appears in two area files (areas are owned by different screens);
//   - mobile/src/i18n/resources.ts does not import every area file.
// Usage: node scripts/i18n_parity.mjs
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', 'mobile', 'src', 'i18n');
const LANGS = ['en', 'kn', 'hi', 'ta'];
const STATUSES = new Set(['source', 'machine_draft', 'reviewed']);
const errors = [];
const err = (m) => errors.push(m);

const areas = readdirSync(join(root, 'en')).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5)).sort();
const data = {};
for (const lang of LANGS) {
  data[lang] = {};
  for (const area of areas) {
    const file = join(root, lang, `${area}.json`);
    if (!existsSync(file)) { err(`${lang}/${area}.json: missing`); data[lang][area] = {}; continue; }
    let obj;
    try { obj = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { err(`${lang}/${area}.json: invalid JSON (${e.message})`); obj = {}; }
    if (typeof obj !== 'object' || obj === null || Array.isArray(obj)) { err(`${lang}/${area}.json: not an object`); obj = {}; }
    for (const [k, v] of Object.entries(obj)) {
      if (typeof v !== 'string') err(`${lang}/${area}.json: "${k}" is not a string`);
      if (k === '_status' && !STATUSES.has(v)) err(`${lang}/${area}.json: _status must be one of ${[...STATUSES].join(', ')}`);
    }
    data[lang][area] = obj;
  }
  const extra = readdirSync(join(root, lang)).filter((f) => f.endsWith('.json') && !areas.includes(f.slice(0, -5)));
  for (const f of extra) err(`${lang}/${f}: area file not present in en/`);
}

const placeholders = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(',');
const owner = new Map();
let keyCount = 0;
for (const area of areas) {
  const en = data.en[area];
  const keys = Object.keys(en).filter((k) => !k.startsWith('_'));
  keyCount += keys.length;
  for (const k of keys) {
    if (owner.has(k)) err(`duplicate key "${k}" in ${owner.get(k)}.json and ${area}.json`);
    else owner.set(k, area);
    if (!en[k].trim()) err(`en/${area}.json: "${k}" is empty`);
  }
  for (const lang of LANGS.slice(1)) {
    const tr = data[lang][area];
    for (const k of keys) {
      if (!(k in tr)) err(`${lang}/${area}.json: missing "${k}"`);
      else if (typeof tr[k] === 'string' && !tr[k].trim()) err(`${lang}/${area}.json: "${k}" is empty`);
      else if (typeof tr[k] === 'string' && placeholders(tr[k]) !== placeholders(en[k]))
        err(`${lang}/${area}.json: "${k}" placeholders {${placeholders(tr[k])}} differ from en {${placeholders(en[k])}}`);
    }
    for (const k of Object.keys(tr)) {
      if (!k.startsWith('_') && !(k in en)) err(`${lang}/${area}.json: "${k}" is not in en/${area}.json`);
    }
  }
}

const resources = readFileSync(join(root, 'resources.ts'), 'utf8');
for (const lang of LANGS) for (const area of areas) {
  if (!resources.includes(`'./${lang}/${area}.json'`)) err(`resources.ts does not import ./${lang}/${area}.json`);
}

if (errors.length) {
  console.error(`i18n parity: ${errors.length} problem(s)`);
  for (const e of errors) console.error(`  - ${e}`);
  process.exit(1);
}
const status = LANGS.map((l) => `${l}: ${areas.map((a) => `${a}=${data[l][a]._status ?? '-'}`).join(' ')}`);
console.log(`i18n parity OK: ${keyCount} keys in ${areas.length} areas x ${LANGS.length} languages`);
for (const s of status) console.log(`  ${s}`);
