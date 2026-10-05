// District circle map (FR-W20, TDD 11, Design System 8.2): react-leaflet with OpenStreetMap tiles (CSS filter
// sepia 0.25 saturate 0.7), one CircleMarker per district at its centroid, radius 6 + 4 * sqrt(count) capped at
// 30, 2 px accentDeepest plate, fill = worst band or the unknown-rate step. Hover shows a tooltip; a click calls
// onSelect. If the tiles cannot load (offline) the circles still draw on the plain land tint and onTileError fires.
import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo, useRef } from 'react'
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from 'react-leaflet'
import type { LatLngBoundsExpression } from 'leaflet'
import { formatFraction, formatNumber } from '@shared/format'
import { plate } from '@shared/tokens'
import type { MapPoint } from '@shared/types'
import { BAND_LABEL } from '../lib/labels'
import { circleFill, circleRadius } from './chartTheme'
import type { MapColouring } from './chartTheme'

const INDIA_BOUNDS: LatLngBoundsExpression = [[7, 68], [36, 97.5]]

/** Fits the view to the circles whenever the set of districts changes. */
function FitBounds({ points }: { points: MapPoint[] }) {
  const map = useMap()
  const key = points.map((p) => p.region.id).sort((a, b) => a - b).join(',')
  const last = useRef<string | null>(null)
  useEffect(() => {
    if (last.current === key) return
    last.current = key
    if (points.length === 0) {
      map.fitBounds(INDIA_BOUNDS)
    } else if (points.length === 1) {
      map.setView([points[0].region.lat, points[0].region.lon], 7)
    } else {
      map.fitBounds(points.map((p) => [p.region.lat, p.region.lon] as [number, number]), { padding: [48, 48], maxZoom: 7 })
    }
  }, [key, map, points])
  return null
}

/**
 * Keeps Leaflet's size in step with its container: the map is created at one width and the pane can widen
 * later (or the container is laid out after mount), which otherwise leaves tiles in a narrow strip.
 */
function AutoResize() {
  const map = useMap()
  useEffect(() => {
    const el = map.getContainer()
    const frame = requestAnimationFrame(() => map.invalidateSize())
    if (typeof ResizeObserver === 'undefined') return () => cancelAnimationFrame(frame)
    const ro = new ResizeObserver(() => map.invalidateSize())
    ro.observe(el.parentElement ?? el)
    ro.observe(el)
    return () => { cancelAnimationFrame(frame); ro.disconnect() }
  }, [map])
  return null
}

interface Props {
  points: MapPoint[]
  colouring: MapColouring
  conditionName?: (classId: string) => string
  onSelect: (p: MapPoint) => void
  onTileError: () => void
}

export default function DistrictMap({ points, colouring, conditionName, onSelect, onTileError }: Props) {
  // Largest first so small circles stay on top and clickable.
  const sorted = useMemo(() => [...points].sort((a, b) => b.count - a.count), [points])
  const tileEvents = useMemo(() => ({ tileerror: () => onTileError() }), [onTileError])
  return (
    <MapContainer className="map-canvas" bounds={INDIA_BOUNDS} scrollWheelZoom={false} minZoom={4} maxZoom={12}
      attributionControl>
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" eventHandlers={tileEvents}
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
      <AutoResize />
      <FitBounds points={points} />
      {sorted.map((p) => (
        <CircleMarker key={`${p.region.id}:${colouring}`} center={[p.region.lat, p.region.lon]} radius={circleRadius(p.count)}
          pathOptions={{ color: plate.color, weight: plate.width, fillColor: circleFill(p, colouring), fillOpacity: 1, opacity: 1 }}
          eventHandlers={{ click: () => onSelect(p) }}>
          <Tooltip className="map-tip" direction="top" offset={[0, -circleRadius(p.count)]} opacity={1}>
            <div className="chart-tip-title">{p.region.district}, {p.region.state}</div>
            <div>{formatNumber(p.count)} diagnos{p.count === 1 ? 'is' : 'es'}</div>
            <div>Dominant: {p.dominant_class_id ? (conditionName?.(p.dominant_class_id) ?? p.dominant_class_name) : 'none named'}</div>
            <div>Worst band: {p.worst_band ? BAND_LABEL[p.worst_band] : 'no measured severity'}</div>
            <div>Unknown rate: {formatFraction(p.unknown_rate)}</div>
            <div className="map-tip-hint">Click to open these diagnoses</div>
          </Tooltip>
        </CircleMarker>
      ))}
    </MapContainer>
  )
}
