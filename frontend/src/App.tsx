import { useEffect, useState } from 'react'
import { api } from './api'
import Overview from './pages/Overview'
import Discovery from './pages/Discovery'
import Prospects from './pages/Prospects'
import HighPotential from './pages/HighPotential'
import Contacts from './pages/Contacts'
import Intelligence from './pages/Intelligence'
import Outreach from './pages/Outreach'
import Settings from './pages/Settings'

export type PageId =
  | 'overview' | 'discovery' | 'prospects' | 'high' | 'contacts'
  | 'intelligence' | 'outreach' | 'settings'

const NAV: Array<{ id: PageId; label: string; icon: string }> = [
  { id: 'overview', label: 'Overview', icon: '◎' },
  { id: 'discovery', label: 'Live Discovery', icon: '⟳' },
  { id: 'prospects', label: 'All Prospects', icon: '☰' },
  { id: 'high', label: 'High Potential', icon: '★' },
  { id: 'contacts', label: 'Contacts', icon: '✉' },
  { id: 'intelligence', label: 'Intelligence', icon: '◈' },
  { id: 'outreach', label: 'Outreach', icon: '➤' },
  { id: 'settings', label: 'Settings', icon: '⚙' },
]

export default function App() {
  const [page, setPage] = useState<PageId>('overview')
  const [detailId, setDetailId] = useState<number | null>(null)
  const [sseEvent, setSseEvent] = useState(0)

  // Real-time updates via SSE (single connection, event counter to trigger refreshes)
  useEffect(() => {
    const es = new EventSource('/api/events')
    const onMsg = () => setSseEvent((n) => n + 1)
    es.onmessage = onMsg
    es.onerror = () => { /* auto-reconnect handled by EventSource */ }
    return () => es.close()
  }, [])

  const openProspect = (id: number) => {
    setDetailId(id)
    setPage('prospects')
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">CLIENT<span>HUNTER</span> AI</div>
        {NAV.map((n) => (
          <button
            key={n.id}
            className={`nav-item ${page === n.id ? 'active' : ''}`}
            onClick={() => { setPage(n.id); if (n.id !== 'prospects') setDetailId(null) }}
          >
            <span>{n.icon}</span> {n.label}
          </button>
        ))}
        <div className="mt small-text muted" style={{ padding: '0 10px' }}>
          Local-first · data stays on this machine
        </div>
      </aside>
      <main className="main">
        {page === 'overview' && <Overview refresh={sseEvent} onOpenProspect={openProspect} />}
        {page === 'discovery' && <Discovery refresh={sseEvent} />}
        {page === 'prospects' && (
          <Prospects refresh={sseEvent} detailId={detailId} setDetailId={setDetailId} />
        )}
        {page === 'high' && <HighPotential refresh={sseEvent} onOpenProspect={openProspect} />}
        {page === 'contacts' && <Contacts refresh={sseEvent} />}
        {page === 'intelligence' && <Intelligence refresh={sseEvent} onOpenProspect={openProspect} />}
        {page === 'outreach' && <Outreach refresh={sseEvent} />}
        {page === 'settings' && <Settings />}
      </main>
    </div>
  )
}
