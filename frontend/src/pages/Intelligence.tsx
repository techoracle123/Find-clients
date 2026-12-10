import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Intelligence() {
  const [reports, setReports] = useState<any[]>([])
  const [evidence, setEvidence] = useState<any[]>([])
  const [err, setErr] = useState('')
  useEffect(() => {
    Promise.all([api.reports(), api.evidence()]).then(([r, e]) => { setReports(r); setEvidence(e) }).catch((x) => setErr(x.message))
  }, [])
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Intelligence — Research Reports & Evidence</h1>
        <p className="text-muted text-sm">Every finding is labelled VERIFIED (observed), INFERRED (hypothesis) or UNKNOWN.</p></div>
      <Card title="Research reports">
        {reports.length === 0 ? <Empty message="No reports yet. Research a prospect from its profile." /> :
          reports.map((r: any) => (
            <div key={r.id} className="border border-line rounded p-3 mb-2 text-sm">
              <p><b>Prospect #{r.prospect_id}</b> · Confidence: {r.confidence} · Service: {r.recommended_service}</p>
              <p className="text-muted mt-1">{r.summary}</p>
            </div>
          ))}
      </Card>
      <Card title="Evidence log">
        {evidence.length === 0 ? <Empty message="No evidence recorded." /> :
          evidence.map((e: any) => (
            <div key={e.id} className="py-2 border-b border-line last:border-0 text-sm">
              <Badge tone={e.confidence === 'verified' ? 'green' : e.confidence === 'inferred' ? 'amber' : 'slate'}>{e.confidence}</Badge>
              <span className="ml-2">{e.finding}</span>
              <span className="text-muted text-xs"> · Prospect #{e.prospect_id} · {e.source_url}</span>
            </div>
          ))}
      </Card>
    </div>
  )
}
