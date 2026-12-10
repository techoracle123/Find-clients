import { Fragment, useEffect, useState } from 'react'
import { api } from '../api'
import type { Prospect, ProspectDetail } from '../types'

function ScoreBadge({ band, score }: { band: string; score: number }) {
  return <span className={`badge ${band}`}>{score} · {band.replace('_', ' ')}</span>
}

export default function Prospects({
  refresh, detailId, setDetailId,
}: { refresh: number; detailId: number | null; setDetailId: (id: number | null) => void }) {
  const [items, setItems] = useState<Prospect[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [band, setBand] = useState('')
  const [sort, setSort] = useState('score')
  const [order, setOrder] = useState('desc')
  const [detail, setDetail] = useState<ProspectDetail | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [showImport, setShowImport] = useState(false)
  const [importText, setImportText] = useState('')
  const [showAdd, setShowAdd] = useState(false)
  const [addName, setAddName] = useState('')
  const [researchUrl, setResearchUrl] = useState('')
  const size = 25

  const load = () => {
    api.prospects({ q, status, band, sort, order, page, size })
      .then((r) => { setItems(r.items); setTotal(r.total) })
      .catch((e) => setError(String(e)))
  }
  useEffect(load, [refresh, q, status, band, sort, order, page])

  useEffect(() => {
    if (detailId == null) { setDetail(null); return }
    api.prospect(detailId).then(setDetail).catch((e) => setError(String(e)))
  }, [detailId, refresh])

  const act = async (label: string, fn: () => Promise<unknown>) => {
    setError(''); setMsg('')
    try { await fn(); setMsg(label); load(); if (detailId) api.prospect(detailId).then(setDetail).catch(() => {}) }
    catch (e) { setError(String(e)) }
  }

  const parseCsv = (text: string): Array<Record<string, string>> => {
    const lines = text.trim().split(/\r?\n/).filter(Boolean)
    if (lines.length === 0) return []
    const headers = lines[0].split(',').map((h) => h.trim().toLowerCase())
    return lines.slice(1).map((line) => {
      const cells = line.split(',')
      const row: Record<string, string> = {}
      headers.forEach((h, i) => { row[h] = (cells[i] ?? '').trim() })
      return row
    })
  }

  const totalPages = Math.max(1, Math.ceil(total / size))

  return (
    <>
      <h1 className="page-title">{detail ? 'Prospect detail' : 'All Prospects'}</h1>
      {error && <div className="error-banner">{error}</div>}
      {msg && <div className="info-banner">{msg}</div>}

      {detail ? (
        <ProspectDetailView
          detail={detail}
          onBack={() => setDetailId(null)}
          act={act}
          researchUrl={researchUrl}
          setResearchUrl={setResearchUrl}
        />
      ) : (
        <>
          <div className="row">
            <input placeholder="Search name, description, industry, location…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} style={{ maxWidth: 300 }} />
            <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }} style={{ maxWidth: 150 }}>
              <option value="">Any status</option>
              <option value="new">new</option>
              <option value="imported">imported</option>
              <option value="contacted">contacted</option>
              <option value="qualified">qualified</option>
            </select>
            <select value={band} onChange={(e) => { setBand(e.target.value); setPage(1) }} style={{ maxWidth: 150 }}>
              <option value="">Any score band</option>
              <option value="hot">hot</option>
              <option value="high">high</option>
              <option value="medium">medium</option>
              <option value="low">low</option>
              <option value="very_low">very low</option>
            </select>
            <select value={sort} onChange={(e) => setSort(e.target.value)} style={{ maxWidth: 140 }}>
              <option value="score">Sort: score</option>
              <option value="name">Sort: name</option>
              <option value="updated">Sort: updated</option>
              <option value="created">Sort: created</option>
            </select>
            <button className="small secondary" onClick={() => setOrder(order === 'desc' ? 'asc' : 'desc')}>{order === 'desc' ? '▼' : '▲'}</button>
            <span className="spacer" />
            <a className="btn" href="/api/prospects/export/csv" download>Export CSV</a>
            <button className="secondary" onClick={() => setShowImport(true)}>Import CSV</button>
            <button onClick={() => setShowAdd(true)}>+ Add prospect</button>
          </div>

          {items.length === 0 ? (
            <div className="empty mt">
              <div className="big">No prospects match</div>
              Adjust filters, import a CSV, or let discovery collect real evidence first.
            </div>
          ) : (
            <div className="card mt">
              <table>
                <thead>
                  <tr><th>Business</th><th>Score</th><th>Location</th><th>Contact</th><th>Status</th><th>Updated</th><th /></tr>
                </thead>
                <tbody>
                  {items.map((p) => (
                    <tr key={p.id} style={{ cursor: 'pointer' }} onClick={() => setDetailId(p.id)}>
                      <td>
                        <strong>{p.business_name}</strong>
                        <div className="muted small-text">{p.industry || p.description.slice(0, 70)}</div>
                      </td>
                      <td><ScoreBadge band={p.score_band} score={p.score} /></td>
                      <td>{p.location || p.city || '—'}</td>
                      <td className="small-text">
                        {p.public_email && <div>✉ {p.public_email}</div>}
                        {p.public_phone && <div>☎ {p.public_phone}</div>}
                        {!p.public_email && !p.public_phone && <span className="muted">none observed</span>}
                      </td>
                      <td><span className="badge medium">{p.status}</span></td>
                      <td className="muted small-text">{p.updated_at.slice(0, 10)}</td>
                      <td>
                        <button className="small danger" onClick={(e) => {
                          e.stopPropagation()
                          if (confirm(`Delete ${p.business_name}?`)) act('Deleted', () => api.deleteProspect(p.id))
                        }}>Delete</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="row end mt">
                <span className="muted small-text">{total} prospect(s) · page {page}/{totalPages}</span>
                <button className="small secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</button>
                <button className="small secondary" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>Next</button>
              </div>
            </div>
          )}
        </>
      )}

      {showAdd && (
        <div className="modal-backdrop" onClick={() => setShowAdd(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2>Add prospect manually</h2>
            <label>Business name</label>
            <input value={addName} onChange={(e) => setAddName(e.target.value)} />
            <div className="row end mt">
              <button className="secondary" onClick={() => setShowAdd(false)}>Cancel</button>
              <button disabled={!addName.trim()} onClick={async () => {
                await act('Prospect created', () => api.createProspect({ business_name: addName.trim() }))
                setShowAdd(false); setAddName('')
              }}>Create</button>
            </div>
          </div>
        </div>
      )}

      {showImport && (
        <div className="modal-backdrop" onClick={() => setShowImport(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2>Import CSV</h2>
            <div className="muted small-text">
              Paste CSV with a header row. Supported columns: business_name (required), description,
              industry, location, country, city, region, official_site, public_email, public_phone.
              Existing businesses merge without losing evidence.
            </div>
            <label>CSV data</label>
            <textarea rows={8} value={importText} onChange={(e) => setImportText(e.target.value)}
              placeholder={'business_name,description,city\nAcme Ltd,Catering,Kano'} />
            <div className="row end mt">
              <button className="secondary" onClick={() => setShowImport(false)}>Cancel</button>
              <button disabled={!importText.trim()} onClick={async () => {
                const rows = parseCsv(importText)
                await act(`Imported: ${JSON.stringify(rows.length)} row(s) parsed`, () => api.importRows(rows))
                setShowImport(false); setImportText('')
              }}>Import</button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}

function ProspectDetailView({
  detail, onBack, act, researchUrl, setResearchUrl,
}: {
  detail: ProspectDetail
  onBack: () => void
  act: (label: string, fn: () => Promise<unknown>) => Promise<void>
  researchUrl: string
  setResearchUrl: (v: string) => void
}) {
  const p = detail.prospect
  return (
    <>
      <div className="row">
        <button className="secondary" onClick={onBack}>← Back to list</button>
        <span className="spacer" />
        <button className="secondary" onClick={() => act('Rescored', () => api.rescoreProspect(p.id))}>Re-score</button>
        <button className="secondary" onClick={() => act('AI analysis queued', () => api.analyze(p.id))}>Queue AI analysis</button>
      </div>

      <div className="card mt">
        <div className="row">
          <div className={`score-ring ${p.score_band}`}>{p.score}</div>
          <div>
            <h2 style={{ margin: 0, fontSize: 18 }}>{p.business_name}</h2>
            <div className="muted small-text">{p.industry || 'Industry not observed'} · {p.location || 'Location not observed'}</div>
          </div>
          <span className="spacer" />
          <span className="badge medium">{p.status}</span>
        </div>
        {p.description && <p className="mt">{p.description}</p>}
        <div className="kv mt">
          <span className="k">Official site</span>
          <span>{p.official_site ? <a href={p.official_site} target="_blank" rel="noreferrer">{p.official_site}</a> : <span className="muted">not observed</span>}</span>
          <span className="k">Public email</span><span>{p.public_email || <span className="muted">not observed</span>}</span>
          <span className="k">Public phone</span><span>{p.public_phone || <span className="muted">not observed</span>}</span>
          <span className="k">Profiles</span>
          <span>
            {(() => {
              try {
                const profs = JSON.parse(p.official_profiles || '{}') as Record<string, string>
                const keys = Object.keys(profs)
                return keys.length ? keys.map((k) => <Fragment key={k}><a href={profs[k]} target="_blank" rel="noreferrer">{k}</a> </Fragment>) : <span className="muted">none observed</span>
              } catch { return <span className="muted">none observed</span> }
            })()}
          </span>
        </div>
        {detail.recommended_services.length > 0 && (
          <div className="mt">
            <strong className="small-text">Recommended services</strong>
            <div className="row mt">{detail.recommended_services.map((s) => <span key={s} className="badge high">{s}</span>)}</div>
          </div>
        )}
        <div className="row mt">
          <input placeholder="https://another-public-page-of-this-business" value={researchUrl} onChange={(e) => setResearchUrl(e.target.value)} style={{ maxWidth: 380 }} />
          <button disabled={!researchUrl.trim()} onClick={async () => {
            await act('Research queued', () => api.researchProspect(p.id, researchUrl.trim()))
            setResearchUrl('')
          }}>Research additional source</button>
        </div>
      </div>

      <div className="grid grid-2 mt">
        <div className="card">
          <h3>Score factors (explainable)</h3>
          {detail.score_factors.length === 0 ? (
            <div className="muted small-text">Not scored yet.</div>
          ) : (
            <table>
              <thead><tr><th>Factor</th><th>Points</th><th>Explanation</th></tr></thead>
              <tbody>
                {detail.score_factors.map((f) => (
                  <tr key={f.id}>
                    <td>{f.factor.replace(/_/g, ' ')}</td>
                    <td><strong>{f.points}</strong>/{f.weight_max}</td>
                    <td className="small-text muted">{f.explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="muted small-text mt">A score is prioritisation, not a prediction of a sale.</div>
        </div>
        <div className="card">
          <h3>Field verification (provenance)</h3>
          {detail.provenance.length === 0 ? (
            <div className="muted small-text">No provenance records.</div>
          ) : (
            <table>
              <thead><tr><th>Field</th><th>Value</th><th>Status</th></tr></thead>
              <tbody>
                {detail.provenance.slice(0, 15).map((v) => (
                  <tr key={v.id}>
                    <td>{v.field_name}</td>
                    <td className="small-text">{v.value || <span className="muted">—</span>}</td>
                    <td>
                      <span className={`badge ${v.status}`}>{v.status}</span>
                      {v.source_url && <div className="muted" style={{ fontSize: 10 }}><a href={v.source_url} target="_blank" rel="noreferrer">{new URL(v.source_url).hostname}</a></div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <div className="grid grid-2 mt">
        <div className="card">
          <h3>Evidence & sources</h3>
          {detail.evidence.length === 0 ? (
            <div className="muted small-text">No evidence recorded.</div>
          ) : (
            detail.evidence.map((e) => (
              <div className="timeline-item" key={e.id}>
                <div className="t-title"><a href={e.source_url} target="_blank" rel="noreferrer">{e.title || e.source_url}</a></div>
                <div className="t-meta">{e.source_type} · HTTP {e.http_status ?? '—'} · {e.fetched_at.slice(0, 16).replace('T', ' ')}</div>
                {e.snippet && <div className="small-text">{e.snippet}</div>}
              </div>
            ))
          )}
        </div>
        <div className="card">
          <h3>Research & outreach history</h3>
          {detail.ai_analyses.map((a) => (
            <div className="timeline-item" key={a.id}>
              <div className="t-title">AI analysis · {a.status}</div>
              <div className="t-meta">{a.model} · {a.created_at.slice(0, 16).replace('T', ' ')}</div>
              {a.error && <div className="small-text" style={{ color: 'var(--red)' }}>{a.error}</div>}
            </div>
          ))}
          {detail.history.length === 0 && detail.ai_analyses.length === 0 && (
            <div className="muted small-text">No history yet.</div>
          )}
          {detail.history.map((m) => (
            <div className="timeline-item" key={m.id}>
              <div className="t-title">{m.subject} · {m.status}</div>
              <div className="t-meta">delivery: {m.delivery_status}{m.sent_at ? ` · sent ${m.sent_at.slice(0, 16)}` : ''}</div>
            </div>
          ))}
        </div>
      </div>
    </>
  )
}
