import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox } from '../components/ui'

export default function DemoStudio() {
  const [demos, setDemos] = useState<any[]>([])
  const [err, setErr] = useState('')
  const load = () => api.demos().then(setDemos).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Demo Studio</h1>
        <p className="text-muted text-sm">Real generated projects (original concepts, labelled demos). Build one from a prospect profile. Public deployment needs your approval + static hosting.</p></div>
      <Card title="Generated demonstrations">
        {demos.length === 0 ? <Empty message="No demos yet. Open a prospect and click 'Build demo'." /> :
          demos.map((d: any) => (
            <div key={d.id} className="flex justify-between items-center py-3 border-b border-line last:border-0">
              <div><p className="font-medium">{d.title}</p>
                <p className="text-xs text-muted">Prospect #{d.prospect_id} · {d.demo_type} · {d.path}</p></div>
              <div className="flex items-center gap-2">
                <Badge>{d.status}</Badge>
                <a className="text-accent text-sm" href={d.preview} target="_blank" rel="noreferrer">Preview →</a>
                <button className="text-xs border border-line px-2 py-1 rounded" onClick={async () => { await api.updateDemo(d.id, 'approved'); load() }}>Approve</button>
              </div>
            </div>
          ))}
      </Card>
    </div>
  )
}
