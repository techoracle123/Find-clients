const BASE = '/api'

async function req(path: string, options: RequestInit = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const j = await res.json()
      msg = j.detail || msg
    } catch { /* keep default */ }
    throw new Error(msg)
  }
  return res.json()
}

export const api = {
  health: () => req('/health'),
  analytics: () => req('/analytics/overview'),
  prospects: (q = '') => req(`/prospects${q}`),
  createProspect: (body: any) => req('/prospects', { method: 'POST', body: JSON.stringify(body) }),
  updateProspect: (id: number, body: any) => req(`/prospects/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteProspect: (id: number) => req(`/prospects/${id}`, { method: 'DELETE' }),
  profile: (id: number) => req(`/prospects/${id}/profile`),
  research: (id: number) => req(`/prospects/${id}/research`, { method: 'POST' }),
  score: (id: number) => req(`/prospects/${id}/score`, { method: 'POST' }),
  outreach: (id: number, channel: string, style: string) => req(`/prospects/${id}/outreach`, { method: 'POST', body: JSON.stringify({ channel, style }) }),
  drafts: () => req('/outreach'),
  updateDraft: (id: number, body: any) => req(`/outreach/${id}?${new URLSearchParams(Object.entries(body).map(([k, v]) => [k, String(v)]))}`, { method: 'PATCH' }),
  demo: (id: number, type: string) => req(`/prospects/${id}/demo?demo_type=${type}`, { method: 'POST' }),
  demos: () => req('/demos'),
  updateDemo: (id: number, status: string) => req(`/demos/${id}?status=${encodeURIComponent(status)}`, { method: 'PATCH' }),
  proposal: (id: number, body: any) => req(`/prospects/${id}/proposal`, { method: 'POST', body: JSON.stringify(body) }),
  proposals: () => req('/proposals'),
  followups: () => req('/followups'),
  scheduleFollowup: (id: number, body: any) => req(`/prospects/${id}/followup`, { method: 'POST', body: JSON.stringify(body) }),
  updateFollowup: (id: number, status: string) => req(`/followups/${id}?status=${encodeURIComponent(status)}`, { method: 'PATCH' }),
  prepareFollowup: (id: number) => req(`/followups/${id}/prepare-draft`, { method: 'POST' }),
  conversation: (id: number, body: any) => req(`/prospects/${id}/conversation`, { method: 'POST', body: JSON.stringify(body) }),
  conversations: () => req('/conversations'),
  revenue: (body: any) => req('/revenue', { method: 'POST', body: JSON.stringify(body) }),
  partnerships: () => req('/partnerships'),
  createPartnership: (body: any) => req('/partnerships', { method: 'POST', body: JSON.stringify(body) }),
  updatePartnership: (id: number, body: any) => req(`/partnerships/${id}?${new URLSearchParams(Object.entries(body).map(([k, v]) => [k, String(v)]))}`, { method: 'PATCH' }),
  reports: () => req('/intelligence/reports'),
  evidence: () => req('/intelligence/evidence'),
  scores: () => req('/scoring'),
  signals: () => req('/signals'),
  addSignal: (prospect_id: number, signal_type: string, description: string, source_url = '') =>
    req(`/signals?prospect_id=${prospect_id}&signal_type=${encodeURIComponent(signal_type)}&description=${encodeURIComponent(description)}&source_url=${encodeURIComponent(source_url)}`, { method: 'POST' }),
  discoveryRun: (body: any) => req('/discovery/run', { method: 'POST', body: JSON.stringify(body) }),
  discoverOsm: (body: any) => req('/discovery/openstreetmap', { method: 'POST', body: JSON.stringify(body) }),
  discoverySources: () => req('/discovery/sources'),
  discoveryStatus: () => req('/discovery/status'),
  discoveryActivity: (limit = 15) => req(`/discovery/activity?limit=${limit}`),
  pauseDiscovery: () => req('/discovery/pause', { method: 'POST' }),
  resumeDiscovery: () => req('/discovery/resume', { method: 'POST' }),
  seedDiscovery: () => req('/discovery/seed', { method: 'POST' }),
  runDiscoveryNow: () => req('/discovery/run-now', { method: 'POST' }),
  dailyReport: () => req('/daily-report'),
  settings: () => req('/settings'),
  updateSetting: (key: string, value: string) => req('/settings', { method: 'POST', body: JSON.stringify({ key, value }) }),
  gmailStatus: () => req('/settings/gmail-status'),
  gmailConnect: () => req('/settings/gmail-connect', { method: 'POST' }),
  gmailSync: () => req('/gmail/sync', { method: 'POST' }),
  gmailDisconnect: () => req('/settings/gmail-disconnect', { method: 'POST' }),
  backup: () => req('/backup', { method: 'POST' }),
  backups: () => req('/backups'),
  logs: () => req('/logs'),
  agentHistory: () => req('/agents/history'),
  agents: () => req('/agents'),
  runAgent: (body: any) => req('/agents/run', { method: 'POST', body: JSON.stringify(body) }),
  autonomous: () => req('/autonomous/status'),
  emergencyStop: () => req('/autonomous/emergency-stop', { method: 'POST' }),
  resume: () => req('/autonomous/resume', { method: 'POST' }),
  sendDraft: (id: number) => req(`/autonomous/send/${id}`, { method: 'POST' }),
  recordSent: (id: number, note = '') => req(`/outreach/${id}/record-sent?${new URLSearchParams({ note })}`, { method: 'POST' }),
  audit: () => req('/autonomous/audit'),
  runCycle: () => req('/autonomous/run-cycle', { method: 'POST' }),
  exportCsvUrl: '/api/export/prospects.csv',
}
