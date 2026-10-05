// THE route registration point for the portal (TDD 11). Every page is one file in src/pages/ with a default
// export; App.tsx renders every entry below inside the auth guard and the Shell (nav rail), and the Shell
// builds the nav rail from the entries that have `nav`.
//
// To add or replace a page: write src/pages/<Name>.tsx (default export) and, for a new path, add one entry
// here. W3 Map, W4 Trends, W8 Model report and W9 Knowledge base are already registered (lazy, so recharts and
// leaflet stay out of the main bundle): replacing their page files is enough, no edit to this file needed.
//
// Building blocks for pages: components/PageHeader (title + global FilterBar), Panel/KpiTile, Table,
// Pagination, Chip (BandChip/StatusChip/ResultChip/SampleChip), Legend, EmptyState/Loading/ErrorNotice/Banner,
// ImageView/AuthImage, PredictionList, SeverityMeter; lib/filters (useGlobalFilters, diagnosesLink),
// lib/useApi, lib/taxonomy (useTaxonomy), lib/labels; api.ts (api.*, fileUrl).
import { lazy } from 'react'
import type { ComponentType } from 'react'
import { Gauge, Inbox, LayoutDashboard, Library, Map, Table, TrendingUp } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import Overview from './pages/Overview'
import Diagnoses from './pages/Diagnoses'
import DiagnosisDetail from './pages/DiagnosisDetail'
import Review from './pages/Review'

export interface PageRoute {
  path: string                                     // relative to the /portal basename
  Component: ComponentType
  nav?: { label: string; icon: LucideIcon }        // shown in the nav rail, in this order
}

export const routes: PageRoute[] = [
  { path: '/', Component: Overview, nav: { label: 'Overview', icon: LayoutDashboard } },                    // W2
  { path: '/map', Component: lazy(() => import('./pages/Map')), nav: { label: 'Map', icon: Map } },          // W3
  { path: '/trends', Component: lazy(() => import('./pages/Trends')), nav: { label: 'Trends', icon: TrendingUp } }, // W4
  { path: '/review', Component: Review, nav: { label: 'Review', icon: Inbox } },                              // W5
  { path: '/diagnoses', Component: Diagnoses, nav: { label: 'Diagnoses', icon: Table } },                    // W6
  { path: '/diagnoses/:id', Component: DiagnosisDetail },                                                     // W7
  { path: '/model', Component: lazy(() => import('./pages/Model')), nav: { label: 'Model', icon: Gauge } },  // W8
  { path: '/kb', Component: lazy(() => import('./pages/Knowledge')), nav: { label: 'Knowledge', icon: Library } }, // W9
  { path: '/kb/:classId', Component: lazy(() => import('./pages/Knowledge')) },                              // W9 entry
]
