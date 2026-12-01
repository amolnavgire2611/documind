// Author: Amol Navgire
import type { ReactNode } from 'react'
import { AlertCircle, CheckCircle, Eye, FileText, RefreshCw, Star, Trash2, X } from 'lucide-react'
import type { Citation, DocumentItem } from '../api'

export function ConfirmDialog({ open, title, description, confirmLabel = 'Delete', onCancel, onConfirm, busy = false }: {
  open: boolean
  title: string
  description: string
  confirmLabel?: string
  onCancel: () => void
  onConfirm: () => void
  busy?: boolean
}) {
  if (!open) return null
  return <div className="modal-backdrop" role="presentation"><section className="confirm-dialog" role="dialog" aria-modal="true" aria-labelledby="confirm-title">
    <div className="dialog-icon"><AlertCircle size={22}/></div>
    <h2 id="confirm-title">{title}</h2><p>{description}</p>
    <div className="dialog-actions"><button className="secondary" onClick={onCancel} disabled={busy}>Cancel</button><button className="danger" onClick={onConfirm} disabled={busy}>{busy ? 'Please wait...' : confirmLabel}</button></div>
  </section></div>
}

export function Toast({ message, tone = 'success', onClose }: { message: string; tone?: 'success' | 'error'; onClose: () => void }) {
  if (!message) return null
  return <div className={`toast ${tone}`} role="status">{tone === 'success' ? <CheckCircle size={18}/> : <AlertCircle size={18}/>}<span>{message}</span><button title="Dismiss notification" onClick={onClose}><X size={15}/></button></div>
}

export function CitationList({ citations, onSelect }: { citations: Citation[]; onSelect: (citation: Citation) => void }) {
  return citations.length ? <div className="citations"><span>Sources</span>{citations.map((citation) => <button key={citation.chunk_id} title={citation.excerpt} onClick={() => onSelect(citation)}>{citation.document_name} · p. {citation.page_numbers.join(', ')}</button>)}</div> : null
}

export function Empty({ icon, title, copy }: { icon: ReactNode; title: string; copy: string }) {
  return <div className="empty"><div className="empty-icon">{icon}</div><strong>{title}</strong><p>{copy}</p></div>
}


export function DocumentRow({ doc, compact = false, selected = false, onDelete, onView, onToggleFavorite, onSelect, onRetry }: { doc: DocumentItem; compact?: boolean; selected?: boolean; onDelete?: (id: string) => void; onView?: (doc: DocumentItem) => void; onToggleFavorite?: (doc: DocumentItem) => void; onSelect?: (id: string) => void; onRetry?: (doc: DocumentItem) => void }) {
  return <article className={`document-row${selected ? ' selected' : ''}`}>
    {!compact && onSelect && <input className="row-check" type="checkbox" checked={selected} onChange={() => onSelect(doc.id)} aria-label={`Select ${doc.original_filename}`}/>}    
    <div className="file-icon"><FileText size={20} /></div>
    <div className="document-main"><strong>{doc.original_filename}</strong><small>{doc.category} · {doc.tags?.slice(0, 3).join(', ') || 'No tags'} · {doc.page_count} pages · {(doc.file_size / 1024 / 1024).toFixed(2)} MB</small>{doc.processing_error && <small className="processing-error">{doc.processing_error}</small>}</div>
    <span className={`status ${doc.status.toLowerCase()}`}>{doc.status}</span>
    {onToggleFavorite && <button className={`icon-button${doc.is_favorite ? ' favorite' : ''}`} title={doc.is_favorite ? 'Remove from favorites' : 'Add to favorites'} onClick={() => onToggleFavorite(doc)}><Star size={16} fill={doc.is_favorite ? 'currentColor' : 'none'}/></button>}
    {onView && doc.status === 'COMPLETED' && <button className="icon-button" title="View document" onClick={() => onView(doc)}><Eye size={16} /></button>}
    {onRetry && ['FAILED', 'CANCELLED'].includes(doc.status) && <button className="icon-button" title="Retry processing" onClick={() => onRetry(doc)}><RefreshCw size={16}/></button>}
    {!compact && onDelete && <button className="icon-button danger-button" title="Delete document" onClick={() => onDelete(doc.id)}><Trash2 size={16} /></button>}
  </article>
}
