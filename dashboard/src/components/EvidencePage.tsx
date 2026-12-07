import type { ReactNode } from "react"
import { PreviewPanel } from "./PreviewPanel"

export function EvidencePage({ heading, description, title, toolbar, drawer, children }: {
  heading: string
  description: string
  title: string
  toolbar: ReactNode
  drawer?: ReactNode
  children: ReactNode
}) {
  return <div className="page-stack">
    <section className="page-heading">
      <div className="page-kicker"><span className="status-dot" />Sample assessment</div>
      <h2>{heading}</h2><p>{description}</p>
    </section>
    <div className={`evidence-layout${drawer ? " detail-open" : ""}`}>
      <PreviewPanel title={title}>
        <div className="table-toolbar">{toolbar}</div>
        {children}
      </PreviewPanel>
      {drawer}
    </div>
  </div>
}
