import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, ScoreBar } from '../components/ui'

const STATUSES = ['new', 'researching', 'qualified', 'outreach_prepared', 'contacted', 'reply_received', 'interested', 'not_interested', 'proposal_requested', 'proposal_prepared', 'negotiating', 'won', 'lost', 'opted_out']

export default function Prospects() {
  const [rows, setRows] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [err, setErr] = useState('')
  const [form, setForm] = useState({ business_name: '', industry: '', country: '', city: '', website: '', email: '', phone: '', source_url: '', description: '' })
  const [msg, setMsg] = useState('')
  const [filter, setFilter] = useState<'all' | 'high' | 'contact' | 'nosite'>('all')

  const load = () => {
    const q = `?search=${encodeURIComponent(search)}&status=${status}&limit=100`
    api.prospects(q).then(setRows).catch((e) => setErr(e.message))
  }
  useEffect(load, [search, status])

  const create = async () => {
    setErr(''); setMsg('')
    try {
      await api.createProspect(form)
      setForm({ business_name: '', industry: '', country: '', city: '', website: '', email: '', phone: '', source_url: '', description: '' })
      setMsg('Prospect added.'); load()
    } catch (e: any) { setErr(e.message) }
  }

  const setStatusFor = async (id: number, s: string) => {
    try { await api.updateProspect(id, { status: s }); load() } catch (e: any) { setErr(e.message) }
  }

  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Prospects CRM</h1>
        <p className="text-muted text-sm">Every prospect has a unique ID, source and verification status. Duplicates are blocked.</p></div>
      {err && <ErrorBox message={err} />}
      {msg && <p className="text-emerald-300 text-sm">{msg}</p>}
      <Card title="Add prospect manually">
        <div className="grid md:grid-cols-4 gap-2">
          <input className="bg-ink border border-line rounded p-2" placeholder="Business name *" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Industry" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Country" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="City" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Website URL" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Public email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Public phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Source URL for public contact/info" value={form.source_url} onChange={(e) => setForm({ ...form, source_url: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </div>
        <div className="flex gap-2 mt-3">
          <button onClick={create} className="bg-accent text-ink font-semibold px-4 py-2 rounded">Add prospect</button>
          <a href={api.exportCsvUrl} className="border border-line px-4 py-2 rounded">Export CSV</a>
        </div>
      </Card>
      <div className="flex flex-wrap gap-2">
        {([['all', 'All'], ['high', 'High potential'], ['contact', 'Has public contact'], ['nosite', 'No website']] as const).map(([key, label]) => (
          <button key={key} onClick={() => setFilter(key)}
            className={`text-xs px-3 py-1.5 rounded border ${filter === key ? 'bg-accent text-ink border-accent font-semibold' : 'border-line text-slate-300'}`}>
            {label}
          </button>
        ))}
      </div>
      <div className="flex gap-2">
        <input className="bg-panel border border-line rounded p-2 flex-1" placeholder="Search businesses…" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="bg-panel border border-line rounded p-2" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}
        </select>
      </div>
      {rows.filter((p: any) => filter === 'high' ? (p.latest_score ?? 0) >= 75
        : filter === 'contact' ? Boolean(p.email || p.phone)
        : filter === 'nosite' ? !p.website
        : true).length === 0 ? <Empty message="No prospects match. Add one above or import via Discovery." /> :
        <div className="overflow-x-auto bg-panel border border-line rounded-xl">
          <table className="w-full text-sm">
            <thead><tr className="text-left text-muted border-b border-line">
              <th className="p-3">Business</th><th>Industry</th><th>Location</th><th>Score</th><th>Status</th><th>Verification</th><th></th>
            </tr></thead>
            <tbody>
              {rows.filter((p: any) => filter === 'high' ? (p.latest_score ?? 0) >= 75
                : filter === 'contact' ? Boolean(p.email || p.phone)
                : filter === 'nosite' ? !p.website
                : true).map((p: any) => (
                <tr key={p.id} className="border-b border-line last:border-0 hover:bg-panel2">
                  <td className="p-3"><Link className="text-accent font-medium" to={`/prospects/${p.id}`}>{p.business_name}</Link>
                    <div className="text-xs text-muted">{p.website || 'no website'}{p.email ? ` · ${p.email}` : ''}{p.phone ? ` · ${p.phone}` : ''}</div></td>
                  <td>{p.industry || '—'}</td>
                  <td>{p.city || p.country || '—'}</td>
                  <td><ScoreBar score={p.latest_score} /></td>
                  <td><select className="bg-ink border border-line rounded p-1 text-xs" value={p.status} onChange={(e) => setStatusFor(p.id, e.target.value)}>
                    {STATUSES.map((s) => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}</select></td>
                  <td><select title="Only mark verified after checking public source and business email" className="bg-ink border border-line rounded p-1 text-xs" value={p.verification_status} onChange={async (e) => { try { await api.updateProspect(p.id, { verification_status: e.target.value }); load() } catch (x: any) { setErr(x.message) } }}><option value="unverified">unverified</option><option value="partially_verified">partial</option><option value="verified">verified by owner</option></select></td>
                  <td><Link className="text-accent text-xs" to={`/prospects/${p.id}`}>Open →</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>}
    </div>
  )
}
