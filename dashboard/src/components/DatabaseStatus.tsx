import { Database } from "lucide-react"

const labels = { sample: "Sample data", idle: "Not connected", loading: "Checking connection", ready: "Read-only connection", error: "Connection unavailable" }
export type DatabaseState = keyof typeof labels

export function DatabaseStatus({ state = "sample" }: { state?: DatabaseState }) {
  return <div className="database-status" title={`Database · ${labels[state]}`} data-state={state}>
    <Database size={16} aria-hidden />
    <div><span>Database</span><small>{labels[state]}</small></div>
    <span className="database-dot" aria-hidden />
  </div>
}
