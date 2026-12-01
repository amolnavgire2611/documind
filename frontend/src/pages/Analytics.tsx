// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { Activity, BarChart3, Coins, FileText, RefreshCw } from 'lucide-react'
import { api, type ActivityItem, type DashboardStatistics, type UsageSummary } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

function formatNumber(value: number) {
  return new Intl.NumberFormat().format(value)
}

export default function Analytics() {
  const [usage, setUsage] = useState<UsageSummary | null>(null)
  const [statistics, setStatistics] = useState<DashboardStatistics | null>(null)
  const [activity, setActivity] = useState<ActivityItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [usageResponse, statsResponse, activityResponse] = await Promise.all([
        api.get<UsageSummary>('/usage'),
        api.get<DashboardStatistics>('/documents/dashboard/statistics'),
        api.get<ActivityItem[]>('/activity', { params: { limit: 12 } }),
      ])
      setUsage(usageResponse.data)
      setStatistics(statsResponse.data)
      setActivity(activityResponse.data)
    } catch (err) {
      setError(errorMessage(err, 'Could not load analytics'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  const categories = Object.entries(statistics?.category_counts ?? {}).sort((a, b) => b[1] - a[1])
  const maxCategory = Math.max(1, ...categories.map(([, count]) => count))

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">INSIGHTS</p><h1>Analytics</h1><p className="muted">Recorded document operations, recent activity, and provider usage from your account APIs.</p></div><button className="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={16}/>Refresh</button></header>
    {error && <div className="inline-error" role="alert">{error}<button className="secondary" onClick={() => void load()}>Try again</button></div>}
    {loading ? <div className="inline-loading" role="status">Loading usage, dashboard, and activity data…</div> : <>
      <div className="analytics-source-note">Values below come from the live usage, document dashboard, and activity APIs. No estimated or synthetic metrics are shown.</div>
      <section className="analytics-stats">
        <article className="panel"><Coins/><span>Recorded AI requests</span><strong>{formatNumber(usage?.total_requests ?? 0)}</strong><small>Usage API · {usage?.feature ?? 'all features'}</small></article>
        <article className="panel"><BarChart3/><span>Input tokens</span><strong>{formatNumber(usage?.tokens_input ?? 0)}</strong><small>Provider-reported usage</small></article>
        <article className="panel"><BarChart3/><span>Output tokens</span><strong>{formatNumber(usage?.tokens_output ?? 0)}</strong><small>Provider-reported usage</small></article>
        <article className="panel"><FileText/><span>Pages processed</span><strong>{formatNumber(statistics?.total_pages_processed ?? 0)}</strong><small>Document dashboard API</small></article>
        <article className="panel"><Activity/><span>Recorded provider cost</span><strong>{((usage?.cost_cents ?? 0) / 100).toLocaleString(undefined, { style: 'currency', currency: 'USD' })}</strong><small>Cost reported by usage API</small></article>
      </section>
      <section className="analytics-grid">
        <article className="panel"><div className="panel-header"><h2>Documents by category</h2><span>Dashboard API</span></div>{categories.length ? <div className="analytics-bars">{categories.map(([category, count]) => <div className="analytics-bar-row" key={category}><span>{category}</span><div className="analytics-bar-track"><span style={{ width: `${(count / maxCategory) * 100}%` }}/></div><strong>{formatNumber(count)}</strong></div>)}</div> : <Empty icon={<BarChart3/>} title="No category data" copy="The dashboard API has not recorded documents in a category yet."/>}</article>
        <article className="panel"><div className="panel-header"><h2>Recent activity</h2><span>Activity API</span></div>{activity.length ? <ol className="activity-list">{activity.map((item) => <li key={item.id}><span className="activity-marker"/><div><strong>{item.action.replace(/[._]/g, ' ')}</strong><small>{item.resource_type} · {new Date(item.created_at).toLocaleString()}</small></div></li>)}</ol> : <Empty icon={<Activity/>} title="No recorded activity" copy="Activity events will show here when available."/ >}</article>
      </section>
    </>}
  </div>
}
