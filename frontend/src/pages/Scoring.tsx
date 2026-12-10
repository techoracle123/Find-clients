import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, ScoreBar } from '../components/ui'

export default function Scoring() {
  const [scores, setScores] = useState<any[]>([])
  const [err, setErr] = useState('')
  useEffect(() => { api.scores().then(setScores).catch((e) => setErr(e.message)) }, [])
  if (err) return <ErrorBox message={err} />
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Opportunity Scoring</h1>
        <p className="text-muted text-sm">0–100 prioritisation estimate — not proof of willingness to pay. 80+ high · 60–79 investigate · 40–59 lower · &lt;40 deprioritise.</p></div>
      <Card title="Scored opportunities">
        {scores.length === 0 ? <Empty message="No scores yet. Score a researched prospect." /> :
          scores.map((s: any) => (
            <div key={s.id} className="border border-line rounded p-3 mb-2">
              <div className="flex justify-between items-center">
                <span className="font-medium">Prospect #{s.prospect_id}</span>
                <span className="flex items-center gap-2"><ScoreBar score={s.total} /><Badge tone={s.priority === 'high' ? 'green' : s.priority === 'medium' ? 'sky' : 'amber'}>{s.priority}</Badge></span>
              </div>
              <div className="grid grid-cols-3 md:grid-cols-6 gap-2 text-xs mt-2">
                {Object.entries(s.breakdown || {}).map(([k, v]: any) => (
                  <div key={k} className="bg-ink rounded p-2"><p className="text-muted capitalize">{k.replace('_', ' ')}</p><b>{v}</b></div>
                ))}
              </div>
              <p className="text-xs text-muted mt-2">{s.explanation}</p>
            </div>
          ))}
      </Card>
    </div>
  )
}
