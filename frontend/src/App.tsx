import { useState } from "react";
import Overview from "./pages/Overview";
import Discovery from "./pages/Discovery";
import Prospects from "./pages/Prospects";
import Intelligence from "./pages/Intelligence";
import Scoring from "./pages/Scoring";
import Outreach from "./pages/Outreach";
import DemoStudio from "./pages/DemoStudio";
import Proposals from "./pages/Proposals";
import FollowUps from "./pages/FollowUps";
import Partnerships from "./pages/Partnerships";
import Analytics from "./pages/Analytics";
import AgentActivity from "./pages/AgentActivity";
import Settings from "./pages/Settings";

const NAV = [
  ["overview", "Overview"],
  ["discovery", "Discovery"],
  ["prospects", "Prospects"],
  ["intelligence", "Intelligence"],
  ["scoring", "Opportunity Scoring"],
  ["outreach", "Outreach Prep"],
  ["demos", "Demo Studio"],
  ["proposals", "Proposals"],
  ["followups", "Follow-ups"],
  ["partnerships", "Partnerships"],
  ["analytics", "Analytics"],
  ["agents", "Agent Activity"],
  ["settings", "Settings"],
] as const;

type Page = (typeof NAV)[number][0];

export default function App() {
  const [page, setPage] = useState<Page>("overview");
  const [selected, setSelected] = useState("");

  return (
    <div className="min-h-screen flex">
      <aside className="w-56 shrink-0 border-r border-line bg-panel/60 p-4 hidden md:block">
        <div className="mb-6">
          <div className="font-bold text-lg tracking-tight">CLIENTHUNTER <span className="text-accent">AI</span></div>
          <div className="text-xs text-muted">Client acquisition system</div>
        </div>
        <nav className="space-y-1">
          {NAV.map(([id, label]) => (
            <button
              key={id}
              onClick={() => setPage(id)}
              className={`block w-full text-left rounded-lg px-3 py-2 text-sm ${page === id ? "bg-panel2 text-accent" : "text-slate-300 hover:bg-panel2"}`}
            >
              {label}
            </button>
          ))}
        </nav>
        {selected && (
          <div className="mt-6 border-t border-line pt-4 text-xs text-muted">
            Selected prospect: <span className="text-accent">{selected.slice(0, 8)}…</span>
            <button className="block mt-1 underline" onClick={() => setSelected("")}>clear</button>
          </div>
        )}
      </aside>
      <main className="flex-1 min-w-0 p-4 md:p-8 max-w-6xl">
        <div className="md:hidden mb-4">
          <select className="input" value={page} onChange={(e) => setPage(e.target.value as Page)}>
            {NAV.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </div>
        {page === "overview" && <Overview go={(p) => setPage(p as Page)} />}
        {page === "discovery" && <Discovery />}
        {page === "prospects" && <Prospects selected={selected} setSelected={setSelected} />}
        {page === "intelligence" && <Intelligence selected={selected} />}
        {page === "scoring" && <Scoring />}
        {page === "outreach" && <Outreach selected={selected} />}
        {page === "demos" && <DemoStudio selected={selected} />}
        {page === "proposals" && <Proposals selected={selected} />}
        {page === "followups" && <FollowUps selected={selected} />}
        {page === "partnerships" && <Partnerships />}
        {page === "analytics" && <Analytics />}
        {page === "agents" && <AgentActivity selected={selected} />}
        {page === "settings" && <Settings />}
      </main>
    </div>
  );
}
