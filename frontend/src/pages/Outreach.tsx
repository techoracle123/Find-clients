import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Outreach() {
  const [drafts, setDrafts] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const [copied, setCopied] = useState<number | null>(null)
  const load = () => api.drafts().then(setDrafts).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])

  const act = async (fn: () => Promise<any>) => {
    setErr(''); setMsg('')
    try { const r = await fn(); setMsg(r?.note || 'Saved.'); load() } catch (e: any) { setErr(e.message) }
  }
  const copy = async (d: any) => {
    const text = d.subject ? `Subject: ${d.subject}\n\n${d.body}` : d.body
    try {
      await navigator.clipboard.writeText(text)
      setCopied(d.id); setMsg('Message copied — paste it into your own mail app or chat to send it yourself.')
      setTimeout(() => setCopied(null), 4000)
    } catch {
      setErr('Clipboard permission denied. Select the text below and copy it manually.')
    }
  }

  if (err && drafts.length === 0) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Outreach Preparation Centre</h1>
        <p className="text-muted text-sm">Drafts only — you send personally. CLIENTHUNTER never auto-sends from this page. Opted-out prospects are blocked.</p></div>
      {err && <ErrorBox message={err} />}
      {msg && <p className="text-emerald-300 text-sm">{msg}</p>}
      <Card title="All drafts">
        {drafts.length === 0 ? <Empty message="No drafts yet. Generate one from a prospect profile." /> :
          drafts.map((d: any) => (
            <div key={d.id} className="border border-line rounded p-3 mb-2">
              <div className="flex justify-between">
                <b>{d.prospect_name || `Prospect #${d.prospect_id}`} · {d.channel} · {d.style}</b>
                <Badge>{d.status}</Badge>
              </div>
              {d.prospect_contact && <p className="text-xs text-muted mt-1">To: {d.prospect_contact}</p>}
              {d.subject && <p className="text-sm mt-1"><span className="text-muted">Subject: </span>{d.subject}</p>}
              <pre className="whitespace-pre-wrap text-sm mt-1">{d.body}</pre>
              <div className="flex flex-wrap gap-2 mt-2 items-center">
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => copy(d)}>{copied === d.id ? 'Copied ✓' : 'Copy message'}</button>
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => act(() => api.updateDraft(d.id, { status: 'approved' }))}>Approve</button>
                <button className="text-xs bg-accent text-ink font-semibold px-2 py-1 rounded disabled:opacity-50"
                  disabled={['recorded', 'sent'].includes(d.status)}
                  onClick={() => act(() => api.recordSent(d.id))}>
                  {['recorded', 'sent'].includes(d.status) ? 'Sent — recorded' : 'I sent this myself'}
                </button>
                <span className="text-xs text-muted">Recording marks the prospect contacted and schedules the next follow-up.</span>
              </div>
            </div>
          ))}
      </Card>
    </div>
  )
}
