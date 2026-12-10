import { useState } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";

export default function Intelligence({ selected }: { selected: string }) {
  const { data, error, loading, reload } = useAsync(() => (selected ? api.detail(selected) : Promise.resolve(null)), [selected]);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");

  async function run(label: string, fn: () => Promise<unknown>) {
    setBusy(label); setMsg("");
    try { const r = await fn() as any; setMsg(r.summary || "Done."); reload(); }
    catch (e: any) { setMsg(e.message); }
    setBusy("");
  }

  if (!selected) return <div><h1 className="text-2xl font-bold mb-5">Intelligence</h1><Empty text="Select a prospect in the Prospects page first." /></div>;
  if (loading) return <p className="text-muted">Loading intelligence…</p>;
  if (error) return <ErrorBox error={error} />;
  const d = data as any;
  const report = d.reports[d.reports.length - 1];
  const score = d.scores[d.scores.length - 1];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Intelligence — {d.prospect.business_name}</h1>
      <p className="text-muted text-sm mb-5">Verified facts are separated from hypotheses. Evidence is recorded with source URLs.</p>
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <div className="flex flex-wrap gap-2 mb-6">
        <button className="btn-primary" disabled={!!busy} onClick={() => run("research", () => api.research(selected))}>{busy === "research" ? "Researching…" : "Run research (Analyst)"}</button>
        <button className="btn-ghost" disabled={!!busy} onClick={() => run("score", () => api.score(selected))}>Score opportunity</button>
        <button className="btn-ghost" disabled={!!busy} onClick={() => run("pipeline", () => api.pipeline(selected))}>Run full pipeline</button>
        <button className="btn-ghost" disabled={!!busy} onClick={() => run("followup", () => api.followupAgent(selected))}>Follow-up recommendation</button>
      </div>
      <Section title="Research report">
        {!report ? <Empty text="No report yet. Run research." /> : (
          <div className="card space-y-3 text-sm">
            <p><strong>Summary:</strong> {report.summary}</p>
            <p><strong>Business:</strong> {report.business_description}</p>
            <p><strong>Digital infrastructure:</strong> {report.digital_infrastructure}</p>
            <p><strong>Recommended service:</strong> {report.recommended_service}</p>
            <p><strong>Decision-maker role:</strong> {report.decision_maker_role}</p>
            <p><strong>Approach:</strong> {report.approach_strategy}</p>
            <div><strong>Weaknesses:</strong><ul className="list-disc ml-5">{report.weaknesses.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul></div>
          </div>
        )}
      </Section>
      <Section title="Evidence">
        {d.evidence.length === 0 ? <Empty text="No evidence recorded." /> : (
          <div className="card overflow-x-auto"><table className="data">
            <thead><tr><th>Category</th><th>Finding</th><th>Confidence</th><th>Source</th><th>Recommendation</th></tr></thead>
            <tbody>{d.evidence.map((e: any) => (
              <tr key={e.id}><td>{e.category}</td><td>{e.finding}</td>
                <td><span className={`badge ${e.confidence === "verified" ? "bg-emerald-900 text-emerald-300" : e.confidence === "inferred" ? "bg-amber-900 text-amber-300" : "bg-slate-800 text-slate-300"}`}>{e.confidence}</span></td>
                <td className="text-xs">{e.source_url}</td><td>{e.recommendation}</td></tr>
            ))}</tbody></table></div>
        )}
      </Section>
      <Section title="Opportunity score">
        {!score ? <Empty text="Not scored yet." /> : (
          <div className="card text-sm">
            <p className="text-2xl font-bold">{score.total}/100 · {score.priority}</p>
            <ul className="list-disc ml-5 mt-2">{Object.entries(score.breakdown).map(([k, v]) => <li key={k}>{k}: {String(v)}</li>)}</ul>
            <p className="mt-2 text-muted">{score.explanation}</p>
          </div>
        )}
      </Section>
    </div>
  );
}
