import { Download } from "lucide-react"
import { useLayoutEffect, useRef, useState } from "react"
import { createCsvExport, exportErrorMessage, saveCsv } from "../services/csvExport"
import type { ExportRequest } from "../services/csvExport"

type Feedback = { state: "working" | "done" | "error" | "cancelled"; message: string }

export function CsvExport({ request, enabled, current = true }: { request: ExportRequest; enabled: boolean; current?: boolean }) {
  const [feedback, setFeedback] = useState<Feedback>()
  const active = useRef<AbortController | null>(null)
  const button = useRef<HTMLButtonElement>(null)
  const cancelButton = useRef<HTMLButtonElement>(null)
  const { assessment, dataset, query } = request
  const key = JSON.stringify([dataset, assessment.assessment_id, assessment.scope_id, assessment.revision, query])

  useLayoutEffect(() => {
    if (active.current?.signal.aborted) {
      active.current = null
      setFeedback({ state: "cancelled", message: "Export cancelled because the view changed." })
    }
    return () => active.current?.abort()
  }, [key, current])

  function cancel() {
    active.current?.abort()
    active.current = null
    setFeedback({ state: "cancelled", message: "Export cancelled." })
  }

  useLayoutEffect(() => {
    if (feedback?.state === "working" && document.activeElement === button.current) cancelButton.current?.focus()
  }, [feedback?.state])

  async function start() {
    if (!enabled || active.current) return
    const controller = new AbortController()
    active.current = controller
    setFeedback({ state: "working", message: "Loading matching records…" })
    const report = (message: Feedback) => {
      if (active.current !== controller || controller.signal.aborted) return
      if (message.state !== "working" && document.activeElement === cancelButton.current) button.current?.focus()
      setFeedback(message)
    }
    try {
      const { blob, total } = await createCsvExport(request, controller.signal, ({ phase, page, pages }) => {
        report({ state: "working", message: `${phase} page ${page} of ${pages}…` })
      })
      if (controller.signal.aborted || active.current !== controller) return
      saveCsv(blob, `${dataset}-${assessment.assessment_id}-rev-${assessment.revision}.csv`)
      report({ state: "done", message: `CSV download started for ${total.toLocaleString("en")} ${total === 1 ? "record" : "records"}.` })
    } catch (error) {
      report({ state: "error", message: exportErrorMessage(error) })
    } finally {
      if (active.current === controller) active.current = null
    }
  }

  return <div className="csv-export">
    <div className="csv-actions">
      <button ref={button} type="button" className="control-button" title="Download all records matching the current filters"
        aria-disabled={!enabled || feedback?.state === "working"} onClick={() => void start()}>
        <Download size={16} aria-hidden />Export CSV
      </button>
      {feedback?.state === "working" && <button ref={cancelButton} type="button" className="control-button" onClick={() => {
        cancel()
        button.current?.focus()
      }}>Cancel export</button>}
    </div>
    <span className="csv-feedback" aria-live="polite">{feedback?.state !== "error" ? feedback?.message : ""}</span>
    {feedback?.state === "error" && <span className="csv-error" role="alert">{feedback.message}</span>}
  </div>
}
