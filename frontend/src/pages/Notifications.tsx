// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { Bell, CheckCheck, Trash2 } from 'lucide-react'
import { api, type NotificationItem } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function Notifications() {
  const [items, setItems] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const { data } = await api.get<NotificationItem[]>('/notifications', { params: { limit: 100 } })
      setItems(data)
      setError('')
    } catch (err) {
      setError(errorMessage(err, 'Could not load notifications'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  async function markRead(item: NotificationItem) {
    try {
      const { data } = await api.patch<NotificationItem>(`/notifications/${item.id}`, { is_read: !item.is_read })
      setItems((current) => current.map((entry) => entry.id === item.id ? data : entry))
    } catch (err) { setError(errorMessage(err, 'Could not update notification')) }
  }

  async function remove(item: NotificationItem) {
    try {
      await api.delete(`/notifications/${item.id}`)
      setItems((current) => current.filter((entry) => entry.id !== item.id))
    } catch (err) { setError(errorMessage(err, 'Could not delete notification')) }
  }

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">WORKSPACE</p><h1>Notifications</h1><p className="muted">Processing updates for your documents.</p></div><button className="secondary" onClick={() => void load()} disabled={loading}>Refresh</button></header>
    {error && <div className="inline-error" role="alert">{error}</div>}
    <section className="panel notification-list" aria-live="polite">
      <div className="panel-header"><h2>All notifications</h2><span>{items.filter((item) => !item.is_read).length} unread</span></div>
      {loading ? Array.from({ length: 3 }, (_, index) => <div className="document-skeleton" key={index}/>) : items.length ? items.map((item) => <article className={`notification-row${item.is_read ? ' read' : ''}`} key={item.id}>
        <div className="notification-icon"><Bell size={17}/></div>
        <div className="notification-content"><strong>{item.title}</strong>{item.body && <p>{item.body}</p>}<small>{new Date(item.created_at).toLocaleString()}</small></div>
        <button className="icon-button" title={item.is_read ? 'Mark unread' : 'Mark read'} onClick={() => void markRead(item)}><CheckCheck size={16}/></button>
        <button className="icon-button danger-button" title="Delete notification" onClick={() => void remove(item)}><Trash2 size={16}/></button>
      </article>) : <Empty icon={<Bell />} title="You are all caught up" copy="Document processing updates will show up here."/>}
    </section>
  </div>
}
