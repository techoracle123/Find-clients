import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { ErrorBox, Section } from "../components/ui";

export default function Settings() {
  const [health, setHealth] = useState<any>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [ollama, setOllama] = useState("");
  const [msg, setMsg] = useState("");
  const [error] = useState("");
  const [backups, setBackups] = useState<string[]>([]);

  useEffect(() => {
    api.settings().then((r: any) => { setValues(r.values); setOllama(r.ollama_url); });
    api.health().then(setHealth);
    api.backups().then((r: any) => setBackups(r));
  }, []);

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      await api.saveSettings(values);
      await api.settings().then((r: any) => setOllama(r.ollama_url));
      setMsg("Settings saved.");
    } catch (err: any) { setMsg(err.message); }
  }

  async function saveOllama(e: FormEvent) {
    e.preventDefault();
    await api.saveSettings({ ...values, ollama_url: ollama });
    setMsg("Ollama URL saved.");
  }

  async function doBackup() {
    const r = await api.backup() as any;
    setMsg(`Backup created: ${r.backup} (${Math.round(r.size_bytes / 1024)} KB)`);
    api.backups().then((x: any) => setBackups(x));
  }

  async function doRestore(file: string) {
    if (!confirm(`Restore ${file}? This OVERWRITES the current database. A pre-restore backup is taken automatically.`)) return;
    const r = await api.restore(file) as any;
    setMsg(`Restored from ${r.restored_from}. Restart the backend if data looks stale.`);
    api.backups().then((x: any) => setBackups(x));
  }

  const fields = [
    ["target_industries", "Target industries (comma separated)"],
    ["target_countries", "Target countries (comma separated)"],
    ["preferred_services", "Preferred services (comma separated)"],
    ["revenue_objective_ngn", "Monthly revenue objective (NGN)"],
    ["default_currency", "Default currency"],
    ["ai_model", "AI model (Ollama)"],
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Settings & Health</h1>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <Section title="System health">
        <div className="card grid md:grid-cols-2 gap-2 text-sm">
          <div>Backend: {health ? <span className="text-emerald-300">healthy</span> : <span className="text-red-300">offline</span>}</div>
          <div>Database: {health?.database ? <span className="text-emerald-300">connected</span> : <span className="text-red-300">error</span>}</div>
          <div>Ollama: {health?.ollama ? <span className="text-emerald-300">reachable</span> : <span className="text-amber-300">unavailable (rule-based fallback active)</span>}</div>
          <div>Model: {health?.model || "n/a"}</div>
        </div>
      </Section>
      <Section title="AI connection">
        <form onSubmit={saveOllama} className="card flex gap-3 items-end">
          <div className="flex-1"><label className="label">Ollama URL</label><input className="input" value={ollama} onChange={(e) => setOllama(e.target.value)} placeholder="http://localhost:11434" /></div>
          <button className="btn-primary">Save</button>
        </form>
      </Section>
      <Section title="Preferences">
        <form onSubmit={save} className="card grid md:grid-cols-2 gap-3">
          {fields.map(([k, label]) => (
            <div key={k}><label className="label">{label}</label>
              <input className="input" value={values[k] || ""} onChange={(e) => setValues({ ...values, [k]: e.target.value })} /></div>
          ))}
          <div className="md:col-span-2"><button className="btn-primary">Save settings</button></div>
        </form>
      </Section>
      <Section title="Backup & restore">
        <div className="card">
          <button className="btn-primary mb-3" onClick={doBackup}>Create backup now</button>
          <p className="text-sm text-amber-300 mb-3">Restore overwrites the live database. A safety backup is taken automatically before restoring.</p>
          {backups.length === 0 ? <p className="text-muted text-sm">No backups yet.</p> : (
            <ul className="space-y-1">{backups.map((b) => (
              <li key={b} className="flex items-center gap-3 text-sm">
                <span>{b}</span>
                <button className="btn-danger !py-1 !px-2 text-xs" onClick={() => doRestore(b)}>Restore</button>
              </li>
            ))}</ul>
          )}
        </div>
      </Section>
    </div>
  );
}
