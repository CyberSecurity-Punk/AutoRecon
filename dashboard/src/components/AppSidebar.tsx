import { PanelLeftClose, PanelLeftOpen, Radar, X } from "lucide-react"
import { NavLink } from "react-router-dom"
import { version } from "../../package.json"
import { navigation } from "../layouts/navigation"
import { DatabaseStatus } from "./DatabaseStatus"
import type { DatabaseState } from "./DatabaseStatus"

export function AppSidebar({ collapsed = false, mobile = false, search, onToggle, onNavigate, databaseState }: {
  collapsed?: boolean
  mobile?: boolean
  search: string
  onToggle: () => void
  onNavigate?: () => void
  databaseState?: DatabaseState
}) {
  const ToggleIcon = mobile ? X : collapsed ? PanelLeftOpen : PanelLeftClose
  const toggleLabel = mobile ? "Close navigation" : collapsed ? "Expand sidebar" : "Collapse sidebar"
  return <aside className={`app-sidebar${collapsed ? " sidebar-collapsed" : ""}${mobile ? " sidebar-mobile" : ""}`}>
    <div className="sidebar-brand">
      <span className="brand-mark"><Radar size={21} aria-hidden /></span>
      <div className={collapsed ? "sr-only" : "brand-name"}>AutoRecon</div>
      <button type="button" className="icon-button sidebar-toggle" title={toggleLabel} aria-label={toggleLabel} onClick={onToggle}><ToggleIcon size={17} /></button>
    </div>
    <nav className="sidebar-nav" aria-label="Dashboard navigation">
      {navigation.map(({ title, path, icon: Icon }) =>
        <NavLink key={path} to={{ pathname: path, search }} end={path === "/"} className="nav-link" title={collapsed ? title : undefined} onClick={onNavigate}>
          <Icon size={18} aria-hidden /><span className={collapsed ? "sr-only" : undefined}>{title}</span>
        </NavLink>,
      )}
    </nav>
    <footer className="sidebar-footer">
      <DatabaseStatus state={databaseState} />
      <div className={collapsed ? "sr-only" : "sidebar-version"}>Dashboard <span>v{version}</span></div>
    </footer>
  </aside>
}
