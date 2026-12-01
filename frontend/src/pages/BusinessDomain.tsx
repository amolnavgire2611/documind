// Author: Amol Navgire
import { useEffect, useMemo, useState } from 'react'
import { FileText } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api, type DocumentItem, type ExtractionTemplate } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

const useCases: Record<string, string[]> = {
  Finance: ['Invoice Processing', 'Expense Review', 'Purchase Order Matching', 'Financial Document Extraction'],
  'Legal & Contracts': ['Contract Review', 'NDA Analysis', 'Clause Extraction', 'Contract Expiration Tracking'],
  'Human Resources': ['Resume Extraction', 'Employee Onboarding', 'HR Document Verification'],
  Procurement: ['Vendor Onboarding', 'Quotation Comparison', 'Purchase Approval'],
  Compliance: ['Policy Analysis', 'Compliance Evidence', 'Audit Documentation'],
  Operations: ['Work Order Processing', 'Inspection Review', 'Delivery Verification'],
  'Sales & Marketing': ['Lead Document Intake', 'Proposal Review', 'Marketing Asset Analysis'],
  'Healthcare Administration': ['Claims Intake', 'Medical Administration Review', 'Insurance Document Verification'],
  Manufacturing: ['Quality Report Processing', 'Work Order Extraction', 'Supplier Certificate Review'],
  Construction: ['Inspection Report Processing', 'Permit Review', 'Vendor Compliance'],
  Insurance: ['Claim Processing', 'Policy Review', 'Loss Document Extraction'],
  Logistics: ['Delivery Note Processing', 'Shipment Document Review', 'Freight Verification'],
  Education: ['Application Review', 'Research Paper Extraction', 'Enrollment Document Verification'],
  'IT & Technology': ['Security Policy Review', 'Vendor Assessment', 'Technical Document Extraction'],
  'Banking Administration': ['Financial Statement Review', 'KYC Document Intake', 'Audit Evidence Processing'],
}

export default function BusinessDomain({ domain }: { domain: string }) {
  const [templates, setTemplates] = useState<ExtractionTemplate[]>([])
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let mounted = true
    Promise.all([
      api.get<ExtractionTemplate[]>('/intelligence/templates'),
      api.get<DocumentItem[]>('/documents', { params: { page_size: 50 } }),
    ]).then(([templateResponse, documentResponse]) => {
      if (!mounted) return
      setTemplates(templateResponse.data)
      setDocuments(documentResponse.data)
    }).catch((err) => { if (mounted) setError(errorMessage(err, `Could not load ${domain}`)) })
      .finally(() => { if (mounted) setLoading(false) })
    return () => { mounted = false }
  }, [domain])

  const relevantTemplates = useMemo(() => {
    const words = domain.toLowerCase().split(/[^a-z]+/).filter(Boolean)
    return templates.filter((template) => {
      const category = `${template.document_category} ${template.name}`.toLowerCase()
      return words.some((word) => word.length > 2 && category.includes(word))
    })
  }, [templates, domain])

  const useCaseNames = useCases[domain] ?? useCases.Operations
  const recentDocuments = documents
    .filter((document) => document.category.toLowerCase().includes(domain.toLowerCase().split(/\s+/)[0]) || relevantTemplates.some((template) => template.document_category === document.category))
    .slice(0, 8)

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">BUSINESS DOMAIN</p><h1>{domain}</h1><p className="muted">Document operations available for this business function in your workspace.</p></div><Link className="primary" to="/automation/templates">Browse templates</Link></header>
    {error && <div className="inline-error" role="alert">{error}</div>}
    {loading ? <div className="inline-loading">Loading domain capabilities…</div> : <>
      <section className="automation-stats">
        <article className="panel"><strong>{relevantTemplates.filter((item) => item.is_active).length}</strong><span>Available templates</span></article>
        <article className="panel"><strong>{recentDocuments.filter((item) => item.status === 'COMPLETED').length}</strong><span>Recent processed</span></article>
        <article className="panel"><strong>{recentDocuments.filter((item) => item.status === 'FAILED').length}</strong><span>Documents needing attention</span></article>
        <article className="panel"><strong>{recentDocuments.length}</strong><span>Relevant documents</span></article>
    </section>
      <section className="domain-grid">
        <article className="panel"><div className="panel-header"><h2>Supported use cases</h2><span>Template-backed + planned</span></div>
          <div className="domain-usecases">{useCaseNames.map((name) => {
            const implemented = relevantTemplates.some((template) => `${template.name} ${template.document_category}`.toLowerCase().includes(name.toLowerCase().split(/\s+/)[0]))
            return <div key={name}><span className={`status ${implemented ? 'completed' : 'cancelled'}`}>{implemented ? 'Available' : 'Planned'}</span><strong>{name}</strong></div>
          })}</div>
        </article>
        <article className="panel"><div className="panel-header"><h2>Supported formats</h2><span>Existing ingestion</span></div><div className="domain-formats"><span>PDF</span><span>DOCX</span><span>XLSX</span><span>CSV</span><span>PPTX</span><span>TXT</span><span>Markdown</span><span>HTML</span></div></article>
      </section>
      <section className="panel domain-recent"><div className="panel-header"><h2>Relevant documents</h2><Link to="/documents">Open library</Link></div>
        {recentDocuments.length ? <div className="domain-document-list">{recentDocuments.map((document) => <Link key={document.id} to={`/documents?preview=${document.id}`}><strong>{document.title || document.original_filename}</strong><span className={`status ${document.status.toLowerCase()}`}>{document.status}</span></Link>)}</div> : <Empty icon={<FileText/>} title="No relevant documents" copy="Upload a document or configure a matching template for this domain."/>}
      </section>
    </>}
  </div>
}
