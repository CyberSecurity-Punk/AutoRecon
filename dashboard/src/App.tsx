import { useEffect, useRef, useState } from "react"
import { Navigate, Route, Routes, useLocation, useSearchParams } from "react-router-dom"
import { AppSidebar } from "./components/AppSidebar"
import { EmptyState } from "./components/EmptyState"
import { ErrorState } from "./components/ErrorState"
import { LoadingSkeleton } from "./components/LoadingSkeleton"
import { Modal } from "./components/Modal"
import { PageContainer } from "./components/PageContainer"
import { Topbar } from "./components/Topbar"
import { previewAssessments } from "./data/preview"
import { useMediaQuery } from "./hooks/useMediaQuery"
import { useOverviewData } from "./hooks/useOverviewData"
import { navigation } from "./layouts/navigation"
import { Audit } from "./pages/Audit"
import { Hostnames } from "./pages/Hostnames"
import { Observations } from "./pages/Observations"
import { Overview } from "./pages/Overview"
import type { AssessmentSummary } from "./services/contracts"

function overviewOption(assessment: AssessmentSummary) {
  return {
    id: assessment.assessment_id,
    name: `Assessment ${assessment.assessment_id.slice(0, 8)} · rev ${assessment.revision}`,
    revision: assessment.revision,
  }
}

export function App() {
  const location = useLocation()
  const [parameters, setParameters] = useSearchParams()
  const defaultAssessment = previewAssessments[0].id
  const id = parameters.get("assessment") ?? defaultAssessment
  const assessment = previewAssessments.find((item) => item.id === id)
  const live = location.pathname === "/"
  const selectedOverviewId = parameters.get("overviewAssessment")
  const { list, assessment: selected, overview, days, setDays, refresh: refreshOverview, retryOverview } = useOverviewData(selectedOverviewId, live)
  const liveOptions = list.status === "ready" ? list.data.map(overviewOption) : []
  const page = navigation.find(({ path }) => path === location.pathname)
  const wide = useMediaQuery("(min-width: 1280px)")
  const desktop = useMediaQuery("(min-width: 768px)")
  const [collapsePreference, setCollapsePreference] = useState<boolean>()
  const collapsed = collapsePreference ?? !wide
  const [menuOpen, setMenuOpen] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const refreshTimer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(refreshTimer.current), [])
  useEffect(() => {
    if (desktop) setMenuOpen(false)
  }, [desktop])

  if (!page) return <Navigate to={{ pathname: "/", search: location.search }} replace />

  function selectAssessment(next: string) {
    const nextParameters = new URLSearchParams(parameters)
    if (live) {
      if (next) nextParameters.set("overviewAssessment", next)
      else nextParameters.delete("overviewAssessment")
    } else {
      nextParameters.set("assessment", next || "none")
    }
    setParameters(nextParameters)
  }

  function refresh() {
    setRefreshing(true)
    refreshTimer.current = window.setTimeout(() => setRefreshing(false), 240)
  }

  function renderOverview() {
    if (list.status === "loading") return <LoadingSkeleton label="Loading local assessments…" />
    if (list.status === "error") return <ErrorState title="Could not load assessments" description={list.message} onRetry={refreshOverview} actionLabel="Retry" />
    if (liveOptions.length === 0) return <EmptyState title="No assessments available" description="The local database has no assessment records to display." />
    if (!selectedOverviewId) return <EmptyState title="Select an assessment" description="Choose an assessment from the local database to view its evidence." />
    if (!selected) return <ErrorState title="Assessment unavailable" description="Choose an available assessment from the selector, or reload the assessment list." onRetry={refreshOverview} actionLabel="Retry" />
    if (overview.status === "error") return <ErrorState title="Could not load assessment overview" description={overview.message} onRetry={retryOverview} actionLabel="Retry" />
    if (overview.status === "ready") return <Overview data={overview.data} days={days} onDaysChange={setDays} />
    return <LoadingSkeleton label="Loading assessment overview…" />
  }

  return <div className={`dashboard-shell${collapsed ? " shell-collapsed" : ""}`}>
    <a className="skip-link" href="#dashboard-content">Skip to dashboard content</a>
    <div className="desktop-sidebar">
      <AppSidebar collapsed={collapsed} search={location.search} onToggle={() => setCollapsePreference(!collapsed)} databaseState={live ? list.status : "sample"} />
    </div>
    {menuOpen && !desktop && <Modal label="Dashboard menu" className="mobile-nav-dialog" onClose={() => setMenuOpen(false)}>
      <AppSidebar mobile search={location.search} onToggle={() => setMenuOpen(false)} onNavigate={() => setMenuOpen(false)} databaseState={live ? list.status : "sample"} />
    </Modal>}
    <div className="workspace">
      <Topbar title={page.title}
        assessment={live ? selected && overviewOption(selected) : assessment}
        options={live ? liveOptions : previewAssessments}
        onAssessmentChange={selectAssessment} onOpenMenu={() => setMenuOpen(true)}
        refreshing={live ? list.status === "loading" || overview.status === "loading" : refreshing}
        onRefresh={live ? refreshOverview : refresh} live={live} />
      <PageContainer>
        {live ? renderOverview() : <>
          {refreshing && <LoadingSkeleton label="Refreshing preview…" />}
          <div hidden={refreshing}>
            {assessment ? <Routes key={`${assessment.id}:${location.key}`}>
              <Route path="/hostnames" element={<Hostnames assessment={assessment} />} />
              <Route path="/observations" element={<Observations assessment={assessment} />} />
              <Route path="/audit" element={<Audit assessment={assessment} />} />
            </Routes> : id === "none"
              ? <EmptyState title="Select an assessment" description="Choose a sample assessment to preview dashboard evidence." />
              : <ErrorState title="Assessment unavailable" description="The requested assessment is unavailable in this local preview." onRetry={() => selectAssessment(defaultAssessment)} />}
          </div>
        </>}
      </PageContainer>
    </div>
  </div>
}
