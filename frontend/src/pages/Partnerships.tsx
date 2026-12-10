import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function Partnerships() {
  const [rows, setRows] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [form, setForm] = useState({ business_name: '', partner_type: '', contact: '', notes: '' })
  const load = () => api.partnerships().then(setRows).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  const create = async () => {
    try { await api.createPartnership(form); setForm({ business_name: '', partner_type: '', contact: '', notes: '' }); load() }
    catch (e: any) { setErr(e.message) }
  }
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Partnerships — White-Label Pipeline</h1>
        <p className="text-muted text-sm">Agencies & consultants who may outsource development to you.</p></div>
      <Card title="Add partnership opportunity">
        <div className="grid md:grid-cols-4 gap-2">
          <input className="bg-ink border border-line rounded p-2" placeholder="Business name" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Type (e.g. Marketing agency)" value={form.partner_type} onChange={(e) => setForm({ ...form, partner_type: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Public contact" value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />
          <input className="bg-ink border border-line rounded p-2" placeholder="Notes" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
        </div>
        <button onClick={create} className="mt-3 bg-accent text-ink font-semibold px-4 py-2 rounded">Add partnership</button>
      </Card>
      <Card title="Pipeline">
        {rows.length === 0 ? <Empty message="No partnerships yet." /> :
          rows.map((p: any) => (
            <div key={p.id} className="flex justify-between py-2 border-b border-line last:border-0 text-sm">
              <div><p className="font-medium">{p.business_name}</p>
                <p className="text-xs text-muted">{p.partner_type} · {p.contact} · {p.notes}</p></div>
              <Badge>{p.status}</Badge>
            </div>
          ))}
      </Card>
    </div>
  )
}
