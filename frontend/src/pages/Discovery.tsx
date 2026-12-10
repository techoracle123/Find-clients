import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { ErrorBox, Section } from "../components/ui";

export default function Discovery() {
  const [form, setForm] = useState({ url: "", business_name: "", industry: "", country: "", city: "" });
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [csvMsg, setCsvMsg] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError(""); setMsg("");
    try {
      const r = await api.discoveryUrl(form) as any;
      setMsg(`Created prospect "${r.business_name}" (id ${r.prospect_id}). Research ${r.research_ok ? "succeeded" : "failed: " + r.error}. Evidence items: ${r.evidence_count}.`);
    } catch (err: any) { setError(err.message); }
    setBusy(false);
  }

  async function uploadCsv(file: File) {
    setCsvMsg("Uploading…");
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch("/api/prospects/import-csv", { method: "POST", body: fd });
    const body = await res.json();
    setCsvMsg(res.ok ? `Imported ${body.created}, skipped ${body.skipped_duplicates} duplicates. Errors: ${body.errors.join("; ") || "none"}` : `Import failed: ${JSON.stringify(body).slice(0, 200)}`);
  }

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Discovery</h1>
      <p className="text-muted text-sm mb-5">
        The Hunter verifies businesses you supply from permitted sources (directories, announcements, job posts, your own research).
        Automated search-engine scraping is intentionally not performed — paste a business URL and the system researches it for real.
      </p>
      <ErrorBox error={error} />
      {msg && <div className="card border-emerald-900 text-emerald-300 text-sm mb-4">{msg}</div>}
      <Section title="Research a business URL">
        <form onSubmit={submit} className="card grid md:grid-cols-2 gap-3">
          <div><label className="label">Business website URL *</label><input className="input" required value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} placeholder="https://example.com" /></div>
          <div><label className="label">Business name (optional — auto-detected)</label><input className="input" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} /></div>
          <div><label className="label">Industry</label><input className="input" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} placeholder="hotel, school, real estate…" /></div>
          <div><label className="label">Country</label><input className="input" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} placeholder="Nigeria" /></div>
          <div><label className="label">City</label><input className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} placeholder="Lagos" /></div>
          <div className="flex items-end"><button className="btn-primary" disabled={busy}>{busy ? "Researching…" : "Research & create prospect"}</button></div>
        </form>
      </Section>
      <Section title="CSV import">
        <div className="card">
          <p className="text-sm text-muted mb-2">Columns: business_name, industry, country, city, website, contact_email, contact_phone, notes. Duplicates are skipped automatically.</p>
          <input type="file" accept=".csv" onChange={(e) => e.target.files?.[0] && uploadCsv(e.target.files[0])} />
          {csvMsg && <p className="text-sm mt-2">{csvMsg}</p>}
          <p className="mt-3"><a className="text-accent text-sm" href="/api/prospects/export-csv">Export prospects CSV</a></p>
        </div>
      </Section>
    </div>
  );
}
