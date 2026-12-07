import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import type { PreviewAssessment } from "../data/preview"

const dayLabel = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" })

export function EvidenceChart({ assessment }: { assessment: PreviewAssessment }) {
  const latest = [...assessment.observations.map(({ time }) => time), ...assessment.hostnames.map(({ firstSeen }) => firstSeen)].sort().at(-1)
  if (!latest) return <p className="chart-empty">No sample evidence to chart.</p>
  const end = new Date(latest)
  end.setUTCHours(0, 0, 0, 0)
  const data = Array.from({ length: 7 }, (_, index) => {
    const day = new Date(end)
    day.setUTCDate(end.getUTCDate() - (6 - index))
    const key = day.toISOString().slice(0, 10)
    return {
      label: dayLabel.format(day),
      hostnames: assessment.hostnames.filter(({ firstSeen }) => firstSeen.startsWith(key)).length,
      observations: assessment.observations.filter(({ time }) => time.startsWith(key)).length,
    }
  })
  return <div className="evidence-chart">
    <p className="sr-only">{data.map((day) => `${day.label}: ${day.hostnames} accepted hostnames, ${day.observations} HTTP observations.`).join(" ")}</p>
    <div className="chart-legend" aria-hidden><span><i />Accepted hostnames</span><span><i />HTTP observations</span></div>
    <div className="chart-plot" aria-hidden>
      <ResponsiveContainer width="100%" height={212}>
        <BarChart data={data} margin={{ top: 9, right: 9, bottom: 0, left: -22 }} barGap={4} accessibilityLayer={false}>
          <CartesianGrid vertical={false} stroke="var(--color-divider)" strokeDasharray="3 4" />
          <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "var(--color-muted)", fontSize: 11 }} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: "var(--color-muted)", fontSize: 11 }} />
          <Tooltip cursor={{ fill: "var(--color-raised)" }} contentStyle={{ background: "var(--color-canvas)", borderColor: "var(--color-outline)", borderRadius: 8 }} />
          <Bar dataKey="hostnames" name="Accepted hostnames" fill="var(--color-teal)" radius={[3, 3, 0, 0]} maxBarSize={22} isAnimationActive={false} />
          <Bar dataKey="observations" name="HTTP observations" fill="#6EA2C8" radius={[3, 3, 0, 0]} maxBarSize={22} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  </div>
}
