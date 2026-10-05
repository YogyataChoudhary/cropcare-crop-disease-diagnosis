import { MapPin } from 'lucide-react'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/EmptyState'

export default function NotFound() {
  return (
    <EmptyState icon={MapPin} title="Page not found" text="This address is not part of the portal."
      action={<Link className="btn btn-outline" to="/">Go to Overview</Link>} />
  )
}
