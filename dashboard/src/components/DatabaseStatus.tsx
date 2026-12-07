import { Database } from "lucide-react"

export function DatabaseStatus() {
  return <div className="database-status" title="Database not connected">
    <Database size={16} aria-hidden />
    <div><span>Database</span><small>Not connected</small></div>
    <span className="database-dot" aria-hidden />
  </div>
}
