import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";

export default function Proposals({ selected }: { selected: string }) {
  const { data, error, loading, reload } = useAsync(() => api.proposals());
  const [msg, setMsg] = useState("");
  const [form, setForm] = useState({ title: "", currency: "NGN", amount: "0", timeline: "" });

  async function generate() {
    if (!selected) { setMsg("Select a prospect in Prospects first."); return; }
    const r = await api.proposalGen(selected) as any;
    setMsg(r.summary);
    reload();
  }

  async function create(e: FormEvent) {
    e.preventDefault();
    if (!selected) { setMsg("Select a prospect first."); return; }
    await api.createProposal({ prospect_id: selected, ...form, amount: Number(form.amount) });
    setMsg("Proposal created.");
    reload();
  }

  const rows = (data as any[]) || [];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Proposals</h1>
      <p className="text-muted text-sm mb-5">Estimates only — never presented as agreed prices. Export as PDF after you confirm pricing.</p>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <div className="flex gap-2 mb-6">
        <button className="btn-primary" onClick={generate}>Generate proposal draft (selected prospect)</button>
      </div>
      <form onSubmit={create} className="card grid md:grid-cols-4 gap-3 mb-6">
        <div><label className="label">Title</label><input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
        <div><label className="label">Currency</label><select className="input" value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}><option>NGN</option><option>USD</option><option>GBP</option></select></div>
        <div><label className="label">Amount (estimate)</label><input className="input" type="number" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></div>
        <div><label className="label">Timeline</label><input className="input" value={form.timeline} onChange={(e) => setForm({ ...form, timeline: e.target.value })} /></div>
        <div className="flex items-end"><button className="btn-ghost">Create manual proposal</button></div>
      </form>
      <Section title="Proposals">
        {loading ? <p className="text-muted">Loading…</p> : rows.length === 0 ? <Empty text="No proposals yet." /> : (
          <div className="space-y-3">
            {rows.map((p: any) => (
              <div key={p.id} className="card">
                <div className="flex items-center gap-2 flex-wrap">
                  <strong>{p.title}</strong>
                  <span className="badge bg-slate-800 text-slate-300">{p.currency} {Number(p.amount).toLocaleString()}</span>
                  <span className="badge bg-slate-800 text-slate-300">{p.status}</span>
                  <span className="ml-auto flex gap-1">
                    <a className="btn-ghost !py-1 !px-2 text-xs" href={`/api/proposals/${p.id}/pdf`} target="_blank" rel="noreferrer">PDF</a>
                    <select className="input !w-auto !py-1 text-xs" value={p.status} onChange={async (e) => { await api.updateProposal(p.id, { status: e.target.value }); reload(); }}>
                      {["draft", "sent", "accepted", "rejected"].map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </span>
                </div>
                <p className="text-sm mt-2"><strong>Challenge:</strong> {p.challenge}</p>
                <p className="text-sm"><strong>Solution:</strong> {p.solution}</p>
                <p className="text-sm"><strong>Scope:</strong> {p.scope}</p>
                <p className="text-sm text-muted">Assumptions: {p.assumptions}</p>
              </div>
            ))}
          </div>
        )}
      </Section>
    </div>
  );
}
