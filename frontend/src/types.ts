export interface Prospect {
  id: number
  business_name: string
  description: string
  industry: string
  location: string
  country: string
  city: string
  region: string
  official_site: string
  public_email: string
  public_phone: string
  official_profiles: string
  status: string
  score: number
  score_band: string
  created_at: string
  updated_at: string
  last_researched_at: string | null
}

export interface ScoreFactor {
  id: number
  prospect_id: number
  factor: string
  weight_max: number
  points: number
  explanation: string
  evidence_refs: string
}

export interface Evidence {
  id: number
  prospect_id: number | null
  source_url: string
  source_type: string
  title: string
  snippet: string
  fetched_at: string
  http_status: number | null
  content_hash: string
}

export interface Provenance {
  id: number
  prospect_id: number
  field_name: string
  value: string
  status: 'verified' | 'observed' | 'inferred' | 'unavailable'
  source_url: string
  evidence_id: number | null
  observed_at: string
  notes: string
}

export interface Source {
  id: number
  name: string
  adapter_type: string
  config: string
  enabled: number
  market: string
  country: string
  industry: string
  keywords: string
  schedule_minutes: number
  last_checked_at: string | null
  last_success_at: string | null
  last_error: string
  last_error_at: string | null
  status: string
  rate_limit_per_min: number
  timeout_sec: number
  max_retries: number
}

export interface Task {
  id: number
  type: string
  status: string
  attempts: number
  max_attempts: number
  error: string
  created_at: string
  updated_at: string
}

export interface WorkerState {
  running: boolean
  started_at: string | null
  last_tick_at: string | null
  tasks_processed: number
  errors: number
  message: string
}

export interface OutreachMessage {
  id: number
  prospect_id: number
  business_name: string
  channel: string
  subject: string
  body: string
  status: string
  delivery_status: string
  created_at: string
  updated_at: string
  sent_at: string | null
}

export interface Contact {
  id: number
  prospect_id: number
  business_name: string
  channel: string
  value: string
  status: string
  source_url: string
}

export interface AiAnalysis {
  id: number
  prospect_id: number
  business_name: string
  model: string
  status: string
  output: string
  error: string
  created_at: string
}

export interface AdapterInfo {
  type: string
  name: string
  cost: string
  key_required: boolean
  description: string
}

export interface Overview {
  counts: Record<string, number>
  bands: Record<string, number>
  recent: Array<{ id: number; business_name: string; score: number; score_band: string; updated_at: string }>
  trends: Array<{ day: string; c: number }>
  worker: WorkerState
  ai: { enabled: boolean; model: string; available: boolean; availability_message: string; counts: Record<string, number> }
}

export interface ProspectDetail {
  prospect: Prospect
  evidence: Evidence[]
  provenance: Provenance[]
  score_factors: ScoreFactor[]
  contacts: Contact[]
  history: OutreachMessage[]
  ai_analyses: AiAnalysis[]
  recommended_services: string[]
}
