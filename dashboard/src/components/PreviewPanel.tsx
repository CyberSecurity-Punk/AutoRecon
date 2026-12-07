import type { ReactNode } from "react"

export function PreviewPanel({ title, subtitle, actions, children }: {
  title: string
  subtitle?: string
  actions?: ReactNode
  children: ReactNode
}) {
  return <section className="panel">
    <div className="panel-header"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{actions}</div>
    {children}
  </section>
}
