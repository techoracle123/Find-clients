import { api } from "../api";
import { Empty, ErrorBox, Section, useAsync } from "../components/ui";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";

export default function Scoring() {
  const { data, error, loading } = useAsync(() => api.analytics());
  if (loading) return <p className="text-muted">Loading…</p>;
  if (error) return <ErrorBox error={error} />;
  const d = data as any;
  const dist = Object.entries(d.score_distribution).map(([k, v]) => ({ name: k, count: v }));
  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Opportunity Scoring</h1>
      <p className="text-muted text-sm mb-5">Scores are prioritisation estimates (0–100), never proof of willingness to pay. Weights: digital problem 25, activity 20, commercial fit 20, decision-maker access 15, service fit 10, buying signals 10.</p>
      <Section title="Score distribution">
        {dist.every((x: any) => x.count === 0) ? <Empty text="No scores yet. Score prospects from the Intelligence page." /> : (
          <div className="card" style={{ height: 260 }}>
            <ResponsiveContainer>
              <BarChart data={dist}>
                <XAxis dataKey="name" stroke="#8ea3c0" />
                <YAxis stroke="#8ea3c0" />
                <Tooltip contentStyle={{ background: "#111a2e", border: "1px solid #22314f" }} />
                <Bar dataKey="count" fill="#38bdf8" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Section>
      <Section title="Priority opportunities">
        <div className="card text-sm">
          <p>Average score: <strong>{d.avg_score}</strong> · High priority (80–100): <strong>{d.score_distribution.high}</strong> · Medium (60–79): <strong>{d.score_distribution.medium}</strong> · Low (40–59): <strong>{d.score_distribution.low}</strong> · Deprioritise (&lt;40): <strong>{d.score_distribution.deprioritise}</strong></p>
          <p className="text-muted mt-2">Open a prospect in Prospects, then run research + scoring in Intelligence. Every score stores its full breakdown and explanation.</p>
        </div>
      </Section>
    </div>
  );
}
