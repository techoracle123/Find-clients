import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../lib/api'
import { Card, Empty, ErrorBox, Stat } from '../components/ui'

export default function Analytics() {
  const [a, setA] = useState<any>(null)
  const [err, setErr] = useState('')
  useEffect(() => { api.analytics().then(setA).catch((e) => setErr(e.message)) }, [])
  if (err) return <ErrorBox message={err} />
  if (!a) return <p className="text-muted">Loading analytics…</p>
  const statuses = a.by_status || []
  const industries = a.by_industry || []
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Analytics</h1><p className="text-muted text-sm">Aggregated directly from saved records. Empty datasets remain empty.</p></div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Stat label="Average score" value={a.avg_score} />
        <Stat label="Drafts prepared" value={a.outreach_drafts} />
        <Stat label="Demos generated" value={a.demos} />
        <Stat label="Pending follow-ups" value={a.followups_pending} />
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Pipeline by status">
          {statuses.length ? <ResponsiveContainer width="100%" height={270}><BarChart data={statuses} margin={{ bottom: 35 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#22304d" /><XAxis dataKey="status" angle={-25} textAnchor="end" interval={0} stroke="#8ea3c0" />
            <YAxis allowDecimals={false} stroke="#8ea3c0" /><Tooltip /><Bar dataKey="count" fill="#38bdf8" radius={[4,4,0,0]} />
          </BarChart></ResponsiveContainer> : <Empty message="No pipeline records." />}
        </Card>
        <Card title="Prospects by industry">
          {industries.length ? <ResponsiveContainer width="100%" height={270}><BarChart data={industries} layout="vertical" margin={{ left: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#22304d" /><XAxis type="number" allowDecimals={false} stroke="#8ea3c0" /><YAxis type="category" dataKey="industry" width={130} stroke="#8ea3c0" />
            <Tooltip /><Bar dataKey="count" fill="#34d399" radius={[0,4,4,0]} />
          </BarChart></ResponsiveContainer> : <Empty message="No industry data." />}
        </Card>
        <Card title="Conversion rates">
          {Object.entries(a.conversion || {}).map(([k,v]: any) => <div key={k} className="flex justify-between py-2 border-b border-line last:border-0 text-sm"><span>{k.replaceAll('_',' ')}</span><b>{v}%</b></div>)}
        </Card>
        <Card title="Market and source distribution">
          <p className="font-medium text-sm mb-1">Country</p>{(a.by_country || []).map((x: any) => <p className="text-sm py-1" key={x.country}>{x.country} <span className="text-muted">· {x.count}</span></p>)}
          <p className="font-medium text-sm mt-3 mb-1">Source</p>{(a.by_source || []).map((x: any) => <p className="text-sm py-1" key={x.source}>{x.source} <span className="text-muted">· {x.count}</span></p>)}
        </Card>
        <Card title="Opportunity score distribution">
          {Object.entries(a.score_distribution || {}).map(([k,v]: any) => <div key={k} className="flex justify-between py-2 border-b border-line last:border-0"><span>{k}</span><b>{v}</b></div>)}
        </Card>
      </div>
    </div>
  )
}
