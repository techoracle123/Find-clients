import { ReactNode } from 'react'

export function Card({ title, children, action }: { title?: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="bg-panel border border-line rounded-xl p-5">
      {title && (
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-slate-100">{title}</h3>
          {action}
        </div>
      )}
      {children}
    </div>
  )
}

export function Stat({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-panel border border-line rounded-xl p-5">
      <p className="text-xs uppercase tracking-wider text-muted">{label}</p>
      <p className="text-3xl font-bold text-slate-50 mt-1">{value}</p>
      {sub && <p className="text-xs text-muted mt-1">{sub}</p>}
    </div>
  )
}

export function Badge({ children, tone = 'slate' }: { children: ReactNode; tone?: 'slate' | 'green' | 'amber' | 'red' | 'sky' }) {
  const tones: Record<string, string> = {
    slate: 'bg-slate-700/40 text-slate-300',
    green: 'bg-emerald-500/15 text-emerald-300',
    amber: 'bg-amber-500/15 text-amber-300',
    red: 'bg-red-500/15 text-red-300',
    sky: 'bg-sky-500/15 text-sky-300',
  }
  return <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${tones[tone]}`}>{children}</span>
}

export function Empty({ message }: { message: string }) {
  return (
    <div className="border border-dashed border-line rounded-xl p-8 text-center text-muted text-sm">
      {message}
    </div>
  )
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="bg-red-500/10 border border-red-500/30 text-red-200 rounded-lg p-3 text-sm">{message}</div>
}

export function ScoreBar({ score }: { score: number | null | undefined }) {
  if (score === null || score === undefined) return <span className="text-muted text-xs">—</span>
  const color = score >= 80 ? 'bg-emerald-400' : score >= 60 ? 'bg-sky-400' : score >= 40 ? 'bg-amber-400' : 'bg-slate-500'
  return (
    <div className="flex items-center gap-2">
      <div className="w-20 h-2 bg-slate-700 rounded overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${score}%` }} />
      </div>
      <span className="text-sm font-semibold">{score}</span>
    </div>
  )
}
