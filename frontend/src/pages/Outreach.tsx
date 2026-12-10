import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Outreach() {
  const [drafts, setDrafts] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const load = () => api.drafts().then(setDrafts).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  const act = async (fn: () => Promise<any>) => {
    try { await fn(); setMsg('Done.'); load() } catch (e: any) { setErr(e.message) }
  }
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Outreach Preparation Centre</h1>
        <p className="text-muted text-sm">Drafts only — you send personally. CLIENTHUNTER never auto-sends from this page. Opted-out prospects are blocked.</p></div>
      {msg && <p className="text-emerald-300 text-sm">{msg}</p>}
      <Card title="All drafts">
        {drafts.length === 0 ? <Empty message="No drafts yet. Generate one from a prospect profile." /> :
          drafts.map((d: any) => (
            <div key={d.id} className="border border-line rounded p-3 mb-2">
              <div className="flex justify-between"><b>Prospect #{d.prospect_id} · {d.channel} · {d.style}</b><Badge>{d.status}</Badge></div>
              {d.subject && <p className="text-sm mt-1">Subject: {d.subject}</p>}
              <pre className="whitespace-pre-wrap text-sm mt-1">{d.body}</pre>
              <div className="flex gap-2 mt-2">
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => navigator.clipboard.writeText(d.body)}>Copy</button>
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => act(() => api.updateDraft(d.id, { status: 'approved' }))}>Approve</button>
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => act(() => api.updateDraft(d.id, { status: 'recorded' }))}>Mark sent by me</button>
              </div>
            </div>
          ))}
      </Card>
    </div>
  )
}
