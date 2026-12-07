import { Globe2, LayoutDashboard, ListChecks, Server } from "lucide-react"

export const navigation = [
  { path: "/", title: "Overview", icon: LayoutDashboard },
  { path: "/hostnames", title: "Hostnames", icon: Globe2 },
  { path: "/observations", title: "HTTP Observations", icon: Server },
  { path: "/audit", title: "Audit", icon: ListChecks },
] as const
