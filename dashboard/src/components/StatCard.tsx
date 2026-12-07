import type { LucideIcon } from "lucide-react"

export function StatCard({ label, value, icon: Icon, description, featured = false }: {
  label: string
  value: number
  icon: LucideIcon
  description?: string
  featured?: boolean
}) {
  return <article className={`stat-card${featured ? " stat-featured" : ""}`}>
    <div className="stat-heading"><span className="stat-icon"><Icon size={17} aria-hidden /></span><h3>{label}</h3></div>
    <div className="stat-value">{value.toLocaleString("en")}</div>
    {description && <p>{description}</p>}
  </article>
}
