// Author: Amol Navgire
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Archive, ArrowUpRight, BookOpen, BriefcaseBusiness, Check, FileText, Folder, FolderOpen, MoreHorizontal, Pencil, Plus, Search, Scale, Trash2, X } from 'lucide-react'
import { api, type DocumentCollection } from '../api'
import { ConfirmDialog, Empty, Toast } from '../components/ui'
import { errorMessage } from '../utils/errors'

const collectionIcons = [Folder, BookOpen, BriefcaseBusiness, Scale, Archive]

export default function Collections() {
  const navigate = useNavigate()
  const [collections, setCollections] = useState<DocumentCollection[]>([])
  const [name, setName] = useState('')
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [deleteId, setDeleteId] = useState<string | null>(null)
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [details, setDetails] = useState<DocumentCollection | null>(null)

  async function load() {
    setLoading(true)
    try {
      const { data } = await api.get<DocumentCollection[]>('/documents/folders')
      setCollections(data)
      setError('')
    } catch (err) {
      setError(errorMessage(err, 'Could not load collections'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) return
    try {
      await api.post('/documents/folders', { name: trimmed })
      setName('')
      setCreateOpen(false)
      setSuccess('Collection created')
      await load()
    } catch (err) {
      setError(errorMessage(err, 'Could not create collection'))
    }
  }

  async function removeCollection() {
    if (!deleteId) return
    try {
      await api.delete(`/documents/folders/${deleteId}`)
      setDeleteId(null)
      setDetails(null)
      setSuccess('Collection deleted')
      await load()
    } catch (err) {
      setError(errorMessage(err, 'Could not delete collection'))
    }
  }

  async function renameCollection(collection: DocumentCollection) {
    const nextName = renameValue.trim()
    if (!nextName) return
    try {
      await api.patch(`/documents/folders/${collection.id}`, { name: nextName })
      setRenamingId(null)
      setRenameValue('')
      setSuccess('Collection renamed')
      await load()
    } catch (err) {
      setError(errorMessage(err, 'Could not rename collection'))
    }
  }

  const visibleCollections = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase()
    return collections.filter((collection) => collection.name.toLocaleLowerCase().includes(normalized))
  }, [collections, query])
  const totalDocuments = collections.reduce((total, collection) => total + collection.document_count, 0)

  return (
    <div className="page dm-page dm-knowledge-page">
      <header className="dm-page-heading">
        <div>
          <div className="dm-page-kicker"><span>WORKSPACE</span><span>/</span><span>KNOWLEDGE</span></div>
          <h1>Knowledge Hub</h1>
          <p>Bring your team’s most useful documents together in focused collections.</p>
        </div>
        <button className="primary dm-create-action" onClick={() => setCreateOpen(true)}><Plus size={17}/> Create collection</button>
      </header>

      <section className="dm-knowledge-overview" aria-label="Collection overview">
        <div className="dm-knowledge-intro">
          <div className="dm-knowledge-icon"><BookOpen size={22}/></div>
          <div><span>YOUR KNOWLEDGE BASE</span><strong>Organize what your team knows.</strong><p>Collections keep related source material easy to find, search, and use with AI.</p></div>
        </div>
        <div className="dm-knowledge-metrics">
          <div><span>Collections</span><strong>{loading ? '—' : collections.length}</strong></div>
          <div><span>Documents grouped</span><strong>{loading ? '—' : totalDocuments}</strong></div>
          <div><span>Ready to grow</span><strong>{loading ? '—' : collections.filter((item) => item.document_count === 0).length}</strong></div>
        </div>
      </section>

      <section className="dm-collection-toolbar" aria-label="Collection filters">
        <div><span className="dm-section-label">COLLECTIONS</span><span className="dm-count-pill">{collections.length}</span></div>
        <label className="dm-collection-search"><Search size={16}/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Find a collection..." aria-label="Find a collection"/></label>
      </section>

      {error && <div className="inline-error" role="alert">{error}</div>}
      {success && <Toast message={success} onClose={() => setSuccess('')}/>}

      {loading ? (
        <section className="dm-collection-grid" aria-label="Loading collections">{Array.from({ length: 4 }, (_, index) => <div className="dm-collection-skeleton" key={index}/>)}</section>
      ) : visibleCollections.length ? (
        <section className="dm-collection-grid" aria-label="Collections">
          {visibleCollections.map((collection) => {
            const Icon = collectionIcons[collections.findIndex((entry) => entry.id === collection.id) % collectionIcons.length] ?? Folder
            return <article className="dm-collection-card" key={collection.id}>
              <div className="dm-collection-card-top">
                <span className="dm-collection-card-icon"><Icon size={20}/></span>
                <details className="dm-collection-menu">
                  <summary aria-label={`Actions for ${collection.name}`}><MoreHorizontal size={19}/></summary>
                  <div role="menu">
                    <button role="menuitem" onClick={() => { setRenamingId(collection.id); setRenameValue(collection.name) }}><Pencil size={14}/>Rename</button>
                    <button role="menuitem" className="dm-menu-danger" onClick={() => setDeleteId(collection.id)}><Trash2 size={14}/>Delete</button>
                  </div>
                </details>
              </div>
              {renamingId === collection.id ? <form className="dm-collection-rename" onSubmit={(event) => { event.preventDefault(); void renameCollection(collection) }}>
                <input autoFocus value={renameValue} maxLength={200} aria-label="Collection name" onChange={(event) => setRenameValue(event.target.value)} onKeyDown={(event) => { if (event.key === 'Escape') { setRenamingId(null); setRenameValue('') } }}/>
                <button type="submit" title="Save collection name"><Check size={15}/></button><button type="button" title="Cancel rename" onClick={() => { setRenamingId(null); setRenameValue('') }}><X size={15}/></button>
              </form> : <button className="dm-collection-title" onClick={() => setDetails(collection)}>{collection.name}<ArrowUpRight size={16}/></button>}
              <p>{collection.document_count ? `${collection.document_count} source document${collection.document_count === 1 ? '' : 's'} organized here.` : 'A clear space for your next set of source documents.'}</p>
              <div className="dm-collection-card-footer"><span><FileText size={14}/>{collection.document_count} documents</span><button onClick={() => navigate(`/documents?folder=${collection.id}`)}>Open collection <ArrowUpRight size={14}/></button></div>
            </article>
          })}
        </section>
      ) : query ? (
        <Empty icon={<Search/>} title="No collections match" copy="Try a different search term, or clear the search to see all collections."/>
      ) : (
        <div className="dm-knowledge-empty">
          <div className="dm-empty-art"><FolderOpen size={34}/><span><Plus size={18}/></span></div>
          <span className="dm-page-kicker">A BETTER HOME FOR YOUR DOCUMENTS</span>
          <h2>Start with a collection</h2>
          <p>Group documents by project, team, or subject. Your collections become focused spaces for search and AI conversations.</p>
          <button className="primary" onClick={() => setCreateOpen(true)}><Plus size={16}/> Create your first collection</button>
        </div>
      )}

      {createOpen && <div className="dm-modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setCreateOpen(false) }}>
        <section className="dm-modal" role="dialog" aria-modal="true" aria-labelledby="create-collection-title">
          <button className="dm-modal-close" aria-label="Close dialog" onClick={() => setCreateOpen(false)}><X size={18}/></button>
          <span className="dm-modal-icon"><Folder size={19}/></span><span className="dm-page-kicker">NEW COLLECTION</span>
          <h2 id="create-collection-title">Give your knowledge a home.</h2><p>Name a focused space for related documents.</p>
          <form onSubmit={(event) => void create(event)}><label htmlFor="collection-name">Collection name</label><input id="collection-name" autoFocus value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Product launch, Vendor contracts" maxLength={200} required/><div><button type="button" className="secondary" onClick={() => setCreateOpen(false)}>Cancel</button><button className="primary" type="submit" disabled={!name.trim()}><Plus size={16}/>Create collection</button></div></form>
        </section>
      </div>}

      {details && <div className="dm-modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setDetails(null) }}>
        <section className="dm-modal dm-collection-details" role="dialog" aria-modal="true" aria-labelledby="collection-detail-title">
          <button className="dm-modal-close" aria-label="Close details" onClick={() => setDetails(null)}><X size={18}/></button>
          <span className="dm-modal-icon"><FolderOpen size={20}/></span><span className="dm-page-kicker">COLLECTION DETAILS</span>
          <h2 id="collection-detail-title">{details.name}</h2><p>{details.document_count} source document{details.document_count === 1 ? '' : 's'} in this collection.</p>
          <div className="dm-detail-stat"><FileText size={17}/><span>Documents</span><strong>{details.document_count}</strong></div>
          <div className="dm-detail-actions"><button className="secondary" onClick={() => { setRenamingId(details.id); setRenameValue(details.name); setDetails(null) }}><Pencil size={15}/>Rename</button><button className="primary" onClick={() => navigate(`/documents?folder=${details.id}`)}>Browse documents <ArrowUpRight size={15}/></button></div>
        </section>
      </div>}
      <ConfirmDialog open={Boolean(deleteId)} title="Delete collection?" description="Documents will remain in your library, but they will leave this collection." confirmLabel="Delete" busy={false} onCancel={() => setDeleteId(null)} onConfirm={() => void removeCollection()}/>
    </div>
  )
}
