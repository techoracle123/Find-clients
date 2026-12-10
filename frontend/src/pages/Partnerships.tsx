import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";

const TYPES = ["marketing_agency", "branding_agency", "designer", "seo_consultant", "social_media_manager", "business_consultant", "it_support", "white_label_client"];

export default function Partnerships() {
  const { data, error, loading, reload } = useAsync(() => api.partnerships());
  const [form, setForm] = useState({ name: "", type: "marketing_agency", country: "", notes: "" });
  const [msg, setMsg] = useState("");

  async function create(e: FormEvent) {
    e.preventDefault();
    await api.createPartnership(form);
    setForm({ name: "", type: "marketing_agency", country: "", notes: "" });
    setMsg("Partnership added.");
    reload();
  }

  const rows = (data as any[]) || [];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Partnerships</h1>
      <p className="text-muted text-sm mb-5">Track agency and white-label relationships that can refer development work.</p>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <form onSubmit={create} className="card grid md:grid-cols-4 gap-3 mb-6">
        <div><label className="label">Name *</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
        <div><label className="label">Type</label><select className="input" value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>{TYPES.map((t) => <option key={t}>{t}</option>)}</select></div>
        <div><label className="label">Country</label><input className="input" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} /></div>
        <div><label className="label">Notes</label><input className="input" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
        <div className="flex items-end"><button className="btn-primary">Add partnership</button></div>
      </form>
      <Section title="Pipeline">
        {loading ? <p className="text-muted">Loading…</p> : rows.length === 0 ? <Empty text="No partnerships yet." /> : (
          <div className="card overflow-x-auto"><table className="data">
            <thead><tr><th>Name</th><th>Type</th><th>Country</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>{rows.map((p: any) => (
              <tr key={p.id}><td>{p.name}</td><td>{p.type}</td><td>{p.country}</td>
                <td><select className="input !w-auto !py-1" value={p.status} onChange={async (e) => { await api.updatePartnership(p.id, { status: e.target.value }); reload(); }}>
                  {["identified", "contacted", "active", "inactive"].map((s) => <option key={s}>{s}</option>)}</select></td>
                <td><button className="btn-danger !py-1 !px-2 text-xs" onClick={async () => { await api.deletePartnership(p.id); reload(); }}>Delete</button></td></tr>
            ))}</tbody></table></div>
        )}
      </Section>
    </div>
  );
}
