// Placeholder reserved for the second Phase 6 agent: replace this file (keep the default export).
// Route registration already exists in src/routes.ts.
import { TrendingUp } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'

export default function TrendsPage() {
  return (
    <>
      <PageHeader title="Trends" filters />
      <EmptyState icon={TrendingUp} title="Coming soon" text="W4 Trends (FR-W30) is being built." />
    </>
  )
}
