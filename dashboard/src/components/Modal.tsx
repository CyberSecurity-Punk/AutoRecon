import { useEffect, useRef } from "react"
import type { ReactNode } from "react"

export function Modal({ label, className, children, onClose }: {
  label: string
  className: string
  children: ReactNode
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    const previousFocus = document.activeElement
    if (!dialog) return
    dialog.showModal()
    return () => {
      dialog.close()
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus()
    }
  }, [])
  return <dialog ref={ref} aria-label={label} className={className} onCancel={(event) => {
    event.preventDefault()
    onClose()
  }} onClick={(event) => {
    if (event.target === event.currentTarget) onClose()
  }}><div className="modal-inner">{children}</div></dialog>
}
