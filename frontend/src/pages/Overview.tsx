import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, ScoreBar, Stat } from '../components/ui'

export default function Overview() {
  const [a, setA] = useState<any>(null)
  const [prospects, setProspects] = useState<any[]>([])
  const [followups, setFollowups] = useState<any[]>([])
  const [history, setHistory] = useState<any[]>([])
  const [err, setErr] = useState('')

  const load = () => {
    Promise.all([api.analytics(), api.prospects('?limit=8'), api.followups(), api.agentHistory()])
      .then(([an, pr, fu, hi]) => { setA(an); setProspects(pr); setFollowups(fu.filter((f: any) => f.status === 'pending').slice(0, 5)); setHistory(hi.slice(0, 5)) })
      .catch((e) => setErr(e.message))
  }
  useEffect(load, [])

  if (err) return <ErrorBox message={err} />
  if (!a) return <p className="text-muted">Loading operations…</p>

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Operations Overview</h1>
        <p className="text-muted text-sm">Real data from the database — no invented statistics.</p>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Stat label="Discovered" value={a.total_prospects} />
        <Stat label="Researched" value={a.researched} />
        <Stat label="Qualified" value={a.qualified} />
        <Stat label="Revenue (₦)" value={`₦${Number(a.revenue_total).toLocaleString()}`} sub={`${a.won} won · ${a.lost} lost`} />
        <Stat label="Contacted" value={a.contacted} />
        <Stat label="Replies" value={a.replies} />
        <Stat label="Interested" value={a.interested} />
        <Stat label="Proposals" value={a.proposals} />
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Recent discoveries" action={<Link className="text-accent text-sm" to="/prospects">View all →</Link>}>
          {prospects.length === 0 ? <Empty message="No prospects yet. Go to Discovery to add your first business." /> :
            prospects.map((p: any) => (
              <div key={p.id} className="flex justify-between py-2 border-b border-line last:border-0">
                <div>
                  <p className="font-medium">{p.business_name}</p>
                  <p className="text-xs text-muted">{p.industry || '—'} · {p.city || p.country || '—'}</p>
                </div>
                <ScoreBar score={p.latest_score} />
              </div>
            ))}
        </Card>
        <Card title="Upcoming follow-ups">
          {followups.length === 0 ? <Empty message="No pending follow-ups." /> :
            followups.map((f: any) => (
              <div key={f.id} className="py-2 border-b border-line last:border-0">
                <p className="font-medium">{f.title}</p>
                <p className="text-xs text-muted">Prospect #{f.prospect_id} · Due {f.due_date ? new Date(f.due_date).toLocaleString() : '—'}</p>
              </div>
            ))}
        </Card>
        <Card title="Pipeline by status">
          {a.by_status.map((s: any) => (
            <div key={s.status} className="flex justify-between py-1.5">
              <span className="capitalize">{s.status.replace('_', ' ')}</span>
              <Badge tone="sky">{s.count}</Badge>
            </div>
          ))}
        </Card>
        <Card title="Agent activity (latest)">
          {history.length === 0 ? <Empty message="No agent executions yet. Run research from a prospect profile." /> :
            history.map((h: any) => (
              <div key={h.id} className="py-1.5 border-b border-line last:border-0 text-sm">
                <span className="font-medium">{h.agent}</span> · <Badge tone={h.status === 'success' ? 'green' : 'red'}>{h.status}</Badge>
                <span className="text-muted text-xs ml-2">{h.created_at ? new Date(h.created_at).toLocaleString() : ''}</span>
              </div>
            ))}
        </Card>
      </div>
    </div>
  )
}
