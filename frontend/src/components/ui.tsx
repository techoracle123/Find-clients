import { useEffect, useState } from "react";
import type { ReactNode } from "react";

export function Stat({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="card">
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="text-3xl font-bold mt-1">{value}</div>
      {sub && <div className="text-xs text-muted mt-1">{sub}</div>}
    </div>
  );
}

export function Empty({ text }: { text: string }) {
  return <div className="card text-center text-muted py-10">{text}</div>;
}

export function ErrorBox({ error }: { error: string }) {
  if (!error) return null;
  return <div className="card border-red-900 text-red-300 text-sm mb-4">{error}</div>;
}

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const reload = () => {
    setLoading(true);
    fn().then(setData).catch((e) => setError(String(e.message || e))).finally(() => setLoading(false));
  };
  useEffect(reload, deps);
  return { data, error, loading, reload };
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mb-6">
      <h2 className="text-lg font-semibold mb-3">{title}</h2>
      {children}
    </div>
  );
}

export function CopyBtn({ text }: { text: string }) {
  const [ok, setOk] = useState(false);
  return (
    <button className="btn-ghost !py-1 !px-2 text-xs" onClick={() => { navigator.clipboard.writeText(text); setOk(true); setTimeout(() => setOk(false), 1500); }}>
      {ok ? "Copied" : "Copy"}
    </button>
  );
}
