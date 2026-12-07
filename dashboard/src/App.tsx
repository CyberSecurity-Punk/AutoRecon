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
import { navigation } from "./layouts/navigation"
import { Audit } from "./pages/Audit"
import { Hostnames } from "./pages/Hostnames"
import { Observations } from "./pages/Observations"
import { Overview } from "./pages/Overview"

export function App() {
  const location = useLocation()
  const [parameters, setParameters] = useSearchParams()
  const defaultAssessment = previewAssessments[0].id
  const id = parameters.get("assessment") ?? defaultAssessment
  const assessment = previewAssessments.find((item) => item.id === id)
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
    setParameters({ assessment: next || "none" })
  }

  function refresh() {
    setRefreshing(true)
    refreshTimer.current = window.setTimeout(() => setRefreshing(false), 240)
  }

  return <div className={`dashboard-shell${collapsed ? " shell-collapsed" : ""}`}>
    <a className="skip-link" href="#dashboard-content">Skip to dashboard content</a>
    <div className="desktop-sidebar">
      <AppSidebar collapsed={collapsed} search={location.search} onToggle={() => setCollapsePreference(!collapsed)} />
    </div>
    {menuOpen && !desktop && <Modal label="Dashboard menu" className="mobile-nav-dialog" onClose={() => setMenuOpen(false)}>
      <AppSidebar mobile search={location.search} onToggle={() => setMenuOpen(false)} onNavigate={() => setMenuOpen(false)} />
    </Modal>}
    <div className="workspace">
      <Topbar title={page.title} assessment={assessment} options={previewAssessments} onAssessmentChange={selectAssessment} onOpenMenu={() => setMenuOpen(true)} refreshing={refreshing} onRefresh={refresh} />
      <PageContainer>
        {refreshing && <LoadingSkeleton label="Refreshing preview…" />}
        <div hidden={refreshing}>
          {assessment ? <Routes key={`${assessment.id}:${location.key}`}>
            <Route path="/" element={<Overview assessment={assessment} />} />
            <Route path="/hostnames" element={<Hostnames assessment={assessment} />} />
            <Route path="/observations" element={<Observations assessment={assessment} />} />
            <Route path="/audit" element={<Audit assessment={assessment} />} />
          </Routes> : id === "none"
            ? <EmptyState title="Select an assessment" description="Choose a sample assessment to preview dashboard evidence." />
            : <ErrorState title="Assessment unavailable" description="The requested assessment is unavailable in this local preview." onRetry={() => selectAssessment(defaultAssessment)} />}
        </div>
      </PageContainer>
    </div>
  </div>
}
