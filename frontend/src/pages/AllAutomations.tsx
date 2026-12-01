// Author: Amol Navgire
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type DocumentItem, type ExtractionTemplate } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function AllAutomations() {
  const [templates, setTemplates] = useState<ExtractionTemplate[]>([])
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let mounted = true
    Promise.all([
      api.get<ExtractionTemplate[]>('/intelligence/templates'),
      api.get<DocumentItem[]>('/documents', { params: { page_size: 100 } }),
    ]).then(([templateResponse, documentResponse]) => {
      if (!mounted) return
      setTemplates(templateResponse.data)
      setDocuments(documentResponse.data)
    }).catch((err) => { if (mounted) setError(errorMessage(err, 'Could not load automations')) })
      .finally(() => { if (mounted) setLoading(false) })
    return () => { mounted = false }
  }, [])

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">DOCUMENT AUTOMATION</p><h1>All Automations</h1><p className="muted">Configured extraction templates and real document processing status.</p></div><Link className="primary" to="/automation/templates">Manage templates</Link></header>
    {error && <div className="inline-error" role="alert">{error}</div>}
    {loading ? <div className="inline-loading">Loading automation configuration…</div> : <>
      <section className="automation-stats">
        <article className="panel"><strong>{templates.filter((item) => item.is_active).length}</strong><span>Active templates</span></article>
        <article className="panel"><strong>{templates.length}</strong><span>Configured templates</span></article>
        <article className="panel"><strong>{documents.filter((item) => item.status === 'COMPLETED').length}</strong><span>Processed documents</span></article>
        <article className="panel"><strong>{documents.filter((item) => item.status === 'FAILED').length}</strong><span>Failed documents</span></article>
      </section>
      {templates.length ? <section className="template-grid">{templates.map((template) => <article className="panel template-card" key={template.id}>
        <div className="template-title"><span className="file-icon"><WorkflowIcon/></span><div><h2>{template.name}</h2><small>{template.document_category}</small></div></div>
        <div className="template-status-row"><span className={`status ${template.is_active ? 'completed' : 'cancelled'}`}>{template.status}</span><span>{template.fields.length} extraction fields</span></div>
        <div className="template-actions"><Link className="secondary" to="/automation/templates">Configure</Link><Link className="secondary" to="/intelligence">View documents</Link></div>
      </article>)}</section> : <Empty icon={<WorkflowIcon/>} title="No configured automations" copy="Create an extraction template to define an organization automation."/>}
    </>}
  </div>
}

function WorkflowIcon() {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M8 8l8 8M18 6v4M6 18v-4"/></svg>
}
