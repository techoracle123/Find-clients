import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Followups() {
  const [rows, setRows] = useState<any[]>([])
  const [convs, setConvs] = useState<any[]>([])
  const [drafts, setDrafts] = useState<any[]>([])
  const [prepared, setPrepared] = useState<Record<number, any>>({})
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')

  const load = () => Promise.all([api.followups(), api.conversations(), api.drafts()])
    .then(([f, c, d]) => { setRows(f); setConvs(c); setDrafts(d) })
    .catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])

  const followupDraft = (prospectId: number) => prepared[prospectId] ||
    drafts.find((d) => d.prospect_id === prospectId && d.style === 'automated_followup' && ['draft', 'approved'].includes(d.status))

  const prepare = async (f: any) => {
    setErr(''); setMsg('')
    try {
      const d = await api.prepareFollowup(f.id)
      setPrepared({ ...prepared, [f.prospect_id]: d })
      setMsg(`Message prepared for ${f.business_name || `prospect #${f.prospect_id}`}. Copy it and send it yourself.`)
      load()
    } catch (e: any) { setErr(e.message); load() }
  }
  const copy = async (d: any) => {
    const text = d.subject ? `Subject: ${d.subject}\n\n${d.body}` : d.body
    try { await navigator.clipboard.writeText(text); setMsg('Copied. Send it from your own account, then record it below.') }
    catch { setErr('Clipboard blocked — select the message text and copy it manually.') }
  }
  const record = async (d: any) => {
    setErr(''); setMsg('')
    try { const r = await api.recordSent(d.draft_id ?? d.id); setMsg(r.note); load() }
    catch (e: any) { setErr(e.message) }
  }

  if (err && rows.length === 0) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Follow-up Tracker</h1>
        <p className="text-muted text-sm">Nothing is ever sent automatically from here. Prepare a message, send it yourself, then record it. Opt-outs stop all future outreach preparation.</p></div>
      {err && <ErrorBox message={err} />}
      {msg && <p className="text-emerald-300 text-sm">{msg}</p>}
      <Card title="Follow-up tasks">
        {rows.length === 0 ? <Empty message="No follow-ups scheduled. Recording a send from Outreach schedules the next one." /> :
          rows.map((f: any) => {
            const d = followupDraft(f.prospect_id)
            return (
              <div key={f.id} className="py-3 border-b border-line last:border-0 text-sm">
                <div className="flex justify-between items-start gap-3">
                  <div>
                    <p className="font-medium">{f.title}</p>
                    <p className="text-xs text-muted">{f.business_name || `Prospect #${f.prospect_id}`} · Due {f.due_date ? new Date(f.due_date).toLocaleString() : '—'}{f.overdue ? ' · overdue' : ''}</p>
                  </div>
                  <div className="flex gap-2 items-center shrink-0">
                    <Badge tone={f.overdue ? 'red' : 'slate'}>{f.status}</Badge>
                    {f.status === 'pending' && <>
                      <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => prepare(f)}>{d ? 'Show message' : 'Prepare message'}</button>
                      <button className="text-xs border border-line px-2 py-1 rounded" onClick={async () => { await api.updateFollowup(f.id, 'done'); load() }}>Mark done</button>
                    </>}
                  </div>
                </div>
                {f.status === 'pending' && d && (
                  <div className="mt-2 border border-line rounded p-3 bg-ink/40">
                    {d.subject && <p className="text-sm"><span className="text-muted">Subject: </span>{d.subject}</p>}
                    <pre className="whitespace-pre-wrap text-sm mt-1">{d.body}</pre>
                    <div className="flex flex-wrap gap-2 mt-2 items-center">
                      <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => copy(d)}>Copy message</button>
                      <button className="text-xs bg-accent text-ink font-semibold px-2 py-1 rounded" onClick={() => record(d)}>I sent this myself</button>
                      <span className="text-xs text-muted">Recording closes the due task. One follow-up per prospect — no endless chasing.</span>
                    </div>
                  </div>
                )}
              </div>
            )
          })}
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
