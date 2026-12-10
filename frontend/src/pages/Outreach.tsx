import { useState } from "react";
import { api } from "../api";
import { CopyBtn, Empty, ErrorBox, Section, useAsync } from "../components/ui";

const CHANNELS = ["email", "linkedin", "whatsapp", "instagram", "followup", "video_script", "audit"];
const STYLES = ["professional", "friendly", "direct", "consultative", "partnership"];

export default function Outreach({ selected }: { selected: string }) {
  const { data, error, loading, reload } = useAsync(() => api.outreach());
  const [channels, setChannels] = useState<string[]>(["email"]);
  const [styles, setStyles] = useState<string[]>(["professional"]);
  const [msg, setMsg] = useState("");
  const [editing, setEditing] = useState<any>(null);

  function toggle(list: string[], set: (v: string[]) => void, v: string) {
    set(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  }

  async function generate() {
    if (!selected) { setMsg("Select a prospect in Prospects first."); return; }
    const r = await api.outreachGen(selected, { channels, styles }) as any;
    setMsg(r.summary);
    reload();
  }

  async function saveDraft() {
    await api.updateOutreach(editing.id, { subject: editing.subject, body: editing.body, status: editing.status });
    setEditing(null);
    reload();
  }

  const drafts = ((data as any[]) || []).filter((d) => !selected || d.prospect_id === selected);
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Outreach Preparation</h1>
      <p className="text-muted text-sm mb-5">Drafts only — CLIENTHUNTER never sends messages. You review, copy and send personally. Opted-out prospects are suppressed.</p>
      <ErrorBox error={error} />
      {msg && <div className="card text-sm mb-4">{msg}</div>}
      <Section title="Generate drafts for selected prospect">
        <div className="card space-y-3">
          <div className="flex flex-wrap gap-2">{CHANNELS.map((c) => (
            <button key={c} className={`btn ${channels.includes(c) ? "btn-primary" : "btn-ghost"} !py-1`} onClick={() => toggle(channels, setChannels, c)}>{c}</button>
          ))}</div>
          <div className="flex flex-wrap gap-2">{STYLES.map((s) => (
            <button key={s} className={`btn ${styles.includes(s) ? "btn-primary" : "btn-ghost"} !py-1`} onClick={() => toggle(styles, setStyles, s)}>{s}</button>
          ))}</div>
          <button className="btn-primary" onClick={generate}>Generate drafts</button>
        </div>
      </Section>
      <Section title="Drafts">
        {loading ? <p className="text-muted">Loading…</p> : drafts.length === 0 ? <Empty text="No drafts yet." /> : (
          <div className="space-y-3">
            {drafts.map((d: any) => (
              <div key={d.id} className="card">
                <div className="flex items-center gap-2 mb-2 flex-wrap">
                  <span className="badge bg-sky-900 text-sky-300">{d.channel}</span>
                  <span className="badge bg-slate-800 text-slate-300">{d.style}</span>
                  <span className="badge bg-slate-800 text-slate-300">{d.status}</span>
                  <span className="text-xs text-muted">{d.subject}</span>
                  <span className="ml-auto flex gap-1">
                    <CopyBtn text={`${d.subject ? d.subject + "\n\n" : ""}${d.body}`} />
                    <button className="btn-ghost !py-1 !px-2 text-xs" onClick={() => setEditing({ ...d })}>Edit</button>
                    <button className="btn-ghost !py-1 !px-2 text-xs" onClick={async () => { await api.updateOutreach(d.id, { status: "approved" }); reload(); }}>Approve</button>
                    <button className="btn-ghost !py-1 !px-2 text-xs" onClick={async () => { await api.updateOutreach(d.id, { status: "sent_by_owner" }); reload(); }}>Mark sent by me</button>
                    <button className="btn-danger !py-1 !px-2 text-xs" onClick={async () => { await api.deleteOutreach(d.id); reload(); }}>Delete</button>
                  </span>
                </div>
                {editing?.id === d.id ? (
                  <div className="space-y-2">
                    <input className="input" value={editing.subject} onChange={(e) => setEditing({ ...editing, subject: e.target.value })} />
                    <textarea className="input" rows={6} value={editing.body} onChange={(e) => setEditing({ ...editing, body: e.target.value })} />
                    <button className="btn-primary !py-1" onClick={saveDraft}>Save</button>
                  </div>
                ) : <pre className="whitespace-pre-wrap text-sm">{d.body}</pre>}
              </div>
            ))}
          </div>
        )}
      </Section>
    </div>
  );
}
