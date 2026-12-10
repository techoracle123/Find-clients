import { api } from "../api";
import { Empty, ErrorBox, Stat, useAsync } from "../components/ui";

export default function Overview({ go }: { go: (p: string) => void }) {
  const { data, error, loading } = useAsync(() => api.overview());
  if (loading) return <p className="text-muted">Loading operations…</p>;
  if (error) return <ErrorBox error={error} />;
  const d = data as any;
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Today's operations</h1>
      <p className="text-muted text-sm mb-5">Real data from the database. Nothing here is invented.</p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <Stat label="Prospects discovered" value={d.total_prospects} />
        <Stat label="Researched" value={d.researched} />
        <Stat label="Qualified" value={d.qualified} />
        <Stat label="Drafts awaiting approval" value={d.drafts_awaiting_approval} />
        <Stat label="Contacted (owner)" value={d.contacted} />
        <Stat label="Replies recorded" value={d.replies} />
        <Stat label="Proposals prepared" value={d.proposals} />
        <Stat label="Revenue recorded" value={`₦${Number(d.revenue).toLocaleString()}`} />
      </div>
      <div className="grid md:grid-cols-3 gap-4">
        <div className="card">
          <h3 className="font-semibold mb-2">Recent discoveries</h3>
          {d.recent_discoveries.length === 0 ? <Empty text="No prospects yet. Add one in Discovery." /> :
            d.recent_discoveries.map((p: any) => (
              <button key={p.id} className="block w-full text-left py-1 hover:text-accent" onClick={() => go("prospects")}>
                {p.business_name} <span className="text-muted text-xs">{p.industry} · {p.country}</span>
              </button>
            ))}
        </div>
        <div className="card">
          <h3 className="font-semibold mb-2">Priority opportunities</h3>
          {d.priority_opportunities.length === 0 ? <Empty text="No scores yet. Run scoring on a prospect." /> :
            d.priority_opportunities.map((s: any, i: number) => (
              <div key={i} className="py-1 text-sm">Score {s.total} · <span className="text-muted">{s.priority}</span></div>
            ))}
        </div>
        <div className="card">
          <h3 className="font-semibold mb-2">Upcoming follow-ups</h3>
          {d.upcoming_followups.length === 0 ? <Empty text="No follow-ups scheduled." /> :
            d.upcoming_followups.map((f: any) => (
              <div key={f.id} className="py-1 text-sm">{f.title} <span className="text-muted text-xs">{f.due_date?.slice(0, 10)}</span></div>
            ))}
        </div>
      </div>
    </div>
  );
}
