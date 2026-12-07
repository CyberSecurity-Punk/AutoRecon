import { X } from "lucide-react"
import { useEffect, useId, useRef } from "react"
import type { ReactNode } from "react"
import { useMediaQuery } from "../hooks/useMediaQuery"
import { Modal } from "./Modal"

export function DetailDrawer({ title, subtitle, children, onClose }: {
  title: string
  subtitle: string
  children: ReactNode
  onClose: () => void
}) {
  const docked = useMediaQuery("(min-width: 1280px)")
  const id = useId()
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (!docked) return
    const previousFocus = document.activeElement
    heading.current?.focus()
    return () => {
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus()
    }
  }, [docked])
  const content = <>
    <div className="drawer-heading">
      <div><p>{subtitle}</p><h2 id={id} ref={heading} tabIndex={-1}>{title}</h2></div>
      <button type="button" className="icon-button" aria-label="Close details" onClick={onClose}><X size={18} /></button>
    </div>
    <div className="drawer-content">{children}</div>
  </>
  if (docked) return <aside className="detail-drawer docked-drawer" aria-labelledby={id} onKeyDown={(event) => {
    if (event.key === "Escape") onClose()
  }}>{content}</aside>
  return <Modal label={`${subtitle} for ${title}`} className="detail-drawer drawer-dialog" onClose={onClose}>{content}</Modal>
}

export function DetailFields({ fields }: { fields: [string, ReactNode][] }) {
  return <dl className="detail-fields">
    {fields.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>
}
