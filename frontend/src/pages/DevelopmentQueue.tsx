// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { RefreshCw, ShieldCheck, ListTodo } from 'lucide-react'
import { api } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export function DevelopmentQueue({ kind }: { kind: 'approvals' | 'tasks' }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [serviceAvailable, setServiceAvailable] = useState(false)
  const title = kind === 'approvals' ? 'Approvals' : 'Tasks'

  const checkService = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      await api.get<{ status?: string }>('/health')
      setServiceAvailable(true)
    } catch (err) {
      setServiceAvailable(false)
      setError(errorMessage(err, 'Could not check API availability'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void checkService() }, [checkService])

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">AUTOMATION · DEVELOPMENT</p><h1>{title}</h1><p className="muted">{kind === 'approvals' ? 'Review and decision queues for work that needs authorization.' : 'Track assigned work and operational follow-ups.'}</p></div><button className="secondary" onClick={() => void checkService()} disabled={loading}><RefreshCw size={16}/>Check API</button></header>
    <div className="dev-notice" role="note"><strong>Development state · no {kind} API</strong><span>{serviceAvailable ? 'The application API is reachable, but it does not provide an approvals or tasks endpoint. No records are being shown or changed.' : 'The application API could not be reached. This screen does not keep or invent local queue records.'}</span></div>
    {error && <div className="inline-error" role="alert">{error}<button className="secondary" onClick={() => void checkService()}>Retry</button></div>}
    {loading ? <div className="inline-loading" role="status">Checking application API availability…</div> : <section className="panel development-empty">
      <Empty icon={kind === 'approvals' ? <ShieldCheck/> : <ListTodo/>} title={`No ${kind} records available`} copy={`There is currently no backend ${kind} service. This is an empty development surface, not a live queue.`}/>
      <button className="secondary" disabled title={`Creating ${kind} is unavailable until a backend endpoint exists`}>Create {kind === 'approvals' ? 'approval' : 'task'} · unavailable</button>
    </section>}
  </div>
}
