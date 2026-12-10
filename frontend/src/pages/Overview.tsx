import { Fragment, useEffect, useState } from 'react'
import { api } from '../api'
import type { Overview as OverviewData } from '../types'

function ScoreBadge({ band, score }: { band: string; score: number }) {
  return <span className={`badge ${band}`}>{score} · {band.replace('_', ' ')}</span>
}

export default function Overview({ refresh, onOpenProspect }: { refresh: number; onOpenProspect: (id: number) => void }) {
  const [data, setData] = useState<OverviewData | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.overview().then(setData).catch((e) => setError(String(e)))
  }, [refresh])

  if (error) return <div className="error-banner">Backend unavailable: {error}</div>
  if (!data) return <div className="muted">Loading…</div>

  const maxTrend = Math.max(1, ...data.trends.map((t) => t.c))

  return (
    <>
      <h1 className="page-title">Overview</h1>
      <p className="page-sub">All metrics come from persisted database records. Nothing is estimated or inferred.</p>

      {data.counts.prospects === 0 && (
        <div className="empty">
          <div className="big">No prospects yet</div>
          Discovery starts when you add a source — the worker checks only sources you
          authorise and never invents prospects. Go to Live Discovery to add an RSS feed
          or submit public business URLs. Results appear here automatically as real
          evidence is collected.
        </div>
      )}

      <div className="grid grid-4 mt">
        <div className="card"><h3>Total prospects</h3><div className="stat-value">{data.counts.prospects}</div></div>
        <div className="card"><h3>High potential (60+)</h3><div className="stat-value">{data.counts.high_potential}</div></div>
        <div className="card"><h3>Evidence records</h3><div className="stat-value">{data.counts.evidence}</div></div>
        <div className="card"><h3>Public contacts</h3><div className="stat-value">{data.counts.contacts}</div></div>
      </div>

      <div className="grid grid-2 mt">
        <div className="card">
          <h3>Discovery trend (last 14 days)</h3>
          {data.trends.length === 0 ? (
            <div className="muted small-text">No discoveries recorded yet.</div>
          ) : (
            <div className="bar-chart">
              {data.trends.map((t) => (
                <div key={t.day} className="bar" style={{ height: `${Math.max(6, (t.c / maxTrend) * 100)}%` }}>
                  <div className="tip">{t.day.slice(5)}: {t.c}</div>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="card">
          <h3>Score distribution</h3>
          {Object.keys(data.bands).length === 0 ? (
            <div className="muted small-text">No scores yet.</div>
          ) : (
            <div className="kv">
              {Object.entries(data.bands).map(([band, c]) => (
                <Fragment key={band}>
                  <span className="k"><span className={`badge ${band}`}>{band.replace('_', ' ')}</span></span>
                  <span>{c}</span>
                </Fragment>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-2 mt">
        <div className="card">
          <h3>Recently updated prospects</h3>
          {data.recent.length === 0 ? (
            <div className="muted small-text">Nothing yet — genuine empty state.</div>
          ) : (
            <table>
              <tbody>
                {data.recent.map((p) => (
                  <tr key={p.id} style={{ cursor: 'pointer' }} onClick={() => onOpenProspect(p.id)}>
                    <td>{p.business_name}</td>
                    <td><ScoreBadge band={p.score_band} score={p.score} /></td>
                    <td className="muted small-text">{p.updated_at.slice(0, 10)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        <div className="card">
          <h3>System status</h3>
          <div className="kv">
            <span className="k">Worker</span>
            <span>{data.worker.running
              ? <span className="badge healthy">running</span>
              : <span className="badge degraded">stopped</span>} <span className="muted small-text">{data.worker.message}</span></span>
            <span className="k">Tasks processed</span><span>{data.worker.tasks_processed} ({data.worker.errors} errors)</span>
            <span className="k">Queued tasks</span><span>{data.counts.tasks_queued}</span>
            <span className="k">Failed tasks</span><span>{data.counts.tasks_failed}</span>
            <span className="k">AI (Ollama)</span>
            <span>{data.ai.available
              ? <span className="badge verified">available</span>
              : <span className="badge unavailable">unavailable</span>} <span className="muted small-text">{data.ai.availability_message}</span></span>
          </div>
        </div>
      </div>
    </>
  )
}
