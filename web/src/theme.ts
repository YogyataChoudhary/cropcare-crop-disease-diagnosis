// CSS custom properties generated from shared/tokens.ts (TDD 11: "styles.css CSS variables generated
// from shared tokens"). styles.css and components use var(--…) only; no colour literals live in web/src.
//
// Names: color.inkMuted -> --ink-muted, line.tableRow -> --line-table-row,
// band.severe.fill -> --band-severe-fill, band.severe.ink -> --band-severe-ink.
import { band, bandOrder, color, line, neutral, radius } from '@shared/tokens'

const kebab = (s: string) => s.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)

// Two values the Design System gives as literals outside tokens.ts (04 §4 elevation, §7 table hover).
// Both derive from token inks (ink 32,30,29 and inkHover 46,43,37) with alpha, like the `line` tokens.
const derived = {
  'row-hover': 'rgba(32,30,29,0.04)',
  'shadow-shell': '0 18px 48px rgba(46,43,37,0.18)',
}

export function themeCss(): string {
  const vars: string[] = []
  for (const [k, v] of Object.entries(color)) vars.push(`--${kebab(k)}: ${v};`)
  for (const [k, v] of Object.entries(line)) vars.push(`--line-${kebab(k)}: ${v};`)
  for (const b of bandOrder) {
    vars.push(`--band-${b}-fill: ${band[b].fill};`, `--band-${b}-ink: ${band[b].ink};`)
  }
  vars.push(`--neutral-fill: ${neutral.fill};`, `--neutral-ink: ${neutral.ink};`)
  for (const [k, v] of Object.entries(radius)) vars.push(`--radius-${kebab(k)}: ${v}px;`)
  for (const [k, v] of Object.entries(derived)) vars.push(`--${k}: ${v};`)
  return `:root {\n  ${vars.join('\n  ')}\n}`
}

/** Injects the token variables once, before the first render. */
export function installTheme(): void {
  if (document.getElementById('cc-theme')) return
  const el = document.createElement('style')
  el.id = 'cc-theme'
  el.textContent = themeCss()
  document.head.prepend(el)
}
