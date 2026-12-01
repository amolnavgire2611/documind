// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { Activity, Bell, FileText, GitBranch, ListTodo, RefreshCw, Workflow } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api, type ActivityItem, type DashboardStatistics, type DocumentItem, type NotificationItem } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function AutomationOverview() {
  const [statistics, setStatistics] = useState<DashboardStatistics | null>(null)
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [activity, setActivity] = useState<ActivityItem[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [statsResponse, documentResponse, activityResponse, notificationResponse] = await Promise.all([
        api.get<DashboardStatistics>('/documents/dashboard/statistics'),
        api.get<DocumentItem[]>('/documents', { params: { page_size: 100 } }),
        api.get<ActivityItem[]>('/activity', { params: { limit: 8 } }),
        api.get<NotificationItem[]>('/notifications', { params: { limit: 8 } }),
      ])
      setStatistics(statsResponse.data)
      setDocuments(documentResponse.data)
      setActivity(activityResponse.data)
      setNotifications(notificationResponse.data)
    } catch (err) {
      setError(errorMessage(err, 'Could not load automation workspace data'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">AUTOMATION</p><h1>Overview</h1><p className="muted">A live view of your document operations and the tools available to organize work.</p></div><button className="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={16}/>Refresh</button></header>
    {error && <div className="inline-error" role="alert">{error}<button className="secondary" onClick={() => void load()}>Try again</button></div>}
    {loading ? <div className="inline-loading" role="status">Loading live workspace data…</div> : <>
      <section className="automation-stats">
        <article className="panel"><FileText/><span>Documents</span><strong>{statistics?.total_documents ?? 0}</strong><small>{statistics?.completed_documents ?? 0} processed</small></article>
        <article className="panel"><Activity/><span>Pages processed</span><strong>{statistics?.total_pages_processed ?? 0}</strong><small>From the document dashboard API</small></article>
        <article className="panel"><Bell/><span>Unread notifications</span><strong>{notifications.filter((item) => !item.is_read).length}</strong><small>{notifications.length} recent notifications loaded</small></article>
        <article className="panel"><GitBranch/><span>Processing attention</span><strong>{statistics?.failed_documents ?? 0}</strong><small>{statistics?.processing_documents ?? 0} currently processing</small></article>
      </section>
      <section className="automation-links">
        <Link className="panel automation-link" to="/workflows"><Workflow/><span><strong>Workflow Builder</strong><small>Create and save a local workflow draft</small></span></Link>
        <Link className="panel automation-link" to="/approvals"><ListTodo/><span><strong>Approvals</strong><small>Development surface; backend is not available</small></span></Link>
        <Link className="panel automation-link" to="/tasks"><ListTodo/><span><strong>Tasks</strong><small>Development surface; backend is not available</small></span></Link>
      </section>
      <section className="panel automation-recent">
        <div className="panel-header"><h2>Recent activity</h2><span>Live from activity API</span></div>
        {activity.length ? <ol className="activity-list">{activity.map((item) => <li key={item.id}><span className="activity-marker"/><div><strong>{item.action.replace(/[._]/g, ' ')}</strong><small>{item.resource_type} · {new Date(item.created_at).toLocaleString()}</small></div></li>)}</ol> : <Empty icon={<Activity/>} title="No activity recorded" copy="Document and workspace events will appear here when available."/>}
      </section>
      {!documents.length && <section className="panel automation-recent"><Empty icon={<FileText/>} title="No documents in this workspace" copy="Upload a source document to begin using document operations."/></section>}
    </>}
  </div>
}
