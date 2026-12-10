import { useState } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";

export default function DemoStudio({ selected }: { selected: string }) {
  const { data, error, loading, reload } = useAsync(() => api.demos());
  const [msg, setMsg] = useState("");

  async function generate() {
    if (!selected) { setMsg("Select a prospect in Prospects first."); return; }
    const r = await api.demoGen(selected, {}) as any;
    setMsg(r.summary);
    reload();
  }

  const demos = (data as any[]) || [];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Demo Studio</h1>
      <p className="text-muted text-sm mb-5">Generates real, original website concepts with clearly labelled sample data. Every demo is marked as an independent concept — never an impersonation. Public deployment always requires your approval.</p>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <button className="btn-primary mb-6" onClick={generate}>Generate demo for selected prospect</button>
      <Section title="Generated demos">
        {loading ? <p className="text-muted">Loading…</p> : demos.length === 0 ? <Empty text="No demos yet." /> : (
          <div className="space-y-3">
            {demos.map((d: any) => (
              <div key={d.id} className="card">
                <div className="flex items-center gap-2 flex-wrap">
                  <strong>{d.title}</strong>
                  <span className="badge bg-slate-800 text-slate-300">{d.demo_type}</span>
                  <span className="badge bg-slate-800 text-slate-300">{d.status}</span>
                  <span className="ml-auto flex gap-1">
                    <a className="btn-ghost !py-1 !px-2 text-xs" href={`/api/demos/${d.id}/preview`} target="_blank" rel="noreferrer">Preview</a>
                    <button className="btn-ghost !py-1 !px-2 text-xs" onClick={async () => { await api.updateDemo(d.id, { status: "approved" }); reload(); }}>Approve</button>
                  </span>
                </div>
                <p className="text-xs text-muted mt-1">{d.path}</p>
                <p className="text-sm mt-1">{d.notes}</p>
              </div>
            ))}
          </div>
        )}
      </Section>
    </div>
  );
}
