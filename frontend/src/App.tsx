import { lazy, Suspense } from 'react'
import { NavLink, Route, Routes, Navigate } from 'react-router-dom'
import { Activity, BarChart3, Bot, BriefcaseBusiness, Building2, ClipboardList, Compass, FileText, Gauge, Handshake, LayoutDashboard, Mail, Radar, Settings as SettingsIcon, ShieldCheck, Sparkles, Target, Users } from 'lucide-react'
const Overview = lazy(() => import('./pages/Overview'))
const Discovery = lazy(() => import('./pages/Discovery'))
const Prospects = lazy(() => import('./pages/Prospects'))
const ProspectDetail = lazy(() => import('./pages/ProspectDetail'))
const Intelligence = lazy(() => import('./pages/Intelligence'))
const Scoring = lazy(() => import('./pages/Scoring'))
const Outreach = lazy(() => import('./pages/Outreach'))
const DemoStudio = lazy(() => import('./pages/DemoStudio'))
const Proposals = lazy(() => import('./pages/Proposals'))
const Followups = lazy(() => import('./pages/Followups'))
const Partnerships = lazy(() => import('./pages/Partnerships'))
const Analytics = lazy(() => import('./pages/Analytics'))
const AgentActivity = lazy(() => import('./pages/AgentActivity'))
const Settings = lazy(() => import('./pages/Settings'))
const AutonomousOperations = lazy(() => import('./pages/AutonomousOperations'))

const nav = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/discovery', label: 'Discovery', icon: Compass },
  { to: '/prospects', label: 'Prospects', icon: Users },
  { to: '/intelligence', label: 'Intelligence', icon: Sparkles },
  { to: '/scoring', label: 'Opportunity Scoring', icon: Target },
  { to: '/outreach', label: 'Outreach Prep', icon: Mail },
  { to: '/demos', label: 'Demo Studio', icon: Building2 },
  { to: '/proposals', label: 'Proposals', icon: FileText },
  { to: '/followups', label: 'Follow-up Tracker', icon: ClipboardList },
  { to: '/partnerships', label: 'Partnerships', icon: Handshake },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/agents', label: 'Agent Activity', icon: Bot },
  { to: '/autonomous', label: 'Autonomous Ops', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: SettingsIcon },
]

export default function App() {
  return (
    <div className="min-h-screen bg-ink text-slate-100 md:flex">
      <aside className="w-full md:w-64 md:min-h-screen md:fixed md:inset-y-0 border-b md:border-b-0 md:border-r border-line bg-[#0d1526] flex flex-col">
        <div className="px-5 py-5 border-b border-line">
          <div className="flex items-center gap-3"><div className="w-9 h-9 bg-accent/15 text-accent rounded-lg grid place-items-center"><Radar size={20}/></div>
            <div><p className="font-bold tracking-wide">CLIENTHUNTER</p><p className="text-[10px] uppercase tracking-[.2em] text-muted">AI business development</p></div></div>
        </div>
        <nav className="p-3 flex md:flex-col gap-1 overflow-x-auto md:overflow-visible">
          {nav.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex shrink-0 items-center gap-3 px-3 py-2 rounded-lg text-sm transition ${isActive ? 'bg-accent/10 text-accent' : 'text-slate-300 hover:bg-panel2 hover:text-white'}`}>
            <Icon size={17}/><span>{label}</span></NavLink>)}
        </nav>
        <div className="hidden md:block mt-auto p-4 border-t border-line text-xs text-muted"><div className="flex items-center gap-2"><Gauge size={14}/> Local-first · SQLite</div><p className="mt-1">Actual records only. No fabricated activity.</p></div>
      </aside>
      <main className="flex-1 md:ml-64 min-w-0">
        <header className="h-14 border-b border-line flex items-center justify-between px-5 md:px-8 bg-ink/90 sticky top-0 z-10">
          <p className="text-xs uppercase tracking-widest text-muted">Business development command centre</p>
          <div className="flex items-center gap-2 text-xs text-muted"><Activity size={14} className="text-emerald-400"/> Local workspace</div>
        </header>
        <div className="p-5 md:p-8 max-w-7xl mx-auto">
          <Suspense fallback={<div className="text-muted text-sm py-10">Loading workspace…</div>}>
          <Routes>
            <Route path="/" element={<Overview/>}/><Route path="/discovery" element={<Discovery/>}/><Route path="/prospects" element={<Prospects/>}/>
            <Route path="/prospects/:id" element={<ProspectDetail/>}/><Route path="/intelligence" element={<Intelligence/>}/><Route path="/scoring" element={<Scoring/>}/>
            <Route path="/outreach" element={<Outreach/>}/><Route path="/demos" element={<DemoStudio/>}/><Route path="/proposals" element={<Proposals/>}/>
            <Route path="/followups" element={<Followups/>}/><Route path="/partnerships" element={<Partnerships/>}/><Route path="/analytics" element={<Analytics/>}/>
            <Route path="/agents" element={<AgentActivity/>}/><Route path="/autonomous" element={<AutonomousOperations/>}/><Route path="/settings" element={<Settings/>}/>
            <Route path="*" element={<Navigate to="/" replace/>}/>
          </Routes>
          </Suspense>
        </div>
      </main>
    </div>
  )
}
