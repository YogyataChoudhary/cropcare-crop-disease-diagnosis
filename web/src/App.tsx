import { color } from '@shared/tokens'

export default function App() {
  return (
    <main
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        background: color.ground,
        color: color.ink,
      }}
    >
      <h1
        style={{
          margin: 0,
          fontFamily: "'Baloo 2', system-ui, sans-serif",
          fontWeight: 700,
          fontSize: 44,
          color: color.accent,
        }}
      >
        CropCare portal
      </h1>
    </main>
  )
}
