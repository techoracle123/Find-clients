import { useState } from "react";
import type { FormEvent } from "react";
import { api, STATUSES, statusColor } from "../api";
import { Empty, ErrorBox, useAsync } from "../components/ui";

const blank = { business_name: "", industry: "", country: "", city: "", website: "", contact_name: "", contact_email: "", contact_phone: "", opportunity_hypothesis: "" };

export default function Prospects({ selected, setSelected }: { selected: string; setSelected: (id: string) => void }) {
  const [filter, setFilter] = useState("");
  const [search, setSearch] = useState("");
  const { data, error, loading, reload } = useAsync(() => api.prospects(`?status=${filter}&search=${search}`), [filter, search]);
  const [form, setForm] = useState(blank);
  const [msg, setMsg] = useState("");

  async function create(e: FormEvent) {
    e.preventDefault();
    try {
      const r = await api.createProspect(form) as any;
      setMsg(`Created ${r.business_name}`);
      setForm(blank);
      reload();
    } catch (err: any) { setMsg(err.message); }
  }

  async function patch(id: string, body: unknown) {
    await api.updateProspect(id, body);
    reload();
  }

  const rows = (data as any[]) || [];
  return (
    <div>
      <h1 className="text-2xl font-bold mb-5">Prospects</h1>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <form onSubmit={create} className="card grid md:grid-cols-4 gap-3 mb-6">
        <div><label className="label">Business name *</label><input className="input" required value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} /></div>
        <div><label className="label">Industry</label><input className="input" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} /></div>
        <div><label className="label">Country</label><input className="input" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} /></div>
        <div><label className="label">City</label><input className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
        <div><label className="label">Website</label><input className="input" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} /></div>
        <div><label className="label">Contact name</label><input className="input" value={form.contact_name} onChange={(e) => setForm({ ...form, contact_name: e.target.value })} /></div>
        <div><label className="label">Contact email</label><input className="input" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} /></div>
        <div><label className="label">Contact phone</label><input className="input" value={form.contact_phone} onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} /></div>
        <div className="md:col-span-3"><label className="label">Opportunity hypothesis</label><input className="input" value={form.opportunity_hypothesis} onChange={(e) => setForm({ ...form, opportunity_hypothesis: e.target.value })} /></div>
        <div className="flex items-end"><button className="btn-primary">Add prospect</button></div>
      </form>
      <div className="flex gap-3 mb-4">
        <select className="input !w-56" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <input className="input !w-64" placeholder="Search name…" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      {loading ? <p className="text-muted">Loading…</p> : rows.length === 0 ? <Empty text="No prospects match. Add one above or import a CSV in Discovery." /> : (
        <div className="card overflow-x-auto">
          <table className="data">
            <thead><tr><th>Business</th><th>Industry</th><th>Market</th><th>Status</th><th>Score</th><th>Actions</th></tr></thead>
            <tbody>
              {rows.map((p: any) => (
                <tr key={p.id} className={selected === p.id ? "bg-panel2" : ""}>
                  <td><button className="text-accent" onClick={() => setSelected(p.id)}>{p.business_name}</button>{p.opted_out && <span className="badge bg-red-950 text-red-300 ml-2">opted out</span>}</td>
                  <td>{p.industry}</td>
                  <td>{p.city}{p.city && p.country ? ", " : ""}{p.country}</td>
                  <td>
                    <select className="input !w-auto !py-1" value={p.status} onChange={(e) => patch(p.id, { status: e.target.value })}>
                      {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                    </select>
                    <span className={`badge ${statusColor(p.status)} ml-2`}>{p.status}</span>
                  </td>
                  <td>{p.latest_score != null ? `${p.latest_score} (${p.latest_priority})` : "—"}</td>
                  <td className="whitespace-nowrap">
                    <button className="btn-ghost !py-1 !px-2 text-xs mr-1" onClick={() => patch(p.id, { opted_out: !p.opted_out })}>{p.opted_out ? "Un-suppress" : "Opt out"}</button>
                    <button className="btn-danger !py-1 !px-2 text-xs" onClick={async () => { await api.deleteProspect(p.id); reload(); }}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
