import { CircleAlert } from "lucide-react"

export function ErrorState({ title, description, onRetry }: { title: string; description: string; onRetry: () => void }) {
  return <div className="state-block">
    <span className="state-icon error-icon"><CircleAlert size={24} aria-hidden /></span>
    <h2>{title}</h2><p role="alert">{description}</p>
    <button type="button" className="control-button" onClick={onRetry}>Reset assessment</button>
  </div>
}
