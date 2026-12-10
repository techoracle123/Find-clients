import type {
  AdapterInfo, AiAnalysis, Contact, OutreachMessage, Overview, Prospect, ProspectDetail, Source, Task, WorkerState,
} from './types'

const LOCAL_TOKEN_KEY = 'clienthunter_local_token'

export function getToken(): string {
  try { return localStorage.getItem(LOCAL_TOKEN_KEY) || '' } catch { return '' }
}
export function setToken(t: string) {
  try { localStorage.setItem(LOCAL_TOKEN_KEY, t) } catch { /* ignore */ }
}

async function req<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  }
  const token = getToken()
  if (token) headers['X-Local-Token'] = token
  const res = await fetch(path, { ...options, headers })
  if (!res.ok) {
    let detail = res.statusText
    try { detail = (await res.json()).detail ?? detail } catch { /* non-JSON */ }
    throw new Error(`${res.status}: ${detail}`)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const api = {
  health: () => req<{ status: string; db: boolean; worker: WorkerState; ollama: { available: boolean; message: string }; search_configured: boolean; gmail_configured: boolean }>('/api/health'),
  overview: () => req<Overview>('/api/overview'),
  prospects: (params: Record<string, string | number>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => qs.set(k, String(v)))
    return req<{ total: number; items: Prospect[] }>(`/api/prospects?${qs}`)
  },
  prospect: (id: number) => req<ProspectDetail>(`/api/prospects/${id}`),
  createProspect: (body: Partial<Prospect>) => req<{ prospect_id: number; created: boolean }>('/api/prospects', { method: 'POST', body: JSON.stringify(body) }),
  deleteProspect: (id: number) => req<{ deleted: number }>(`/api/prospects/${id}`, { method: 'DELETE' }),
  rescoreProspect: (id: number) => req<{ score: number; band: string }>(`/api/prospects/${id}/rescore`, { method: 'POST' }),
  researchProspect: (id: number, url: string) => req<{ task_id: number }>(`/api/prospects/${id}/research?url=${encodeURIComponent(url)}`, { method: 'POST' }),
  importRows: (rows: Array<Record<string, string>>) => req<{ imported: number; merged: number; errors: Array<{ row: number; error: string }> }>('/api/prospects/import', { method: 'POST', body: JSON.stringify({ rows }) }),
  sources: () => req<{ items: Source[] }>('/api/sources'),
  adapterInfo: () => req<{ adapters: AdapterInfo[]; presets: Array<{ label: string; adapter_type: string; feed_url: string; note: string }>; search_key_required: boolean }>('/api/sources/adapter-info'),
  createSource: (body: Record<string, unknown>) => req<{ source_id: number }>('/api/sources', { method: 'POST', body: JSON.stringify(body) }),
  updateSource: (id: number, body: Record<string, unknown>) => req<{ updated: number }>(`/api/sources/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteSource: (id: number) => req<{ deleted: number }>(`/api/sources/${id}`, { method: 'DELETE' }),
  checkSource: (id: number) => req<{ ok: boolean; error: string; http_status: number | null }>(`/api/sources/${id}/check`, { method: 'POST' }),
  runSource: (id: number) => req<{ task_id: number }>(`/api/sources/${id}/run`, { method: 'POST' }),
  discovery: () => req<{ worker: WorkerState; tasks: Task[]; sources: Array<Partial<Source>> }>('/api/discovery'),
  pauseWorker: () => req<{ worker: WorkerState }>('/api/discovery/pause', { method: 'POST' }),
  resumeWorker: () => req<{ worker: WorkerState }>('/api/discovery/resume', { method: 'POST' }),
  contacts: (q: string) => req<{ total: number; items: Contact[] }>(`/api/contacts?q=${encodeURIComponent(q)}`),
  addContact: (pid: number, body: { channel: string; value: string; source_url?: string }) => req<{ contact_id: number }>(`/api/prospects/${pid}/contacts`, { method: 'POST', body: JSON.stringify(body) }),
  intelligence: () => req<{ ai: { enabled: boolean; model: string; available: boolean; availability_message: string; counts: Record<string, number> }; analyses: AiAnalysis[]; factor_averages: Array<{ factor: string; avg_points: number; weight_max: number }> }>('/api/intelligence'),
  analyze: (pid: number) => req<{ task_id: number }>(`/api/intelligence/analyze/${pid}`, { method: 'POST' }),
  outreach: () => req<{ messages: OutreachMessage[]; suppressions: Array<{ id: number; email_or_domain: string; reason: string }>; mode: string; emergency_stop: string; gmail: { configured: boolean; authorized: boolean; message: string }; daily_limit: number }>('/api/outreach'),
  draft: (body: { prospect_id: number; subject: string; body: string }) => req<{ message_id: number }>('/api/outreach/draft', { method: 'POST', body: JSON.stringify(body) }),
  approve: (id: number) => req<{ status: string }>(`/api/outreach/${id}/approve`, { method: 'POST' }),
  send: (id: number) => req<Record<string, never>>(`/api/outreach/${id}/send`, { method: 'POST' }),
  suppress: (value: string, reason: string) => req<{ suppressed: string }>(`/api/outreach/suppress?value=${encodeURIComponent(value)}&reason=${encodeURIComponent(reason)}`, { method: 'POST' }),
  emergencyStop: () => req<{ emergency_stop: boolean }>('/api/outreach/emergency-stop', { method: 'POST' }),
  emergencyResume: () => req<{ emergency_stop: boolean }>('/api/outreach/emergency-resume', { method: 'POST' }),
  gmailStatus: () => req<{ configured: boolean; authorized: boolean; message: string }>('/api/outreach/gmail/status'),
  settings: () => req<{ settings: Record<string, string>; gmail: { configured: boolean; authorized: boolean; message: string }; search_configured: boolean; ollama: { enabled: boolean; model: string; available: boolean; availability_message: string } }>('/api/settings'),
  saveSettings: (body: Record<string, string>) => req<{ updated: string[] }>('/api/settings', { method: 'PUT', body: JSON.stringify(body) }),
  analytics: () => req<{ prospects_by_source: Array<{ source: string; prospects: number }>; outreach: Record<string, number>; discovered_per_day: Array<{ day: string; c: number }>; note: string }>('/api/analytics'),
  backup: () => req<{ path: string }>('/api/backup', { method: 'POST' }),
  restore: (path: string) => req<{ restored: string }>('/api/restore', { method: 'POST', body: JSON.stringify({ path }) }),
  audit: () => req<{ items: Array<{ id: number; action: string; details: string; created_at: string }> }>('/api/audit'),
}
