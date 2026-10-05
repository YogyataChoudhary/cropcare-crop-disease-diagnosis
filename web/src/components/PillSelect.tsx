import type { ReactNode } from 'react'
import { ChevronDown } from 'lucide-react'

export interface Option { value: string; label: string; disabled?: boolean }
export interface OptionGroup { label: string; options: Option[] }

interface Props {
  label: string                       // accessible name (also shown as the empty option when no placeholder)
  value: string
  onChange: (value: string) => void
  options?: Option[]
  groups?: OptionGroup[]
  placeholder?: string                // empty-value option, e.g. "All crops"; omit for a required select
  disabled?: boolean
  children?: ReactNode
}

/** Pill select (Design System 7 FilterBar): height 40, surface fill; a set value is shown in bold. */
export function PillSelect({ label, value, onChange, options = [], groups, placeholder, disabled }: Props) {
  return (
    <label className={`pill-select ${value && placeholder !== undefined ? 'set' : ''}`}>
      <span className="visually-hidden">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => <option key={o.value} value={o.value} disabled={o.disabled}>{o.label}</option>)}
        {groups?.map((g) => (
          <optgroup key={g.label} label={g.label}>
            {g.options.map((o) => <option key={o.value} value={o.value} disabled={o.disabled}>{o.label}</option>)}
          </optgroup>
        ))}
      </select>
      <ChevronDown size={16} aria-hidden />
    </label>
  )
}
