// Author: Amol Navgire
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { BarChart3, ChevronLeft, ChevronRight, Download, FileJson, FileSpreadsheet, FileText, Grid2X2, List, Pencil, Printer, Search, Sparkles, Square, Trash2, Upload, X } from 'lucide-react'
import axios from 'axios'
import { api, getAccessibleWorkspaces, type DocumentAnalysis, type DocumentCollection, type DocumentItem, type Workspace } from '../api'
import { ConfirmDialog, DocumentRow, Empty, Toast } from '../components/ui'
import { errorMessage } from '../utils/errors'

function csvCell(value: string) {
  const safe = /^[\s]*[=+\-@]/.test(value) ? `'${value}` : value
  return `"${safe.replaceAll('"', '""')}"`
}

function highlightedText(text: string, query: string): ReactNode {
  const value = query.trim()
  if (!value) return text
  const escaped = value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const matcher = new RegExp(`(${escaped})`, 'ig')
  return text.split(matcher).map((part, index) => part.toLowerCase() === value.toLowerCase() ? <mark key={index}>{part}</mark> : part)
}

export default function Documents() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [uploading, setUploading] = useState(false)
  const [maxUploadSizeMb, setMaxUploadSizeMb] = useState(25)
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [uploadWorkspace, setUploadWorkspace] = useState(() => localStorage.getItem('documind.uploadWorkspace') || '')
  const [progress, setProgress] = useState(0)
  const [uploadFilename, setUploadFilename] = useState('')
  const uploadController = useRef<AbortController | null>(null)
  const reloadDocuments = useRef<() => Promise<void>>(async () => {})
  const autoRetriedQueueFailures = useRef(new Set<string>())
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [typeFilter, setTypeFilter] = useState('ALL')
  const [categoryFilter, setCategoryFilter] = useState(() => searchParams.get('category') || 'ALL')
  const [folderFilter, setFolderFilter] = useState(() => searchParams.get('folder') || '')
  const [folderName, setFolderName] = useState('')
  const [categoryOptions, setCategoryOptions] = useState<string[]>([])
  const [tagFilter, setTagFilter] = useState('ALL')
  const [tagOptions, setTagOptions] = useState<string[]>([])
  const [createdAfter, setCreatedAfter] = useState('')
  const [createdBefore, setCreatedBefore] = useState('')
  const [sortBy, setSortBy] = useState('created_at')
  const [sortOrder, setSortOrder] = useState('desc')
  const [page, setPage] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [deleteId, setDeleteId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [preview, setPreview] = useState<{ doc: DocumentItem; url: string; pages?: { page_number: number; text: string }[] } | null>(null)
  const previewRequestId = useRef<string | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewSearch, setPreviewSearch] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const [bulkDeleting, setBulkDeleting] = useState(false)
  const [bulkDownloading, setBulkDownloading] = useState(false)
  const [viewMode, setViewMode] = useState<'list' | 'grid'>(() => localStorage.getItem('documind.documentView') === 'grid' ? 'grid' : 'list')
  const [analysis, setAnalysis] = useState<DocumentAnalysis | null>(null)
  const [analysisLoading, setAnalysisLoading] = useState(false)
  const [trash, setTrash] = useState<DocumentItem[]>([])
  const [showTrash, setShowTrash] = useState(false)
  const [editing, setEditing] = useState<DocumentItem | null>(null)
  const [editTitle, setEditTitle] = useState('')
  const [editCategory, setEditCategory] = useState('General')
  const [editTags, setEditTags] = useState('')
  const fileInput = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    api.get<{ max_upload_size_mb: number }>('/documents/limits')
      .then(({ data }) => setMaxUploadSizeMb(data.max_upload_size_mb))
      .catch((err: unknown) => console.warn('Could not load upload limits', err))
  }, [])

  useEffect(() => {
    getAccessibleWorkspaces().then((available) => {
      setWorkspaces(available)
      if (uploadWorkspace && !available.some((workspace) => workspace.id === uploadWorkspace)) {
        setUploadWorkspace('')
        localStorage.removeItem('documind.uploadWorkspace')
      }
    }).catch((err: unknown) => console.warn('Could not load upload workspaces', err))
  }, [])

  useEffect(() => {
    api.get<string[]>('/documents/categories')
      .then(({ data }) => setCategoryOptions(data))
      .catch((err: unknown) => console.warn('Could not load document categories', err))
    api.get<string[]>('/documents/tags')
      .then(({ data }) => setTagOptions(data))
      .catch((err: unknown) => console.warn('Could not load document tags', err))
  }, [])

  useEffect(() => {
    if (!folderFilter) {
      setFolderName('')
      return
    }
    api.get<DocumentCollection[]>('/documents/folders')
      .then(({ data }) => setFolderName(data.find((folder) => folder.id === folderFilter)?.name || 'Collection'))
      .catch((err: unknown) => console.warn('Could not load collection details', err))
  }, [folderFilter])

  async function load() {
    setLoading(true)
    try {
      const { data, headers } = await api.get<DocumentItem[]>('/documents', {
        params: {
          page,
          page_size: 20,
          search: query.trim() || undefined,
          status: statusFilter === 'ALL' ? undefined : statusFilter,
          category: categoryFilter === 'ALL' ? undefined : categoryFilter,
          folder_id: folderFilter || undefined,
          tag: tagFilter === 'ALL' ? undefined : tagFilter,
          mime_type: typeFilter === 'ALL' ? undefined : typeFilter,
          created_after: createdAfter || undefined,
          created_before: createdBefore || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
        },
      })
      setDocuments(data)
      setTotalCount(Number(headers['x-total-count'] ?? data.length))
      setError('')
    } catch (err) {
      setError(errorMessage(err, 'Could not load documents'))
    } finally {
      setLoading(false)
    }
  }
  reloadDocuments.current = load
  useEffect(() => {
    const timer = window.setTimeout(() => { void load() }, 250)
    return () => window.clearTimeout(timer)
  }, [query, statusFilter, typeFilter, categoryFilter, tagFilter, folderFilter, createdAfter, createdBefore, sortBy, sortOrder, page])

  useEffect(() => {
    const hasActiveProcessing = documents.some((doc) => ['UPLOADED', 'QUEUED', 'PROCESSING'].includes(doc.status))
    if (!hasActiveProcessing || showTrash) return
    const interval = window.setInterval(() => { void reloadDocuments.current() }, 2000)
    return () => window.clearInterval(interval)
  }, [documents, showTrash])

  useEffect(() => {
    const previewId = searchParams.get('preview')
    if (!previewId || preview?.doc.id === previewId || previewRequestId.current === previewId) return
    previewRequestId.current = previewId
    const doc = documents.find((item) => item.id === previewId)
    if (doc) {
      void openPreview(doc)
      return
    }
    let mounted = true
    api.get<DocumentItem>(`/documents/${previewId}`).then(({ data }) => {
      if (mounted) void openPreview(data)
    }).catch((err: unknown) => {
      if (mounted) setError(errorMessage(err, 'Could not find the requested document'))
    })
    return () => { mounted = false }
  }, [searchParams, documents, preview?.doc.id])

  async function upload(files?: File[]) {
    if (!files?.length) return
    const allowed = ['.pdf', '.txt', '.docx', '.xlsx', '.csv', '.pptx', '.md', '.markdown', '.html', '.htm']
    const maxBytes = maxUploadSizeMb * 1024 * 1024
    const invalid = files.find((file) => !allowed.some((suffix) => file.name.toLowerCase().endsWith(suffix)) || file.size > maxBytes)
    if (invalid) {
      setError(invalid.size > maxBytes ? `${invalid.name} exceeds the ${maxUploadSizeMb} MB upload limit` : `${invalid.name} is not a supported document format`)
      return
    }
    setUploading(true)
    setProgress(0)
    setError('')
    setSuccess('')
    let uploaded = 0
    let cancelled = false
    const failures: string[] = []
    for (const file of files) {
      const controller = new AbortController()
      uploadController.current = controller
      setUploadFilename(file.name)
      const form = new FormData()
      form.append('file', file)
      if (uploadWorkspace) form.append('workspace_id', uploadWorkspace)
      try {
        await api.post('/documents', form, {
          signal: controller.signal,
          onUploadProgress: (event) => setProgress(event.total ? Math.round((event.loaded / event.total) * 100) : 0),
        })
        uploaded += 1
      } catch (err) {
        if (axios.isCancel(err) || controller.signal.aborted) {
          cancelled = true
          break
        }
        failures.push(`${file.name}: ${errorMessage(err, 'upload failed')}`)
      }
    }
    uploadController.current = null
    await load()
    if (uploaded) setSuccess(`${uploaded} document${uploaded === 1 ? '' : 's'} uploaded and queued for processing`)
    if (failures.length) setError(failures.join(' · '))
    else if (cancelled) setError(`Upload cancelled${uploaded ? ` after ${uploaded} file${uploaded === 1 ? '' : 's'}` : ''}`)
    setUploading(false)
    setProgress(0)
    setUploadFilename('')
  }

  async function remove() {
    if (!deleteId) return
    setDeleting(true)
    try { await api.delete(`/documents/${deleteId}`); setDeleteId(null); await load(); setSuccess('Document deleted') }
    catch (err) { setError(errorMessage(err, 'Could not delete document')) }
    finally { setDeleting(false) }
  }

  async function loadTrash() {
    try { const { data } = await api.get('/documents/trash'); setTrash(data) }
    catch (err) { setError(errorMessage(err, 'Could not load trash')) }
  }

  async function restoreDocument(doc: DocumentItem) {
    try { await api.post(`/documents/${doc.id}/restore`); await load(); await loadTrash(); setSuccess('Document restored') }
    catch (err) { setError(errorMessage(err, 'Could not restore document')) }
  }

  async function purgeDocument(doc: DocumentItem) {
    try { await api.delete(`/documents/${doc.id}/purge`); await loadTrash(); setSuccess('Document permanently deleted') }
    catch (err) { setError(errorMessage(err, 'Could not permanently delete document')) }
  }

  function startEditing(doc: DocumentItem) {
    setEditing(doc); setEditTitle(doc.title || doc.original_filename); setEditCategory(doc.category || 'General'); setEditTags(doc.tags?.join(', ') || '')
  }

  async function saveEditing() {
    if (!editing) return
    try {
      await api.patch(`/documents/${editing.id}`, { title: editTitle.trim(), category: editCategory.trim(), tags: editTags.split(',').map((tag) => tag.trim()).filter(Boolean) })
      setEditing(null); await load(); setSuccess('Document metadata updated')
    } catch (err) { setError(errorMessage(err, 'Could not update document metadata')) }
  }

  async function openPreview(doc: DocumentItem) {
    setPreviewLoading(true); setError(''); setPreviewSearch('')
    try {
      if (doc.mime_type !== 'application/pdf') {
        const { data } = await api.get<{ pages: { page_number: number; text: string }[] }>(`/documents/${doc.id}/text`)
        if (preview?.url) URL.revokeObjectURL(preview.url)
        setPreview({ doc, url: '', pages: data.pages })
        return
      }
      const [response, textResponse] = await Promise.all([
        api.get(`/documents/${doc.id}/preview`, { responseType: 'blob' }),
        api.get<{ pages: { page_number: number; text: string }[] }>(`/documents/${doc.id}/text`).catch(() => null),
      ])
      const url = URL.createObjectURL(response.data)
      if (preview) URL.revokeObjectURL(preview.url)
      setPreview({ doc, url, pages: textResponse?.data.pages ?? [] })
    } catch (err) { setError(errorMessage(err, 'Could not open document preview')) }
    finally { setPreviewLoading(false) }
  }

  async function download(doc: DocumentItem) {
    try {
      const response = await api.get(`/documents/${doc.id}/download`, { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = doc.original_filename; anchor.click(); URL.revokeObjectURL(url)
    } catch (err) { setError(errorMessage(err, 'Could not download document')) }
  }

  async function toggleFavorite(doc: DocumentItem) {
    try {
      await api.patch(`/documents/${doc.id}`, { is_favorite: !doc.is_favorite })
      await load()
      setSuccess(doc.is_favorite ? 'Removed from favorites' : 'Added to favorites')
    } catch (err) { setError(errorMessage(err, 'Could not update favorite')) }
  }

  async function bulkDelete() {
    if (!selected.length) return
    const deletedCount = selected.length
    setBulkDeleting(true)
    try {
      await api.post('/documents/bulk/delete', { document_ids: selected })
      setSelected([]); await load(); setSuccess(`${deletedCount} document${deletedCount === 1 ? '' : 's'} deleted`)
    } catch (err) { setError(errorMessage(err, 'Could not delete selected documents')) }
    finally { setBulkDeleting(false) }
  }

  async function bulkDownload() {
    if (!selected.length) return
    setBulkDownloading(true)
    try {
      const response = await api.post('/documents/bulk/download', { document_ids: selected }, { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'documind-documents.zip'; anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      setSuccess(`Downloaded ${selected.length} documents`)
    } catch (err) { setError(errorMessage(err, 'Could not download selected documents')) }
    finally { setBulkDownloading(false) }
  }

  async function exportExtractedText(doc: DocumentItem, format: 'json' | 'csv') {
    try {
      const { data } = await api.get<{ original_filename: string; pages: { page_number: number; text: string }[] }>(`/documents/${doc.id}/text`)
      if (format === 'json') {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
        const url = URL.createObjectURL(blob)
        const anchor = document.createElement('a'); anchor.href = url; anchor.download = `${doc.original_filename}.json`; anchor.click()
        window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      } else {
        const csv = ['page_number,text', ...data.pages.map((page) => `${page.page_number},${csvCell(page.text)}`)].join('\r\n')
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
        const url = URL.createObjectURL(blob)
        const anchor = document.createElement('a'); anchor.href = url; anchor.download = `${doc.original_filename}.csv`; anchor.click()
        window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      }
      setSuccess(`Extracted text exported as ${format.toUpperCase()}`)
    } catch (err) { setError(errorMessage(err, 'Could not export extracted text')) }
  }

  async function printExtractedText(doc: DocumentItem) {
    const printWindow = window.open('', '_blank')
    if (!printWindow) { setError('Allow pop-ups to print extracted text to PDF.'); return }
    try {
      const { data } = await api.get<{ original_filename: string; pages: { page_number: number; text: string }[] }>(`/documents/${doc.id}/text`)
      const pageDocument = printWindow.document
      pageDocument.title = `${data.original_filename} · Extracted text`
      const style = pageDocument.createElement('style')
      style.textContent = 'body{font:14px/1.6 system-ui,sans-serif;color:#18251f;max-width:800px;margin:40px auto;padding:0 24px}h1{font-size:24px}section{break-inside:avoid;margin:28px 0}pre{font:12px/1.65 system-ui,sans-serif;white-space:pre-wrap;overflow-wrap:anywhere}@media print{body{margin:0 auto}}'
      pageDocument.head.append(style)
      pageDocument.body.replaceChildren()
      const heading = pageDocument.createElement('h1'); heading.textContent = data.original_filename; pageDocument.body.append(heading)
      for (const page of data.pages) {
        const section = pageDocument.createElement('section')
        const pageHeading = pageDocument.createElement('h2'); pageHeading.textContent = `Page ${page.page_number}`
        const text = pageDocument.createElement('pre'); text.textContent = page.text
        section.append(pageHeading, text); pageDocument.body.append(section)
      }
      printWindow.focus()
      window.setTimeout(() => printWindow.print(), 250)
    } catch (err) { printWindow.close(); setError(errorMessage(err, 'Could not prepare the print view')) }
  }

  async function retryDocument(doc: DocumentItem) {
    try {
      await api.post(`/documents/${doc.id}/retry`)
      await load()
      setSuccess(`Processing restarted for ${doc.original_filename}`)
    } catch (err) { setError(errorMessage(err, 'Could not retry document processing')) }
  }

  useEffect(() => {
    const queueFailures = documents.filter((doc) =>
      doc.status === 'FAILED' && doc.processing_error?.startsWith('The processing queue is unavailable'),
    )
    for (const doc of queueFailures) {
      if (autoRetriedQueueFailures.current.has(doc.id)) continue
      autoRetriedQueueFailures.current.add(doc.id)
      void retryDocument(doc)
    }
  }, [documents])

  async function openAnalysis(doc: DocumentItem) {
    setAnalysisLoading(true); setAnalysis(null)
    try {
      const existing = await api.get(`/documents/${doc.id}/analysis`)
      if (existing.data?.length) setAnalysis(existing.data[0].content)
      else {
        const generated = await api.post(`/documents/${doc.id}/analysis`)
        setAnalysis(generated.data.content)
      }
    } catch (err) { setError(errorMessage(err, 'Could not analyze document')) }
    finally { setAnalysisLoading(false) }
  }

  function closePreview() {
    if (preview) URL.revokeObjectURL(preview.url)
    previewRequestId.current = null
    setPreview(null)
    setPreviewSearch('')
    if (searchParams.has('preview')) {
      searchParams.delete('preview')
      setSearchParams(searchParams)
    }
  }

  function movePreviewPage(change: number) {
    if (!preview) return
    const current = Math.max(1, Number(searchParams.get('page') || 1))
    const next = Math.max(1, Math.min(preview.doc.page_count || 1, current + change))
    const params = new URLSearchParams(searchParams)
    if (next === 1) params.delete('page')
    else params.set('page', String(next))
    setSearchParams(params)
  }

  const pageCount = Math.max(1, Math.ceil(totalCount / 20))
  const requestedPreviewPage = Number(searchParams.get('page') || 1)
  const previewPage = Math.max(1, Math.min(preview?.doc.page_count || 1, Number.isFinite(requestedPreviewPage) ? requestedPreviewPage : 1))
  const matchingPreviewPages = preview?.pages?.filter((page) => !previewSearch.trim() || page.text.toLocaleLowerCase().includes(previewSearch.trim().toLocaleLowerCase())) ?? []

  return <div className="page documents-page dm-page dm-documents-page">
    <header className="dm-page-heading dm-documents-heading">
      <div><p className="eyebrow">DOCUMENT WORKSPACE</p><h1>{showTrash ? 'Recently deleted' : 'Documents'}</h1><p className="muted">{showTrash ? 'Restore documents or permanently remove them from your account.' : 'Upload, classify, organize, search, and review your source files.'}</p></div>
      <div className="page-header-actions">
        {!showTrash && <button className="primary" onClick={() => fileInput.current?.click()}><Upload size={16}/>Upload documents</button>}
        <button className="secondary" onClick={() => { const next = !showTrash; setShowTrash(next); if (next) void loadTrash() }}>{showTrash ? 'Back to library' : 'View trash'}</button>
      </div>
    </header>
    {!showTrash && <section className="knowledge-summary document-summary" aria-label="Document summary">
      <article><FileText size={18}/><strong>{totalCount}</strong><span>Documents in view</span></article>
      <article><Sparkles size={18}/><strong>{documents.filter((document) => document.status === 'COMPLETED').length}</strong><span>Ready to analyze</span></article>
      <article><BarChart3 size={18}/><strong>{documents.filter((document) => ['UPLOADED','QUEUED','PROCESSING'].includes(document.status)).length}</strong><span>Processing now</span></article>
    </section>}
    <section className="dm-document-intake" aria-label="Add documents">
    {workspaces.length > 0 && !showTrash && <label className="upload-destination">Save new uploads to<select value={uploadWorkspace} onChange={(event) => { setUploadWorkspace(event.target.value); if (event.target.value) localStorage.setItem('documind.uploadWorkspace', event.target.value); else localStorage.removeItem('documind.uploadWorkspace') }}><option value="">Personal library</option>{workspaces.map((workspace) => <option key={workspace.id} value={workspace.id}>{workspace.organization_name} · {workspace.name}</option>)}</select></label>}
    <div className="upload-zone-row">
      <label className="dropzone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); void upload(Array.from(event.dataTransfer.files)) }}>
        <input ref={fileInput} type="file" multiple accept="application/pdf,.pdf,text/plain,.txt,application/vnd.openxmlformats-officedocument.wordprocessingml.document,.docx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,.xlsx,text/csv,.csv,application/vnd.openxmlformats-officedocument.presentationml.presentation,.pptx,text/markdown,.md,.markdown,text/html,.html,.htm" onChange={(event) => { void upload(Array.from(event.target.files ?? [])); event.currentTarget.value = '' }} disabled={uploading} />
        <Upload size={24}/><strong>{uploading ? `Uploading ${uploadFilename} · ${progress}%` : 'Drop files here or browse'}</strong><small>PDF, TXT, DOCX · Up to {maxUploadSizeMb} MB per file · Multiple files supported</small>
        {uploading && <div className="upload-progress"><span style={{ width: `${progress}%` }}/></div>}
      </label>
      {uploading && <button className="secondary cancel-upload" onClick={() => uploadController.current?.abort()}><Square size={14}/>Cancel upload</button>}
    </div>
    <Toast message={error} tone="error" onClose={() => setError('')} />
    <Toast message={success} tone="success" onClose={() => setSuccess('')} />
    {!showTrash && !loading && documents.length > 0 && <section className="recent-documents" aria-label="Recent documents">
      <div className="section-heading"><div><p className="eyebrow">RECENT</p><h2>Latest activity</h2></div><button className="text-button" onClick={() => { setSortBy('created_at'); setSortOrder('desc'); setPage(1) }}>View newest first</button></div>
      <div className="recent-document-grid">
        {documents.slice(0, 4).map((doc) => <button className="recent-document-card" key={doc.id} onClick={() => doc.status === 'COMPLETED' ? openPreview(doc) : undefined} disabled={doc.status !== 'COMPLETED'}>
          <span className="recent-file-icon"><FileText size={18}/></span>
          <span className="recent-document-copy"><strong>{doc.title || doc.original_filename}</strong><small>{doc.category} · {doc.page_count} pages</small></span>
          <span className={`status ${doc.status.toLowerCase()}`}>{doc.status}</span>
        </button>)}
      </div>
    </section>}
    </section>
    <section className={`panel document-list${viewMode === 'grid' ? ' grid' : ''}`}>
      {folderFilter && <div className="active-filter"><span>Collection: <strong>{folderName || 'Collection'}</strong></span><button className="icon-button" title="Clear collection filter" onClick={() => { setFolderFilter(''); setPage(1); searchParams.delete('folder'); setSearchParams(searchParams) }}><X size={15}/></button></div>}
      <div className="document-toolbar">
        <div className="search-field"><Search size={16}/><input value={query} onChange={(event) => { setQuery(event.target.value); setPage(1) }} placeholder="Search documents" aria-label="Search documents"/></div>
        <select value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); setPage(1) }} aria-label="Filter document status"><option value="ALL">All statuses</option><option value="QUEUED">Queued</option><option value="PROCESSING">Processing</option><option value="COMPLETED">Completed</option><option value="FAILED">Failed</option><option value="CANCELLED">Cancelled</option></select>
        <select value={typeFilter} onChange={(event) => { setTypeFilter(event.target.value); setPage(1) }} aria-label="Filter file type"><option value="ALL">All file types</option><option value="application/pdf">PDF</option><option value="text/plain">TXT</option><option value="application/vnd.openxmlformats-officedocument.wordprocessingml.document">DOCX</option></select>
        <select value={categoryFilter} onChange={(event) => { setCategoryFilter(event.target.value); setPage(1) }} aria-label="Filter category"><option value="ALL">All categories</option>{categoryOptions.map((category) => <option key={category} value={category}>{category}</option>)}</select>
        <select value={tagFilter} onChange={(event) => { setTagFilter(event.target.value); setPage(1) }} aria-label="Filter document tag"><option value="ALL">All tags</option>{tagOptions.map((tag) => <option key={tag} value={tag}>{tag}</option>)}</select>
        <label className="date-filter">From<input type="date" value={createdAfter} onChange={(event) => { setCreatedAfter(event.target.value); setPage(1) }}/></label>
        <label className="date-filter">To<input type="date" value={createdBefore} onChange={(event) => { setCreatedBefore(event.target.value); setPage(1) }}/></label>
        <select value={sortBy} onChange={(event) => { setSortBy(event.target.value); setPage(1) }} aria-label="Sort documents"><option value="created_at">Upload date</option><option value="original_filename">Name</option><option value="file_size">File size</option><option value="status">Status</option></select>
        <button className="secondary sort-direction" onClick={() => { setSortOrder((order) => order === 'desc' ? 'asc' : 'desc'); setPage(1) }} aria-label={`Sort ${sortOrder === 'desc' ? 'ascending' : 'descending'}`}>{sortOrder === 'desc' ? 'Newest first' : 'Oldest first'}</button>
        <div className="view-toggle" role="group" aria-label="Document layout"><button className="icon-button" aria-label="List view" aria-pressed={viewMode === 'list'} onClick={() => { setViewMode('list'); localStorage.setItem('documind.documentView', 'list') }}><List size={16}/></button><button className="icon-button" aria-label="Grid view" aria-pressed={viewMode === 'grid'} onClick={() => { setViewMode('grid'); localStorage.setItem('documind.documentView', 'grid') }}><Grid2X2 size={16}/></button></div>
      </div>
      <div className="panel-header"><h2>{showTrash ? 'Recently deleted' : 'All documents'}</h2><span>{showTrash ? trash.length : totalCount}</span></div>
      {previewLoading && <div className="inline-loading">Opening preview...</div>}
      {selected.length > 0 && <div className="bulk-bar"><strong>{selected.length} selected</strong><button className="secondary" onClick={() => void bulkDownload()} disabled={bulkDownloading}>{bulkDownloading ? 'Preparing ZIP...' : <><Download size={14}/>Download selected</>}</button><button className="danger" onClick={bulkDelete} disabled={bulkDeleting}>{bulkDeleting ? 'Deleting...' : 'Delete selected'}</button><button className="secondary" onClick={() => setSelected([])}>Clear</button></div>}
      {showTrash ? (trash.length ? trash.map((doc) => <article className="document-row" key={doc.id}><div className="file-icon"><FileText size={20}/></div><div className="document-main"><strong>{doc.original_filename}</strong><small>In trash · {doc.category} · {(doc.file_size / 1024 / 1024).toFixed(2)} MB</small></div><button className="secondary" onClick={() => restoreDocument(doc)}>Restore</button><button className="danger" onClick={() => purgeDocument(doc)}>Delete permanently</button></article>) : <Empty icon={<Trash2 />} title="Trash is empty" copy="Deleted documents will appear here." />) : (loading ? Array.from({ length: 4 }, (_, index) => <div className="document-skeleton" key={index}/>) : documents.length ? documents.map((doc) => <div key={doc.id} className="document-row-wrap"><DocumentRow doc={doc} selected={selected.includes(doc.id)} onDelete={(id) => setDeleteId(id)} onView={openPreview} onRetry={retryDocument} onToggleFavorite={toggleFavorite} onSelect={(id) => setSelected((items) => items.includes(id) ? items.filter((item) => item !== id) : [...items, id])}/><button className="icon-button metadata-edit" title="Edit metadata" onClick={() => startEditing(doc)}><Pencil size={15}/></button></div>) : <Empty icon={<FileText />} title="No documents found" copy={query || statusFilter !== 'ALL' || typeFilter !== 'ALL' || categoryFilter !== 'ALL' || tagFilter !== 'ALL' ? 'Try changing the search or filter.' : 'Upload your first document above.'} />)}
      {!showTrash && totalCount > 20 && <div className="pagination"><span>Page {page} of {pageCount}</span><div><button className="secondary" aria-label="Previous page" disabled={page <= 1} onClick={() => setPage((value) => Math.max(1, value - 1))}><ChevronLeft size={16}/></button><button className="secondary" aria-label="Next page" disabled={page >= pageCount} onClick={() => setPage((value) => Math.min(pageCount, value + 1))}><ChevronRight size={16}/></button></div></div>}
    </section>
    <ConfirmDialog open={Boolean(deleteId)} title="Delete document?" description="This removes the PDF and its extracted text, chunks, embeddings, and processing data." confirmLabel="Delete document" busy={deleting} onCancel={() => setDeleteId(null)} onConfirm={remove}/>
    {editing && <div className="modal-backdrop" role="presentation"><section className="confirm-dialog" role="dialog" aria-modal="true" aria-label="Edit document metadata"><h2>Edit document</h2><div className="metadata-form"><label>Title<input value={editTitle} onChange={(event) => setEditTitle(event.target.value)}/></label><label>Category<input value={editCategory} onChange={(event) => setEditCategory(event.target.value)}/></label><label>Tags<input value={editTags} onChange={(event) => setEditTags(event.target.value)} placeholder="finance, contract"/></label></div><div className="dialog-actions"><button className="secondary" onClick={() => setEditing(null)}>Cancel</button><button className="primary" onClick={saveEditing}>Save</button></div></section></div>}
    {preview && <div className="modal-backdrop" role="presentation"><section className="preview-dialog" role="dialog" aria-modal="true" aria-label="Document preview">
      <header><div><p className="eyebrow">DOCUMENT PREVIEW</p><h2>{preview.doc.title || preview.doc.original_filename}</h2><small>{preview.doc.original_filename} · {preview.doc.category} · {preview.doc.page_count} pages · {(preview.doc.file_size / 1024 / 1024).toFixed(2)} MB</small></div>{preview.doc.mime_type === 'application/pdf' && <div className="preview-page-nav"><button className="icon-button" title="Previous page" aria-label="Previous page" disabled={previewPage <= 1} onClick={() => movePreviewPage(-1)}><ChevronLeft size={15}/></button><span>Page {previewPage} / {preview.doc.page_count}</span><button className="icon-button" title="Next page" aria-label="Next page" disabled={previewPage >= preview.doc.page_count} onClick={() => movePreviewPage(1)}><ChevronRight size={15}/></button></div>}<div className="preview-actions"><button className="icon-button" title="Open AI Studio for this document" onClick={() => navigate(`/studio?document=${preview.doc.id}`)}><Sparkles size={16}/></button><button className="icon-button" title="Export extracted text as JSON" onClick={() => void exportExtractedText(preview.doc, 'json')}><FileJson size={16}/></button><button className="icon-button" title="Export extracted text as CSV" onClick={() => void exportExtractedText(preview.doc, 'csv')}><FileSpreadsheet size={16}/></button><button className="icon-button" title="Print extracted text to PDF" onClick={() => void printExtractedText(preview.doc)}><Printer size={16}/></button><button className="icon-button" title="Show local text insights" onClick={() => openAnalysis(preview.doc)}><BarChart3 size={17}/></button><button className="icon-button" title="Download original document" onClick={() => download(preview.doc)}><Download size={17}/></button><button className="icon-button" title="Close preview" onClick={closePreview}><X size={18}/></button></div></header>
      {preview.doc.mime_type !== 'application/pdf' && <div className="text-preview"><label className="preview-text-search"><Search size={15}/><input value={previewSearch} onChange={(event) => setPreviewSearch(event.target.value)} placeholder="Find in extracted text" aria-label="Find in extracted text"/></label><strong>Extracted text · {matchingPreviewPages.length} matching pages</strong>{matchingPreviewPages.map((page) => <article key={page.page_number}><h3>Page {page.page_number}</h3><pre>{highlightedText(page.text || 'No text was extracted from this page.', previewSearch)}</pre></article>)}{!matchingPreviewPages.length && <p>No pages match this search.</p>}</div>}
      {preview.doc.mime_type === 'application/pdf' && <div className="pdf-workspace"><iframe src={`${preview.url}#page=${previewPage}`} title={`Preview ${preview.doc.original_filename}`} /><aside className="pdf-text-panel"><label className="preview-text-search"><Search size={14}/><input value={previewSearch} onChange={(event) => setPreviewSearch(event.target.value)} placeholder="Search extracted pages" aria-label="Search extracted PDF text"/></label><div className="pdf-page-results">{matchingPreviewPages.length ? matchingPreviewPages.map((page) => <button className={previewPage === page.page_number ? 'active' : ''} key={page.page_number} onClick={() => { const params = new URLSearchParams(searchParams); params.set('page', String(page.page_number)); setSearchParams(params) }}><strong>Page {page.page_number}</strong><span>{highlightedText(page.text.slice(0, 500) || 'No text was extracted from this page.', previewSearch)}</span></button>) : <p>{previewSearch ? 'No extracted pages match this search.' : 'No text was extracted. Scanned pages require OCR.'}</p>}</div><small>Search results highlight extracted text. Select a page to move the PDF viewer.</small></aside></div>}
      {analysisLoading && <div className="analysis-panel"><strong>Analyzing document...</strong></div>}
      {analysis && <div className="analysis-panel"><h3>Local text signals</h3><p><strong>Likely document type:</strong> {analysis.document_type}</p><p><strong>Opening sentences:</strong> {analysis.summary}</p><p><strong>Frequent terms:</strong> {analysis.keywords?.join(', ')}</p><p><strong>Possible action items:</strong> {analysis.action_items?.join(' · ') || 'None detected'}</p><small>Rule-based text cues, not AI-generated analysis. Use AI Studio for grounded model analysis.</small></div>}
    </section></div>}
  </div>
}
