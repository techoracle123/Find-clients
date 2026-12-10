import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Followups() {
  const [rows, setRows] = useState<any[]>([])
  const [convs, setConvs] = useState<any[]>([])
  const [err, setErr] = useState('')
  const load = () => Promise.all([api.followups(), api.conversations()]).then(([f, c]) => { setRows(f); setConvs(c) }).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Follow-up Tracker</h1>
        <p className="text-muted text-sm">Nothing is ever sent automatically from here. Opt-outs stop all future outreach preparation.</p></div>
      <Card title="Follow-up tasks">
        {rows.length === 0 ? <Empty message="No follow-ups scheduled." /> :
          rows.map((f: any) => (
            <div key={f.id} className="flex justify-between py-2 border-b border-line last:border-0 text-sm">
              <div><p className="font-medium">{f.title}</p>
                <p className="text-xs text-muted">Prospect #{f.prospect_id} · Due {f.due_date ? new Date(f.due_date).toLocaleString() : '—'}</p></div>
              <div className="flex gap-2 items-center"><Badge>{f.status}</Badge>
                {f.status === 'pending' && <button className="text-xs border border-line px-2 py-1 rounded" onClick={async () => { await api.updateFollowup(f.id, 'done'); load() }}>Mark done</button>}
              </div>
            </div>
          ))}
      </Card>
      <Card title="Conversation log (classified replies)">
        {convs.length === 0 ? <Empty message="No conversations recorded. Record replies from a prospect profile." /> :
          convs.map((c: any) => (
            <div key={c.id} className="py-2 border-b border-line last:border-0 text-sm">
              <Badge tone={c.classification === 'opt_out' ? 'red' : c.classification === 'interested' ? 'green' : 'sky'}>{c.classification}</Badge>
              <span className="ml-2">Prospect #{c.prospect_id} · {c.direction}</span>
              <p className="text-muted mt-1">{c.message}</p>
            </div>
          ))}
      </Card>
    </div>
  )
}
