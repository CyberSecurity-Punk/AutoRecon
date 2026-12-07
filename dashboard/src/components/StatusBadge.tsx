export type StatusTone = "success" | "danger" | "warning" | "info" | "neutral"

export function StatusBadge({ label, tone = "neutral" }: { label: string; tone?: StatusTone }) {
  return <span className={`status-badge tone-${tone}`}><span className="status-dot" aria-hidden />{label}</span>
}
