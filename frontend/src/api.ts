const BASE = "";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text.slice(0, 300)}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req("/api/health"),
  overview: () => req("/api/dashboard/overview"),
  analytics: () => req("/api/analytics"),
  dailyReport: () => fetch("/api/daily-report").then((r) => r.text()),
  prospects: (q = "") => req(`/api/prospects${q}`),
  createProspect: (body: unknown) => req("/api/prospects", { method: "POST", body: JSON.stringify(body) }),
  updateProspect: (id: string, body: unknown) => req(`/api/prospects/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteProspect: (id: string) => req(`/api/prospects/${id}`, { method: "DELETE" }),
  detail: (id: string) => req(`/api/prospects/${id}/detail`),
  addNote: (id: string, body: unknown) => req(`/api/prospects/${id}/notes`, { method: "POST", body: JSON.stringify(body) }),
  runAgent: (agent: string, prospect_id: string) => req("/api/agents/run", { method: "POST", body: JSON.stringify({ agent, prospect_id }) }),
  pipeline: (id: string, include_demo = false) => req(`/api/agents/pipeline/${id}?include_demo=${include_demo}`, { method: "POST" }),
  research: (id: string) => req(`/api/agents/research/${id}`, { method: "POST", body: "{}" }),
  score: (id: string) => req(`/api/agents/score/${id}`, { method: "POST" }),
  outreachGen: (id: string, body: unknown) => req(`/api/agents/outreach/${id}`, { method: "POST", body: JSON.stringify(body) }),
  demoGen: (id: string, body: unknown = {}) => req(`/api/agents/demo/${id}`, { method: "POST", body: JSON.stringify(body) }),
  proposalGen: (id: string) => req(`/api/agents/proposal/${id}`, { method: "POST" }),
  followupAgent: (id: string) => req(`/api/agents/followup/${id}?create_task=true`, { method: "POST" }),
  executions: () => req("/api/agents/executions"),
  ollama: () => req("/api/agents/ollama"),
  discoveryUrl: (body: unknown) => req("/api/discovery/research-url", { method: "POST", body: JSON.stringify(body) }),
  outreach: () => req("/api/outreach"),
  updateOutreach: (id: string, body: unknown) => req(`/api/outreach/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteOutreach: (id: string) => req(`/api/outreach/${id}`, { method: "DELETE" }),
  demos: () => req("/api/demos"),
  updateDemo: (id: string, body: unknown) => req(`/api/demos/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  proposals: () => req("/api/proposals"),
  createProposal: (body: unknown) => req("/api/proposals", { method: "POST", body: JSON.stringify(body) }),
  updateProposal: (id: string, body: unknown) => req(`/api/proposals/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  followups: () => req("/api/followups"),
  createFollowup: (body: unknown) => req("/api/followups", { method: "POST", body: JSON.stringify(body) }),
  updateFollowup: (id: string, body: unknown) => req(`/api/followups/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteFollowup: (id: string) => req(`/api/followups/${id}`, { method: "DELETE" }),
  partnerships: () => req("/api/partnerships"),
  createPartnership: (body: unknown) => req("/api/partnerships", { method: "POST", body: JSON.stringify(body) }),
  updatePartnership: (id: string, body: unknown) => req(`/api/partnerships/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deletePartnership: (id: string) => req(`/api/partnerships/${id}`, { method: "DELETE" }),
  revenue: () => req("/api/revenue"),
  createRevenue: (body: unknown) => req("/api/revenue", { method: "POST", body: JSON.stringify(body) }),
  settings: () => req("/api/settings"),
  saveSettings: (values: unknown) => req("/api/settings", { method: "POST", body: JSON.stringify({ values }) }),
  backup: () => req("/api/backup", { method: "POST" }),
  backups: () => req("/api/backups"),
  restore: (backup: string) => req("/api/restore", { method: "POST", body: JSON.stringify({ backup }) }),
};

export const STATUSES = [
  "new", "researching", "qualified", "outreach_prepared", "contacted_by_owner",
  "reply_received", "interested", "not_interested", "proposal_requested",
  "proposal_prepared", "negotiating", "won", "lost", "opted_out",
];

export function statusColor(s: string): string {
  if (s === "won") return "bg-emerald-900 text-emerald-300";
  if (s === "lost" || s === "opted_out" || s === "not_interested") return "bg-red-950 text-red-300";
  if (s === "interested" || s === "negotiating") return "bg-amber-900 text-amber-300";
  if (s === "qualified") return "bg-sky-900 text-sky-300";
  return "bg-slate-800 text-slate-300";
}
