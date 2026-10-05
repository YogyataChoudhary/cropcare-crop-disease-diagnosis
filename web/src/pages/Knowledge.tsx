// Placeholder reserved for the second Phase 6 agent: replace this file (keep the default export).
// Route registration already exists in src/routes.ts.
import { Library } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'

export default function KnowledgePage() {
  return (
    <>
      <PageHeader title="Knowledge base" />
      <EmptyState icon={Library} title="Coming soon" text="W9 Knowledge base (FR-W70) is being built." />
    </>
  )
}
