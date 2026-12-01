// Author: Amol Navgire
import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { Activity, FileText, FolderPlus, MessageSquare, Search, Sparkles, Upload } from 'lucide-react'
import { api, type ActivityItem, type Conversation, type DashboardStatistics, type DocumentItem } from '../api'
import { DocumentRow, Empty } from '../components/ui'

export default function Dashboard() {
  const navigate = useNavigate()
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activities, setActivities] = useState<ActivityItem[]>([])
  const [statistics, setStatistics] = useState<DashboardStatistics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let mounted = true
    Promise.all([
      api.get<DocumentItem[]>('/documents', { params: { page_size: 5 } }),
      api.get<Conversation[]>('/conversations', { params: { page_size: 5 } }),
      api.get<DashboardStatistics>('/documents/dashboard/statistics'),
      api.get<ActivityItem[]>('/activity', { params: { limit: 6 } }),
    ]).then(([documentResponse, conversationResponse, statisticsResponse, activityResponse]) => {
      if (!mounted) return
      setDocuments(documentResponse.data)
      setConversations(conversationResponse.data)
      setStatistics(statisticsResponse.data)
      setActivities(activityResponse.data)
      setError('')
    }).catch(() => {
      if (mounted) setError('Dashboard data could not be loaded. Refresh to try again.')
    }).finally(() => {
      if (mounted) setLoading(false)
    })
    return () => { mounted = false }
  }, [])
  return (
    <div className="page dm-page dm-dashboard-page">
      <header className="dm-page-heading dm-overview-heading"><div><div className="dm-page-kicker"><span>WORKSPACE</span><span>/</span><span>OVERVIEW</span></div><h1>Knowledge at a glance</h1><p>A live view of your documents, processing, and AI activity.</p></div><NavLink className="primary icon-text" to="/documents"><Upload size={17} />Upload documents</NavLink></header>
      {error && <div className="inline-error" role="alert">{error}</div>}
      <section className="dm-dashboard-actions" aria-label="Workspace actions">
        <NavLink to="/documents"><span><Upload size={18}/></span><div><strong>Upload documents</strong><small>Add source files to your library</small></div></NavLink>
        <NavLink to="/chat"><span><MessageSquare size={18}/></span><div><strong>Start an AI chat</strong><small>Ask with document citations</small></div></NavLink>
        <NavLink to="/collections"><span><FolderPlus size={18}/></span><div><strong>Create a collection</strong><small>Organize a knowledge base</small></div></NavLink>
        <NavLink to="/search"><span><Search size={18}/></span><div><strong>Search knowledge</strong><small>Find answers across files</small></div></NavLink>
        <NavLink to="/studio"><span><Sparkles size={18}/></span><div><strong>Open AI Studio</strong><small>Summarize, compare, or study</small></div></NavLink>
      </section>
      <section className="stats dm-dashboard-stats">
        {loading ? Array.from({ length: 6 }, (_, index) => <article className="stat-skeleton" key={index} aria-hidden="true" />) : <>
          <article><span>Total documents</span><strong>{statistics?.total_documents ?? 0}</strong><small>{statistics?.completed_documents ?? 0} ready to chat</small></article>
          <article><span>Pages processed</span><strong>{statistics?.total_pages_processed ?? 0}</strong><small>Across completed files</small></article>
          <article><span>Conversations</span><strong>{statistics?.conversation_count ?? 0}</strong><small>Saved AI threads</small></article>
          <article><span>Questions answered</span><strong>{statistics?.answered_questions ?? 0}</strong><small>Grounded in your library</small></article>
          <article><span>Storage used</span><strong>{((statistics?.storage_bytes ?? 0) / 1024 / 1024).toFixed(1)} MB</strong><small>{statistics?.favorite_documents ?? 0} favorites</small></article>
          <article><span>Needs attention</span><strong>{statistics?.failed_documents ?? 0}</strong><small>{statistics?.processing_documents ?? 0} processing</small></article>
        </>}
      </section>
      {!loading && statistics?.category_counts && Object.keys(statistics.category_counts).length > 0 && <section className="panel category-chart"><div className="panel-header"><h2>Library by category</h2><span>Click a category to filter documents</span></div>{Object.entries(statistics.category_counts).map(([category, count]) => {
        const maxCount = Math.max(...Object.values(statistics.category_counts), 1)
        return <button className="category-bar-row" key={category} onClick={() => navigate(`/documents?category=${encodeURIComponent(category)}`)}><span>{category}</span><span className="category-bar-track"><span style={{ width: `${Math.max(5, (count / maxCount) * 100)}%` }}/></span><strong>{count}</strong></button>
      })}</section>}
      <section className="content-grid dm-dashboard-content">
        <div className="panel"><div className="panel-header"><h2>Recent documents</h2><NavLink to="/documents">View library</NavLink></div>{documents.length ? documents.slice(0, 5).map((doc) => <DocumentRow key={doc.id} doc={doc} compact onView={(item) => navigate(`/documents?preview=${item.id}`)} />) : <Empty icon={<FileText />} title="Your library is ready" copy="Upload PDF, Word, spreadsheet, presentation, CSV, Markdown, HTML, or text files." />}</div>
        <div className="panel"><div className="panel-header"><h2>Recent conversations</h2><NavLink to="/chat">Open assistant</NavLink></div>{conversations.length ? conversations.slice(0, 5).map((item) => <button className="conversation-row" key={item.id} onClick={() => navigate(`/chat?conversation=${item.id}`)}><MessageSquare size={16}/><span><strong>{item.title}</strong><small>{new Date(item.updated_at).toLocaleDateString()}</small></span></button>) : <Empty icon={<MessageSquare />} title="No conversations" copy="Ask a question grounded in your documents." />}</div>
      </section>
      <section className="panel activity-panel"><div className="panel-header"><h2>Recent activity</h2><Activity size={17}/></div>{activities.length ? <ol className="activity-list">{activities.map((item) => <li key={item.id}><span className="activity-marker"/><div><strong>{item.action.replace(/[._]/g, ' ')}</strong><small>{item.resource_type}{item.resource_id ? ` · ${item.resource_id.slice(0, 8)}` : ''} · {new Date(item.created_at).toLocaleString()}</small></div></li>)}</ol> : <Empty icon={<Activity />} title="No activity yet" copy="Uploads, searches, and document changes will appear here." />}</section>
    </div>
  )
}
