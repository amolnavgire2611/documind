// Author: Amol Navgire
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ChevronRight, FileText, Search } from 'lucide-react'
import { api, type DocumentItem, type SearchResult } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function GlobalSearch() {
  const navigate = useNavigate()
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [query, setQuery] = useState('')
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [results, setResults] = useState<SearchResult[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [embeddingProvider, setEmbeddingProvider] = useState('')

  useEffect(() => {
    api.get<DocumentItem[]>('/documents', { params: { page_size: 100 } })
      .then(({ data }) => setDocuments(data))
      .catch((err: unknown) => setError(errorMessage(err, 'Could not load your document library')))
    api.get<{ embedding_provider: string }>('/health')
      .then(({ data }) => setEmbeddingProvider(data.embedding_provider))
      .catch((err: unknown) => console.warn('Could not read the configured embedding provider', err))
  }, [])

  useEffect(() => {
    const value = query.trim()
    if (value.length < 2) { setResults([]); setLoading(false); return }
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setLoading(true)
      api.post<SearchResult[]>('/search', {
        query: value,
        top_k: 10,
        document_ids: selectedIds.length ? selectedIds : null,
      }, { signal: controller.signal }).then(({ data }) => {
        setResults(data)
        setError('')
      }).catch((err: unknown) => {
        if (!controller.signal.aborted) setError(errorMessage(err, 'Search could not be completed'))
      }).finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    }, 300)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [query, selectedIds])

  const highlight = (text: string) => {
    const term = query.trim().split(/\s+/)[0]
    const index = term ? text.toLowerCase().indexOf(term.toLowerCase()) : -1
    if (index < 0) return text
    return <>{text.slice(0, index)}<mark>{text.slice(index, index + term.length)}</mark>{text.slice(index + term.length)}</>
  }

  return <div className="page search-page dm-page dm-search-page">
    <header className="page-header"><div><p className="eyebrow">YOUR KNOWLEDGE BASE</p><h1>Search</h1><p className="muted">Find passages across your documents using the configured retrieval providers.</p></div></header>
    {embeddingProvider === 'mock' && <div className="mock-provider-notice" role="note">Development mock embeddings are active. Similarity results are deterministic test results, not semantic search.</div>}
    <div className="global-search-field"><Search size={20}/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search document content..." aria-label="Search document content" autoFocus /></div>
    {documents.length > 0 && <details className="search-scope"><summary>Search scope · {selectedIds.length ? `${selectedIds.length} selected` : 'All documents'}</summary><div>{documents.map((doc) => <label key={doc.id}><input type="checkbox" checked={selectedIds.includes(doc.id)} onChange={() => setSelectedIds((ids) => ids.includes(doc.id) ? ids.filter((id) => id !== doc.id) : [...ids, doc.id])}/><span>{doc.original_filename}</span></label>)}</div></details>}
    {error && <div className="inline-error" role="alert">{error}</div>}
    <section className="search-results" aria-live="polite">
      {loading && Array.from({ length: 3 }, (_, index) => <div className="result-skeleton" key={index}/>) }
      {!loading && query.trim().length < 2 && <Empty icon={<Search/>} title="Search your sources" copy="Enter at least two characters to search extracted document content."/>}
      {!loading && query.trim().length >= 2 && !results.length && !error && <Empty icon={<FileText/>} title="No matching passages" copy="Try different wording or choose a wider document scope."/>}
      {!loading && results.map((result) => <button className="search-result" key={result.chunk_id} onClick={() => navigate(`/documents?preview=${result.document_id}&page=${result.page_numbers[0] ?? 1}`)}>
        <span className="result-source"><FileText size={15}/>{result.document_name}<span>Page {result.page_numbers.join(', ')}</span></span>
        <span className="result-snippet">{highlight(result.text)}</span>
        <span className="result-open">Open source <ChevronRight size={15}/></span>
      </button>)}
    </section>
  </div>
}
