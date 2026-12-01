// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import { api } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

type AuditEntry = { id: string; action: string; resource_type: string; resource_id: string | null; created_at: string }

export default function SecurityAudit() {
  const [items, setItems] = useState<AuditEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const { data } = await api.get<AuditEntry[]>('/activity', { params: { limit: 50 } })
      setItems(data)
      setError('')
    } catch (err) {
      setError(errorMessage(err, 'Could not load audit activity'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">MANAGEMENT</p><h1>Security & Audit</h1><p className="muted">Review account security controls and workspace audit activity.</p></div><button className="secondary" onClick={() => void load()} disabled={loading}>Refresh</button></header>
      {error && <div className="inline-error" role="alert">{error}</div>}
      <section className="panel" aria-live="polite">
        <div className="panel-header"><h2>Audit activity</h2><span>{items.length} events</span></div>
        {loading ? Array.from({ length: 3 }, (_, index) => <div className="document-skeleton" key={index} />) : items.length ? items.map((item) => (
          <article className="notification-row" key={item.id}>
            <div className="notification-icon"><ShieldCheck size={17} /></div>
            <div className="notification-content">
              <strong>{item.action}</strong>
              <p>{item.resource_type}{item.resource_id ? ` · ${item.resource_id}` : ''}</p>
              <small>{new Date(item.created_at).toLocaleString()}</small>
            </div>
          </article>
        )) : <Empty icon={<ShieldCheck />} title="No audit activity yet" copy="Account and workspace actions will appear here." />}
      </section>
    </div>
  )
}
