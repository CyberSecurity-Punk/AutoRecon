import type { ReactNode } from "react"
import { PreviewPanel } from "./PreviewPanel"

export function EvidencePage({ heading, description, title, toolbar, drawer, children, summary, actions }: {
  heading: string
  description: string
  title: string
  toolbar: ReactNode
  drawer?: ReactNode
  summary?: ReactNode
  actions?: ReactNode
  children: ReactNode
}) {
  return <div className="page-stack">
    <section className="page-heading">
      <div className="page-kicker"><span className="status-dot" />Local assessment data</div>
      <h2>{heading}</h2><p>{description}</p>
    </section>
    {summary}
    <div className={`evidence-layout${drawer ? " detail-open" : ""}`}>
      <PreviewPanel title={title} actions={actions}>
        <div className="table-toolbar" role="group" aria-label={`${title} filters`}>{toolbar}</div>
        {children}
      </PreviewPanel>
      {drawer}
    </div>
  </div>
}
