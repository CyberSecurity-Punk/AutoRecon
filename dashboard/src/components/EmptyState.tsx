import { Inbox } from "lucide-react"
import type { ReactNode } from "react"

export function EmptyState({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="state-block">
    <span className="state-icon"><Inbox size={24} aria-hidden /></span>
    <h2>{title}</h2><p>{description}</p>{action}
  </div>
}
