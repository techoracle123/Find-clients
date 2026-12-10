import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, Stat } from '../components/ui'

export default function AutonomousOperations() {
  const [status, setStatus] = useState<any>(null)
  const [audit, setAudit] = useState<any[]>([])
  const [drafts, setDrafts] = useState<any[]>([])
  const [err, setErr] = useState('')
  const [notice, setNotice] = useState('')
  const load = () => Promise.all([api.autonomous(), api.audit(), api.drafts()]).then(([s,a,d]) => { setStatus(s); setAudit(a); setDrafts(d.filter((x: any) => ['draft','approved'].includes(x.status))) }).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  const doAction = async (fn: () => Promise<any>) => { setErr(''); setNotice(''); try { const r = await fn(); setNotice(JSON.stringify(r)); load() } catch (e: any) { setErr(e.message); load() } }
  if (!status) return err ? <ErrorBox message={err} /> : <p className="text-muted">Loading policy…</p>
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Autonomous Operations</h1><p className="text-muted text-sm">Safeguarded automation. Email only when Gmail OAuth is truly configured; other social channels remain draft-only.</p></div>
      {err && <ErrorBox message={err} />}{notice && <p className="text-emerald-300 text-sm break-all">{notice}</p>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Stat label="Automation" value={status.automation_enabled ? 'Enabled' : 'Paused'} />
        <Stat label="Mode" value={status.autonomy_mode} />
        <Stat label="Sent (reported)" value={status.sent_total} />
        <Stat label="Pending drafts" value={status.drafts_pending} />
      </div>
      <Card title="Global controls">
        <div className="flex flex-wrap gap-2">
          <button className="bg-red-600 text-white px-4 py-2 rounded" onClick={() => doAction(api.emergencyStop)}>Emergency stop all sending</button>
          <button className="border border-line px-4 py-2 rounded" onClick={() => doAction(api.resume)}>Clear emergency stop</button>
          <button className="border border-line px-4 py-2 rounded" onClick={() => doAction(api.runCycle)}>Run one guarded workflow cycle</button>
        </div>
        <p className="mt-3 text-sm">Emergency stop: <Badge tone={status.emergency_stop ? 'red' : 'green'}>{status.emergency_stop ? 'ACTIVE' : 'clear'}</Badge> · Gmail: <Badge tone={status.gmail_connected ? 'green' : 'amber'}>{status.gmail_connected ? 'connected flag' : 'not connected'}</Badge> · Can send now: <Badge tone={status.can_send_now ? 'green' : 'amber'}>{String(status.can_send_now)}</Badge></p>
        <p className="text-xs text-muted mt-2">{status.note}</p>
      </Card>
      <Card title="Policy controls">
        <div className="grid md:grid-cols-3 gap-3">
          <label className="text-xs text-muted">Autonomy mode<select className="block w-full bg-ink border border-line rounded p-2 mt-1" value={status.autonomy_mode} onChange={(e) => doAction(() => api.updateSetting('autonomy_mode', e.target.value))}>
            <option value="research_only">Research only</option><option value="drafts_only">Drafts only</option><option value="approval_required">Approval-first</option><option value="autopilot">Autopilot (policy gated)</option>
          </select></label>
          <label className="text-xs text-muted">Minimum score<input type="number" min="0" max="100" defaultValue={status.min_qualification_score} onBlur={(e) => doAction(() => api.updateSetting('min_qualification_score', e.target.value))} className="block w-full bg-ink border border-line rounded p-2 mt-1" /></label>
          <label className="text-xs text-muted">Daily ceiling<input type="number" min="0" defaultValue={status.daily_sending_limit} onBlur={(e) => doAction(() => api.updateSetting('daily_sending_limit', e.target.value))} className="block w-full bg-ink border border-line rounded p-2 mt-1" /></label>
          <label className="text-xs text-muted">Quiet hours start<input type="time" defaultValue={status.quiet_hours_start} onBlur={(e) => doAction(() => api.updateSetting('quiet_hours_start', e.target.value))} className="block w-full bg-ink border border-line rounded p-2 mt-1" /></label>
          <label className="text-xs text-muted">Quiet hours end<input type="time" defaultValue={status.quiet_hours_end} onBlur={(e) => doAction(() => api.updateSetting('quiet_hours_end', e.target.value))} className="block w-full bg-ink border border-line rounded p-2 mt-1" /></label>
          <label className="text-xs text-muted">Automation enabled<select className="block w-full bg-ink border border-line rounded p-2 mt-1" value={String(status.automation_enabled)} onChange={(e) => doAction(() => api.updateSetting('automation_enabled', e.target.value))}><option value="false">Paused</option><option value="true">Enabled</option></select></label>
          <label className="text-xs text-muted">Local UTC offset (minutes)<input type="number" min="-720" max="840" step="15" defaultValue={status.timezone_offset_minutes} onBlur={(e) => doAction(() => api.updateSetting('timezone_offset_minutes', e.target.value))} className="block w-full bg-ink border border-line rounded p-2 mt-1" /></label>
        </div>
        <div className="mt-4 border-t border-line pt-3">
          <p className="text-sm font-medium">Per-channel controls</p>
          <p className="text-xs text-muted mb-2">Only email has an automated adapter, and it sends solely through your own connected Gmail account. Until Gmail is configured and connected, every email send is blocked. Other channels stay draft-only regardless of these flags.</p>
          <div className="flex flex-wrap gap-4">{['email','whatsapp','linkedin','instagram'].map((channel) => (
            <label key={channel} className="flex items-center gap-2 text-sm capitalize">
              <input type="checkbox" checked={Boolean(status.channels?.[channel])} onChange={(e) => doAction(() => api.updateSetting('channels', JSON.stringify({ ...status.channels, [channel]: e.target.checked })))} />
              {channel}
            </label>
          ))}</div>
        </div>
      </Card>
      <Card title="Pending outreach drafts">
        {drafts.length === 0 ? <Empty message="No eligible drafts." /> : drafts.map((d: any) => <div key={d.id} className="flex justify-between items-center border-b border-line py-2 text-sm">
          <span>Draft #{d.id} · Prospect #{d.prospect_id} · {d.channel} · {d.status}</span>
          <div className="flex gap-2"><button className="border border-line px-2 py-1 rounded" onClick={() => doAction(() => api.updateDraft(d.id, { status: 'approved' }))}>Approve</button><button className="bg-accent text-ink px-2 py-1 rounded" onClick={() => doAction(() => api.sendDraft(d.id))}>Attempt send</button></div>
        </div>)}
      </Card>
      <Card title="Communication audit log">
        {audit.length === 0 ? <Empty message="No send attempts recorded." /> : audit.map((x: any) => <div key={x.id} className="py-2 border-b border-line last:border-0 text-sm"><Badge tone={x.status === 'sent' ? 'green' : x.status === 'failed' ? 'red' : 'amber'}>{x.status}</Badge><span className="ml-2">{x.channel} · Prospect #{x.prospect_id} · {x.details}</span><span className="block text-xs text-muted">{x.created_at}</span></div>)}
      </Card>
    </div>
  )
}
