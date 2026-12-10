import { useState } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";

const AGENTS = ["hunter", "analyst", "scorer", "outreach", "demo", "proposal", "followup"];

export default function AgentActivity({ selected }: { selected: string }) {
  const { data, error, loading, reload } = useAsync(() => api.executions());
  const [health, setHealth] = useState<string>("");
  const [report, setReport] = useState("");
  const [busy, setBusy] = useState(false);

  async function checkOllama() {
    const r = await api.ollama() as any;
    setHealth(r.available ? `Ollama reachable: ${r.message}` : `Ollama unavailable: ${r.message} — CRM continues with rule-based fallbacks.`);
  }

  async function runAgent(agent: string) {
    if (!selected) { setHealth("Select a prospect in Prospects first."); return; }
    setBusy(true);
    try { await api.runAgent(agent, selected); reload(); }
    catch (e: any) { setHealth(e.message); }
    setBusy(false);
  }

  async function loadReport() {
    setReport(await api.dailyReport());
  }

  const rows = (data as any[]) || [];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Agent Activity</h1>
      <p className="text-muted text-sm mb-5">Execution history for every agent run — successes, failures and durations are logged.</p>
      <ErrorBox error={error} />
      {health && <div className="card text-sm mb-4">{health}</div>}
      <div className="flex flex-wrap gap-2 mb-6">
        {AGENTS.map((a) => (
          <button key={a} className="btn-ghost !py-1" disabled={busy} onClick={() => runAgent(a)}>{a}</button>
        ))}
        <button className="btn-primary !py-1" disabled={!!busy} onClick={checkOllama}>Check Ollama</button>
        <button className="btn-ghost !py-1" onClick={loadReport}>Daily intelligence report</button>
      </div>
      {report && <pre className="card text-xs whitespace-pre-wrap mb-6 overflow-x-auto">{report}</pre>}
      <Section title="Execution history">
        {loading ? <p className="text-muted">Loading…</p> : rows.length === 0 ? <Empty text="No agent executions yet." /> : (
          <div className="card overflow-x-auto"><table className="data">
            <thead><tr><th>Time</th><th>Agent</th><th>Prospect</th><th>Status</th><th>Duration</th><th>Error</th></tr></thead>
            <tbody>{rows.map((e: any) => (
              <tr key={e.id}><td className="text-xs">{e.started_at?.replace("T", " ").slice(0, 19)}</td><td>{e.agent_name}</td><td className="text-xs">{e.prospect_id}</td>
                <td><span className={`badge ${e.status === "completed" ? "bg-emerald-900 text-emerald-300" : e.status === "failed" ? "bg-red-950 text-red-300" : "bg-slate-800 text-slate-300"}`}>{e.status}</span></td>
                <td>{e.duration_ms != null ? `${e.duration_ms}ms` : "—"}</td><td className="text-xs text-red-300">{e.error || ""}</td></tr>
            ))}</tbody></table></div>
        )}
      </Section>
    </div>
  );
}
