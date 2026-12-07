export function LoadingSkeleton({ label }: { label: string }) {
  return <div className="loading-state" aria-busy="true">
    <p role="status">{label}</p>
    <div className="skeleton-summary" aria-hidden><span /><span /><span /><span /></div>
    <div className="skeleton-row" aria-hidden />
    <div className="skeleton-row" aria-hidden />
    <div className="skeleton-row" aria-hidden />
  </div>
}
