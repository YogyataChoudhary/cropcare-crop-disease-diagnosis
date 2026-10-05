// Placeholder reserved for the second Phase 6 agent: replace this file (keep the default export).
// Route registration already exists in src/routes.ts.
import { Map } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'

export default function MapPage() {
  return (
    <>
      <PageHeader title="Map" filters />
      <EmptyState icon={Map} title="Coming soon" text="W3 Map (FR-W20) is being built." />
    </>
  )
}
