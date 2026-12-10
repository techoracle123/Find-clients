import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";

export default function FollowUps({ selected }: { selected: string }) {
  const { data, error, loading, reload } = useAsync(() => api.followups());
  const [form, setForm] = useState({ title: "", due_date: "", notes: "" });
  const [msg, setMsg] = useState("");

  async function create(e: FormEvent) {
    e.preventDefault();
    if (!selected) { setMsg("Select a prospect in Prospects first."); return; }
    await api.createFollowup({ prospect_id: selected, title: form.title, due_date: form.due_date || null, notes: form.notes });
    setForm({ title: "", due_date: "", notes: "" });
    reload();
  }

  const rows = (data as any[]) || [];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Follow-up Tracker</h1>
      <p className="text-muted text-sm mb-5">Nothing is ever sent automatically. Follow-ups are tasks for you, with context-aware recommendations from the Follow-up Agent.</p>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <form onSubmit={create} className="card grid md:grid-cols-4 gap-3 mb-6">
        <div><label className="label">Task *</label><input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
        <div><label className="label">Due date</label><input className="input" type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></div>
        <div className="md:col-span-2"><label className="label">Notes</label><input className="input" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
        <div className="flex items-end"><button className="btn-primary">Schedule follow-up</button></div>
      </form>
      <Section title="Follow-ups">
        {loading ? <p className="text-muted">Loading…</p> : rows.length === 0 ? <Empty text="No follow-ups scheduled." /> : (
          <div className="card overflow-x-auto"><table className="data">
            <thead><tr><th>Task</th><th>Due</th><th>Status</th><th>Notes</th><th>Actions</th></tr></thead>
            <tbody>{rows.map((f: any) => (
              <tr key={f.id}><td>{f.title}</td><td>{f.due_date?.slice(0, 10) || "—"}</td>
                <td><select className="input !w-auto !py-1" value={f.status} onChange={async (e) => { await api.updateFollowup(f.id, { status: e.target.value }); reload(); }}>
                  {["pending", "done", "cancelled"].map((s) => <option key={s}>{s}</option>)}</select></td>
                <td className="text-sm">{f.notes}</td>
                <td><button className="btn-danger !py-1 !px-2 text-xs" onClick={async () => { await api.deleteFollowup(f.id); reload(); }}>Delete</button></td></tr>
            ))}</tbody></table></div>
        )}
      </Section>
    </div>
  );
}
