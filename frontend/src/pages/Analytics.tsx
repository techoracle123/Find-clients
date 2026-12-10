import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { Empty, ErrorBox, Stat, useAsync } from "../components/ui";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from "recharts";

const COLORS = ["#38bdf8", "#f59e0b", "#34d399", "#a78bfa", "#f87171", "#94a3b8", "#22d3ee", "#fb923c", "#4ade80", "#c084fc", "#facc15", "#60a5fa", "#f472b6", "#2dd4bf"];

export default function Analytics() {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const { data, error, loading } = useAsync(() => api.analytics());
  const [revForm, setRevForm] = useState({ prospect_id: "", amount: 0, currency: "NGN", description: "" });
  const [msg, setMsg] = useState("");

  async function addRevenue(e: FormEvent) {
    e.preventDefault();
    try { await api.createRevenue(revForm); setMsg("Revenue recorded."); } catch (err: any) { setMsg(err.message); }
  }

  if (loading) return <p className="text-muted">Loading…</p>;
  if (error) return <ErrorBox error={error} />;
  const d = data as any;
  const industries = Object.entries(d.by_industry).map(([name, count]) => ({ name, count }));
  const markets = Object.entries(d.by_market).map(([name, count]) => ({ name, count }));
  const sources = Object.entries(d.by_source).map(([name, count]) => ({ name, count }));
  const f = from || "0000-01-01";
  const t = to || "9999-12-31";

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Analytics</h1>
      <p className="text-muted text-sm mb-5">All figures come from real database records. Filters apply to revenue lines.</p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <Stat label="Discovered" value={d.total_prospects} />
        <Stat label="Researched" value={d.researched} />
        <Stat label="Qualified" value={d.qualified} />
        <Stat label="Contacted" value={d.contacted} />
        <Stat label="Replies" value={d.replies} />
        <Stat label="Proposals" value={d.proposals} />
        <Stat label="Won" value={d.won} />
        <Stat label="Lost" value={d.lost} />
      </div>
      <div className="flex gap-3 mb-6 items-end">
        <div><label className="label">From</label><input className="input" type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></div>
        <div><label className="label">To</label><input className="input" type="date" value={to} onChange={(e) => setTo(e.target.value)} /></div>
        <a className="btn-ghost" href={`/api/analytics/export-csv?from=${f}&to=${t}`}>Export CSV</a>
      </div>
      <div className="grid md:grid-cols-3 gap-4">
        <div className="card" style={{ height: 280 }}>
          <h3 className="font-semibold mb-2 text-sm">Revenue (NGN)</h3>
          <ResponsiveContainer>
            <BarChart data={d.revenue.filter((r: any) => r.earned_on >= f && r.earned_on <= t).map((r: any) => ({ name: r.earned_on?.slice(5) || "?", amount: r.amount }))}>
              <XAxis dataKey="name" stroke="#8ea3c0" fontSize={11} /><YAxis stroke="#8ea3c0" fontSize={11} />
              <Tooltip contentStyle={{ background: "#111a2e", border: "1px solid #22314f" }} />
              <Bar dataKey="amount" fill="#34d399" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card" style={{ height: 280 }}>
          <h3 className="font-semibold mb-2 text-sm">Industries</h3>
          {industries.length === 0 ? <Empty text="No data." /> : <ResponsiveContainer>
            <PieChart><Pie data={industries} dataKey="count" nameKey="name" outerRadius={80} label>
              {industries.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
            </Pie><Legend /></PieChart>
          </ResponsiveContainer>}
        </div>
        <div className="card" style={{ height: 280 }}>
          <h3 className="font-semibold mb-2 text-sm">Markets</h3>
          {markets.length === 0 ? <Empty text="No data." /> : <ResponsiveContainer>
            <BarChart data={markets}>
              <XAxis dataKey="name" stroke="#8ea3c0" fontSize={11} /><YAxis stroke="#8ea3c0" fontSize={11} />
              <Tooltip contentStyle={{ background: "#111a2e", border: "1px solid #22314f" }} />
              <Bar dataKey="count" fill="#f59e0b" />
            </BarChart>
          </ResponsiveContainer>}
        </div>
      </div>
      <div className="grid md:grid-cols-2 gap-4 mt-4">
        <div className="card">
          <h3 className="font-semibold mb-2 text-sm">Lead sources</h3>
          {sources.length === 0 ? <Empty text="No data." /> : <ul className="text-sm">{sources.map((s: any) => <li key={s.name} className="py-1">{s.name}: <strong>{s.count}</strong></li>)}</ul>}
        </div>
        <div className="card">
          <h3 className="font-semibold mb-2 text-sm">Record revenue</h3>
          {msg && <p className="text-sm text-accent mb-2">{msg}</p>}
          <form onSubmit={addRevenue} className="grid grid-cols-2 gap-2">
            <input className="input" placeholder="Prospect id" value={revForm.prospect_id} onChange={(e) => setRevForm({ ...revForm, prospect_id: e.target.value })} />
            <input className="input" type="number" placeholder="Amount" value={revForm.amount} onChange={(e) => setRevForm({ ...revForm, amount: Number(e.target.value) })} />
            <input className="input" placeholder="Description" value={revForm.description} onChange={(e) => setRevForm({ ...revForm, description: e.target.value })} />
            <button className="btn-primary">Save</button>
          </form>
          <ul className="text-sm mt-3">{d.revenue.map((r: any) => <li key={r.id} className="py-1">{r.earned_on?.slice(0, 10)} · {r.currency} {Number(r.amount).toLocaleString()} · {r.description}</li>)}</ul>
        </div>
      </div>
    </div>
  );
}
