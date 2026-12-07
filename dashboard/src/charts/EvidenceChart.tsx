import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import type { OverviewResponse } from "../services/contracts"

const dayLabel = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" })

export function EvidenceChart({ counts, httpOnly = false }: { counts: OverviewResponse["daily_counts"]; httpOnly?: boolean }) {
  if (!counts.some((day) => day.http_observations || (!httpOnly && (day.hostnames_first_seen || day.audit_events)))) {
    return <p className="chart-empty">{httpOnly ? "No HTTP observations recorded in this period." : "No evidence recorded in this period."}</p>
  }
  const data = counts.map((day) => ({
    label: dayLabel.format(new Date(day.date)),
    hostnames: day.hostnames_first_seen,
    observations: day.http_observations,
    audit: day.audit_events,
  }))
  return <div className="evidence-chart">
    <p className="sr-only">{data.map((day) => httpOnly
      ? `${day.label}: ${day.observations} HTTP observations.`
      : `${day.label}: ${day.hostnames} accepted hostnames, ${day.observations} HTTP observations, ${day.audit} audit events.`).join(" ")}</p>
    {!httpOnly && <div className="chart-legend" aria-hidden><span><i />Accepted hostnames</span><span><i />HTTP observations</span><span><i />Audit events</span></div>}
    <div className="chart-plot" aria-hidden>
      <ResponsiveContainer width="100%" height={212}>
        <BarChart data={data} margin={{ top: 9, right: 9, bottom: 0, left: -22 }} barGap={4} accessibilityLayer={false}>
          <CartesianGrid vertical={false} stroke="var(--color-divider)" strokeDasharray="3 4" />
          <XAxis dataKey="label" axisLine={false} tickLine={false} minTickGap={24} tick={{ fill: "var(--color-muted)", fontSize: 11 }} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: "var(--color-muted)", fontSize: 11 }} />
          <Tooltip cursor={{ fill: "var(--color-raised)" }} contentStyle={{ background: "var(--color-canvas)", borderColor: "var(--color-outline)", borderRadius: 8 }} />
          {!httpOnly && <Bar dataKey="hostnames" name="Accepted hostnames" fill="var(--color-teal)" radius={[3, 3, 0, 0]} maxBarSize={22} isAnimationActive={false} />}
          <Bar dataKey="observations" name="HTTP observations" fill="#6EA2C8" radius={[3, 3, 0, 0]} maxBarSize={22} isAnimationActive={false} />
          {!httpOnly && <Bar dataKey="audit" name="Audit events" fill="#BD9ADB" radius={[3, 3, 0, 0]} maxBarSize={22} isAnimationActive={false} />}
        </BarChart>
      </ResponsiveContainer>
    </div>
  </div>
}
