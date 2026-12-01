// Author: Amol Navgire
import { useEffect, useState } from 'react'
import { History } from 'lucide-react'
import { api, type ActivityItem, type DocumentItem, type NotificationItem } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function ExecutionHistory() {
  const [activity, setActivity] = useState<ActivityItem[]>([])
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let mounted = true
    Promise.all([
      api.get<ActivityItem[]>('/activity', { params: { limit: 100 } }),
      api.get<DocumentItem[]>('/documents', { params: { page_size: 100 } }),
      api.get<NotificationItem[]>('/notifications', { params: { limit: 100 } }),
    ]).then(([activityResponse, documentResponse, notificationResponse]) => {
      if (!mounted) return
      setActivity(activityResponse.data)
      setDocuments(documentResponse.data)
      setNotifications(notificationResponse.data)
    }).catch((err) => { if (mounted) setError(errorMessage(err, 'Could not load execution history')) })
      .finally(() => { if (mounted) setLoading(false) })
    return () => { mounted = false }
  }, [])

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">DOCUMENT AUTOMATION</p><h1>Execution History</h1><p className="muted">Recorded document, classification, extraction, and notification activity.</p></div></header>
    {error && <div className="inline-error" role="alert">{error}</div>}
    {loading ? <div className="inline-loading">Loading recorded activity…</div> : <>
      <section className="automation-stats">
        <article className="panel"><strong>{documents.filter((item) => item.status === 'COMPLETED').length}</strong><span>Completed documents</span></article>
        <article className="panel"><strong>{documents.filter((item) => item.status === 'FAILED').length}</strong><span>Failed documents</span></article>
        <article className="panel"><strong>{activity.length}</strong><span>Recorded audit events</span></article>
        <article className="panel"><strong>{notifications.filter((item) => item.type.includes('failed')).length}</strong><span>Recorded failures</span></article>
      </section>
      <section className="panel"><div className="panel-header"><h2>Recent records</h2><span>Live activity API</span></div>
        {activity.length ? <ol className="activity-list">{activity.map((item) => <li key={item.id}><span className="activity-marker"/><div><strong>{item.action.replace(/[._]/g, ' ')}</strong><small>{item.resource_type} · {new Date(item.created_at).toLocaleString()}</small></div></li>)}</ol> : <Empty icon={<History/>} title="No execution records" copy="Processing and intelligence actions will appear here as they are recorded."/>}
      </section>
    </>}
  </div>
}
