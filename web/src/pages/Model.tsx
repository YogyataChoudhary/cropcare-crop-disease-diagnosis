// Placeholder reserved for the second Phase 6 agent: replace this file (keep the default export).
// Route registration already exists in src/routes.ts.
import { Gauge } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'

export default function ModelPage() {
  return (
    <>
      <PageHeader title="Model report" />
      <EmptyState icon={Gauge} title="Coming soon" text="W8 Model report (FR-W60) is being built." />
    </>
  )
}
