import { Layers3 } from "lucide-react"

export function ScopeRevisionBadge({ revision }: { revision?: number }) {
  return <span className="scope-badge"><Layers3 size={14} aria-hidden />{revision === undefined ? "Scope –" : `Revision ${revision}`}</span>
}
