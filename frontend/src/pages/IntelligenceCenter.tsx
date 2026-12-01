// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { BookOpen, Brain, RefreshCw, Save } from 'lucide-react'
import { Link } from 'react-router-dom'
import axios from 'axios'
import { api, type DocumentClassification, type DocumentExtraction, type DocumentItem } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function IntelligenceCenter() {
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [classifications, setClassifications] = useState<Record<string, DocumentClassification>>({})
  const [categories, setCategories] = useState<Record<string, string>>({})
  const [extractions, setExtractions] = useState<Record<string, DocumentExtraction[]>>({})
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get<DocumentItem[]>('/documents', { params: { status: 'COMPLETED', page_size: 100 } })
      setDocuments(data)
      const pairs = await Promise.all(data.map(async (document) => {
        try {
          const response = await api.get<DocumentClassification>(`/intelligence/documents/${document.id}/classification`)
          return [document.id, response.data] as const
        } catch (err) {
          if (axios.isAxiosError(err) && err.response?.status === 404) return null
          throw err
        }
      }))
      const loaded = Object.fromEntries(pairs.filter((pair): pair is readonly [string, DocumentClassification] => pair !== null))
      setClassifications(loaded)
      setCategories(Object.fromEntries(Object.entries(loaded).map(([id, classification]) => [id, classification.category])))
      const extractionPairs = await Promise.all(data.map(async (document) => {
        try {
          const response = await api.get<DocumentExtraction[]>(`/intelligence/documents/${document.id}/extractions`)
          return [document.id, response.data] as const
        } catch (err) {
          if (axios.isAxiosError(err) && err.response?.status === 404) return [document.id, []] as const
          throw err
        }
      }))
      setExtractions(Object.fromEntries(extractionPairs))
    } catch (err) {
      setError(errorMessage(err, 'Could not load document intelligence'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  async function classify(document: DocumentItem) {
    setBusy(document.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post<DocumentClassification>(`/intelligence/documents/${document.id}/classification`)
      setClassifications((current) => ({ ...current, [document.id]: data }))
      setCategories((current) => ({ ...current, [document.id]: data.category }))
      setNotice(`Classification generated for ${document.title || document.original_filename}.`)
    } catch (err) {
      setError(errorMessage(err, 'Could not classify this document'))
    } finally {
      setBusy('')
    }
  }

  async function saveCategory(documentId: string) {
    const current = classifications[documentId]
    if (!current) return
    setBusy(documentId)
    setError('')
    setNotice('')
    try {
      const { data } = await api.patch<DocumentClassification>(`/intelligence/documents/${documentId}/classification`, {
        category: categories[documentId]?.trim() || current.category,
        sensitivity: current.sensitivity,
        language: current.language,
        subtype: current.subtype,
        industry: current.industry,
        department: current.department,
        business_function: current.business_function,
      })
      setClassifications((items) => ({ ...items, [documentId]: data }))
      setCategories((items) => ({ ...items, [documentId]: data.category }))
      setNotice('Classification correction saved.')
    } catch (err) {
      setError(errorMessage(err, 'Could not save this classification'))
    } finally {
      setBusy('')
    }
  }

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">DOCUMENT INTELLIGENCE</p><h1>Intelligence Center</h1><p className="muted">Classify processed documents and review or correct their extracted metadata.</p></div><button className="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={16}/>Refresh</button></header>
    {error && <div className="inline-error" role="alert">{error}<button className="secondary" onClick={() => void load()}>Try again</button></div>}
    {notice && <p className="inline-success" role="status">{notice}</p>}
    {loading ? <div className="inline-loading" role="status">Loading processed documents and saved classifications…</div> : documents.length ? <div className="intelligence-list">{documents.map((document) => {
      const classification = classifications[document.id]
      return <article className="panel intelligence-card" key={document.id}>
        <div className="panel-header"><div><h2>{document.title || document.original_filename}</h2><small>{document.page_count} pages · {document.category}</small></div><span className="intelligence-confidence">{classification ? `${Math.round(classification.confidence * 100)}% confidence` : 'Not classified'}</span></div>
        {classification ? <div className="intelligence-details"><span><small>Type</small><strong>{classification.category}{classification.subtype ? ` · ${classification.subtype}` : ''}</strong></span><span><small>Sensitivity</small><strong>{classification.sensitivity}</strong></span><span><small>Language</small><strong>{classification.language}</strong></span><span><small>Source</small><strong>{classification.source}</strong></span></div> : <p className="muted">No classification is saved for this document yet.</p>}
        {extractions[document.id]?.length ? <div className="intelligence-extractions">
          <div className="section-heading"><div><p className="eyebrow">STRUCTURED FIELDS</p><h3>Saved extraction</h3></div><span className="intelligence-confidence">{Math.round(extractions[document.id][0].confidence * 100)}% confidence</span></div>
          {Object.entries(extractions[document.id][0].fields).map(([key, value]) => {
            const evidence = extractions[document.id][0].source_evidence[key] as { quote?: string; method?: string } | undefined
            return <div className="intelligence-field" key={key}><span><small>{key.replace(/_/g, ' ')}</small><strong>{value == null ? 'Not found' : String(value)}</strong></span>{evidence?.quote ? <button className="evidence-link" onClick={() => window.open(`/documents?preview=${document.id}`, '_blank', 'noopener,noreferrer')}>Evidence: “{evidence.quote}”</button> : <small className="muted">No source evidence</small>}</div>
          })}
        </div> : <p className="muted intelligence-extraction-empty">No saved extraction exists. Create and run a template from the Template Gallery.</p>}
        {classification && <label className="form-field">Category<input value={categories[document.id] ?? ''} maxLength={100} onChange={(event) => setCategories((current) => ({ ...current, [document.id]: event.target.value }))}/></label>}
        <div className="intelligence-actions">
          {classification ? <button className="secondary" onClick={() => void saveCategory(document.id)} disabled={busy === document.id || !categories[document.id]?.trim()}><Save size={15}/>Save correction</button> : <button className="primary" onClick={() => void classify(document)} disabled={busy === document.id}>{busy === document.id ? 'Classifying…' : <><Brain size={15}/>Classify document</>}</button>}
          <Link className="text-link" to={`/documents?preview=${document.id}`}>Open source</Link>
        </div>
      </article>
    })}</div> : <Empty icon={<BookOpen/>} title="No processed documents yet" copy="Upload documents and wait for processing to finish before classifying them."/>}
  </div>
}
