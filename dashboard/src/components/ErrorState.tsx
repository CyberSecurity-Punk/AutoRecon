import { CircleAlert } from "lucide-react"

export function ErrorState({ title, description, onRetry, actionLabel = "Reset assessment" }: { title: string; description: string; onRetry: () => void; actionLabel?: string }) {
  return <div className="state-block">
    <span className="state-icon error-icon"><CircleAlert size={24} aria-hidden /></span>
    <h2>{title}</h2><p role="alert">{description}</p>
    <button type="button" className="control-button" onClick={onRetry}>{actionLabel}</button>
  </div>
}
