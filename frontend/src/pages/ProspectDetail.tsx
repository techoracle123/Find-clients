import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, ScoreBar } from '../components/ui'

export default function ProspectDetail() {
  const { id } = useParams()
  const pid = Number(id)
  const [profile, setProfile] = useState<any>(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')
  const [reply, setReply] = useState('')
  const [channel, setChannel] = useState('email')
  const [style, setStyle] = useState('professional')
  const [prop, setProp] = useState({ currency: 'NGN', estimate_low: '', estimate_high: '', requirements: '' })
  const [rev, setRev] = useState({ amount: '', currency: 'NGN', description: '' })

  const load = () => api.profile(pid).then(setProfile).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [pid])

  const act = async (label: string, fn: () => Promise<any>) => {
    setBusy(label); setErr(''); setMsg('')
    try { const r = await fn(); setMsg(JSON.stringify(r).slice(0, 300)); load() }
    catch (e: any) { setErr(e.message) }
    setBusy('')
  }

  if (err && !profile) return <ErrorBox message={err} />
  if (!profile) return <p className="text-muted">Loading profile…</p>
  const p = profile.prospect
  const latestScore = profile.scores[0]
  const latestReport = profile.reports[0]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{p.business_name}</h1>
        <p className="text-muted text-sm">{p.industry || '—'} · {p.city || p.country || '—'} · {p.website || 'no website'} · Source: {p.source} · {p.verification_status}</p>
        <div className="flex gap-2 mt-2"><Badge tone="sky">{p.status.replace('_', ' ')}</Badge>
          {latestScore && <span className="flex items-center gap-2 text-sm">Score <ScoreBar score={latestScore.total} /> ({latestScore.priority})</span>}</div>
      </div>
      {err && <ErrorBox message={err} />}
      {msg && <p className="text-emerald-300 text-sm break-all">{msg}</p>}

      <Card title="Agent workflow — run the full pipeline">
        <div className="flex flex-wrap gap-2">
          <button disabled={!!busy} onClick={() => act('research', () => api.research(pid))} className="bg-accent text-ink font-semibold px-3 py-2 rounded">1 · Research (Analyst)</button>
          <button disabled={!!busy} onClick={() => act('score', () => api.score(pid))} className="bg-panel2 border border-line px-3 py-2 rounded">2 · Score (Scorer)</button>
          <button disabled={!!busy} onClick={() => act('outreach', () => api.outreach(pid, channel, style))} className="bg-panel2 border border-line px-3 py-2 rounded">3 · Draft outreach</button>
          <button disabled={!!busy} onClick={() => act('demo', () => api.demo(pid, 'website'))} className="bg-panel2 border border-line px-3 py-2 rounded">4 · Build demo</button>
          <button disabled={!!busy} onClick={() => act('proposal', () => api.proposal(pid, { currency: prop.currency, estimate_low: Number(prop.estimate_low) || 0, estimate_high: Number(prop.estimate_high) || 0, requirements: prop.requirements }))} className="bg-panel2 border border-line px-3 py-2 rounded">5 · Proposal</button>
          <button disabled={!!busy} onClick={() => act('followup', () => api.scheduleFollowup(pid, { title: 'Follow up', notes: 'Auto-scheduled' }))} className="bg-panel2 border border-line px-3 py-2 rounded">6 · Follow-up</button>
        </div>
        <div className="flex gap-2 mt-3">
          <select className="bg-ink border border-line rounded p-2" value={channel} onChange={(e) => setChannel(e.target.value)}>
            <option value="email">Email</option><option value="linkedin">LinkedIn</option><option value="whatsapp">WhatsApp</option>
            <option value="instagram">Instagram</option><option value="video_script">Video script</option><option value="audit">Audit summary</option>
          </select>
          <select className="bg-ink border border-line rounded p-2" value={style} onChange={(e) => setStyle(e.target.value)}>
            <option value="professional">Professional</option><option value="friendly">Friendly</option>
            <option value="direct">Direct</option><option value="consultative">Consultative</option>
          </select>
        </div>
      </Card>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Intelligence report">
          {latestReport ? (
            <div className="text-sm space-y-2">
              <p>{latestReport.summary}</p>
              <p><b>Recommended service:</b> {latestReport.recommended_service} · Confidence: {latestReport.confidence}</p>
              {(latestReport.findings || []).map((f: any, i: number) => (
                <div key={i} className="border border-line rounded p-2">
                  <Badge tone={f.confidence === 'verified' ? 'green' : f.confidence === 'inferred' ? 'amber' : 'slate'}>{f.confidence}</Badge>
                  <p className="mt-1">{f.finding}</p>
                  <p className="text-xs text-muted">Evidence: {f.evidence} · Impact: {f.impact} · Fix: {f.recommendation}</p>
                </div>
              ))}
            </div>
          ) : <Empty message="Not researched yet. Click '1 · Research'." />}
        </Card>
        <Card title="Score breakdown">
          {latestScore ? (
            <div className="text-sm space-y-1">
              {Object.entries(latestScore.breakdown || {}).map(([k, v]: any) => (
                <div key={k} className="flex justify-between"><span className="capitalize">{k.replace('_', ' ')}</span><b>{v}</b></div>
              ))}
              <p className="text-muted text-xs mt-2">{latestScore.explanation}</p>
            </div>
          ) : <Empty message="No score yet. Research first, then score." />}
        </Card>
      </div>

      <Card title="Outreach drafts (owner sends personally — CLIENTHUNTER never auto-sends drafts)">
        {profile.drafts.length === 0 ? <Empty message="No drafts yet." /> :
          profile.drafts.map((d: any) => (
            <div key={d.id} className="border border-line rounded p-3 mb-2">
              <div className="flex justify-between"><b>{d.channel} · {d.style}</b><Badge>{d.status}</Badge></div>
              {d.subject && <p className="text-sm mt-1">Subject: {d.subject}</p>}
              <pre className="whitespace-pre-wrap text-sm mt-1">{d.body}</pre>
              <div className="flex flex-wrap gap-2 mt-2 items-center">
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => act('copy', async () => {
                  const text = d.subject ? `Subject: ${d.subject}\n\n${d.body}` : d.body
                  try { await navigator.clipboard.writeText(text) } catch { return { note: 'Clipboard blocked — select the text and copy it manually.' } }
                  return { note: 'Copied. Paste into your own mail app or chat and send it yourself.' }
                })}>Copy message</button>
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={() => act('approve', () => api.updateDraft(d.id, { status: 'approved' }))}>Approve</button>
                <button className="text-xs bg-accent text-ink font-semibold px-2 py-1 rounded disabled:opacity-50"
                  disabled={['recorded', 'sent'].includes(d.status)}
                  onClick={() => act('record', () => api.recordSent(d.id))}>
                  {['recorded', 'sent'].includes(d.status) ? 'Sent — recorded' : 'I sent this myself'}
                </button>
                <span className="text-xs text-muted">Records the send, marks contacted, schedules the follow-up.</span>
              </div>
            </div>
          ))}
      </Card>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Demos">
          {profile.demos.length === 0 ? <Empty message="No demos yet." /> :
            profile.demos.map((d: any) => (
              <div key={d.id} className="py-2 border-b border-line last:border-0 text-sm">
                {d.title} · <Badge>{d.status}</Badge>
                <a className="text-accent ml-2" href={`/demos/${d.path}/index.html`} target="_blank" rel="noreferrer">Preview →</a>
              </div>
            ))}
        </Card>
        <Card title="Proposals">
          {profile.proposals.length === 0 ? <Empty message="No proposals yet." /> :
            profile.proposals.map((pr: any) => (
              <div key={pr.id} className="py-2 border-b border-line last:border-0 text-sm">
                {pr.title} · {pr.currency} {Number(pr.estimate_low).toLocaleString()}–{Number(pr.estimate_high).toLocaleString()} (estimate)
                <a className="text-accent ml-2" href={`/api/proposals/${pr.id}/pdf`}>Download PDF</a>
              </div>
            ))}
          <div className="grid grid-cols-4 gap-2 mt-3">
            <select className="bg-ink border border-line rounded p-2" value={prop.currency} onChange={(e) => setProp({ ...prop, currency: e.target.value })}>
              <option>NGN</option><option>USD</option><option>GBP</option>
            </select>
            <input className="bg-ink border border-line rounded p-2" placeholder="Est. low" value={prop.estimate_low} onChange={(e) => setProp({ ...prop, estimate_low: e.target.value })} />
            <input className="bg-ink border border-line rounded p-2" placeholder="Est. high" value={prop.estimate_high} onChange={(e) => setProp({ ...prop, estimate_high: e.target.value })} />
            <input className="bg-ink border border-line rounded p-2" placeholder="Requirements" value={prop.requirements} onChange={(e) => setProp({ ...prop, requirements: e.target.value })} />
          </div>
        </Card>
      </div>

      <Card title="Record a reply (auto-classified by Follow-up Agent)">
        <div className="flex gap-2">
          <input className="bg-ink border border-line rounded p-2 flex-1" placeholder="Paste the prospect's reply…" value={reply} onChange={(e) => setReply(e.target.value)} />
          <button onClick={() => act('reply', () => api.conversation(pid, { message: reply }))} className="bg-accent text-ink font-semibold px-4 py-2 rounded">Classify & record</button>
        </div>
        <div className="flex gap-2 mt-3">
          <input className="bg-ink border border-line rounded p-2" placeholder="Revenue amount" value={rev.amount} onChange={(e) => setRev({ ...rev, amount: e.target.value })} />
          <select className="bg-ink border border-line rounded p-2" value={rev.currency} onChange={(e) => setRev({ ...rev, currency: e.target.value })}>
            <option>NGN</option><option>USD</option><option>GBP</option>
          </select>
          <input className="bg-ink border border-line rounded p-2 flex-1" placeholder="Description" value={rev.description} onChange={(e) => setRev({ ...rev, description: e.target.value })} />
          <button onClick={() => act('revenue', () => api.revenue({ prospect_id: pid, amount: Number(rev.amount) || 0, currency: rev.currency, description: rev.description }))} className="border border-line px-4 py-2 rounded">Record revenue (marks Won)</button>
        </div>
      </Card>
    </div>
  )
}
