import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Card, Empty, ErrorBox } from '../components/ui'

export default function Proposals() {
  const [rows, setRows] = useState<any[]>([])
  const [err, setErr] = useState('')
  useEffect(() => { api.proposals().then(setRows).catch((e) => setErr(e.message)) }, [])
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Proposals</h1>
        <p className="text-muted text-sm">Estimates are estimates — never agreed prices. Generate from a prospect profile.</p></div>
      <Card title="All proposals">
        {rows.length === 0 ? <Empty message="No proposals yet." /> :
          rows.map((p: any) => (
            <div key={p.id} className="border border-line rounded p-3 mb-2 text-sm">
              <p className="font-medium">{p.title}</p>
              <p className="text-muted">Prospect #{p.prospect_id} · {p.currency} {Number(p.estimate_low).toLocaleString()}–{Number(p.estimate_high).toLocaleString()} · {p.status}</p>
              <p className="mt-1">Solution: {p.content?.solution}</p>
              <a className="text-accent" href={`/api/proposals/${p.id}/pdf`}>Download PDF</a>
            </div>
          ))}
      </Card>
    </div>
  )
}
