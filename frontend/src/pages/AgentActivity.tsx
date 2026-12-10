import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function AgentActivity() {
  const [agents, setAgents] = useState<any[]>([])
  const [history, setHistory] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [prospectId, setProspectId] = useState('')
  const [result, setResult] = useState<any>(null)
  const load = () => Promise.all([api.agents(), api.agentHistory()]).then(([a,h]) => { setAgents(a); setHistory(h) }).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  const run = async (workflow: string) => {
    setBusy(true); setErr(''); setResult(null)
    try { const r = await api.runAgent({ workflow, prospect_id: prospectId ? Number(prospectId) : undefined }); setResult(r); load() }
    catch (e: any) { setErr(e.message) }
    setBusy(false)
  }
  if (err && !agents.length) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Agent Activity</h1><p className="text-muted text-sm">Agent runs are real executions; history reports success/failure and duration.</p></div>
      {err && <ErrorBox message={err} />}
      <Card title="Specialised agents">
        <div className="grid md:grid-cols-2 gap-3">{agents.map((a: any) => <div key={a.id} className="border border-line rounded p-3"><b>{a.name}</b><p className="text-xs text-muted mt-1">{a.role}</p></div>)}</div>
        <div className="flex flex-wrap gap-2 mt-4">
          <input className="bg-ink border border-line rounded p-2" placeholder="Prospect ID" value={prospectId} onChange={(e) => setProspectId(e.target.value)} />
          {['analyst','scorer','outreach','demo','proposal','followup','full'].map((w) => <button key={w} disabled={busy} onClick={() => run(w)} className="border border-line px-3 py-2 rounded capitalize disabled:opacity-50">Run {w}</button>)}
        </div>
        {result && <pre className="text-xs bg-ink p-3 rounded mt-3 overflow-auto max-h-64">{JSON.stringify(result, null, 2)}</pre>}
      </Card>
      <Card title="Execution history">
        {history.length === 0 ? <Empty message="No agent executions yet." /> : history.map((h: any) => (
          <div key={h.id} className="grid md:grid-cols-5 gap-2 py-2 border-b border-line last:border-0 text-sm">
            <b>{h.agent}</b><span>Prospect #{h.prospect_id ?? '—'}</span><Badge tone={h.status === 'success' ? 'green' : 'red'}>{h.status}</Badge>
            <span className="text-muted">{h.duration_ms} ms</span><span className="text-xs text-muted">{h.error || h.output || h.created_at}</span>
          </div>
        ))}
      </Card>
    </div>
  )
}
