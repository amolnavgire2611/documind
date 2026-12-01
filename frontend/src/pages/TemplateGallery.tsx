// Author: Amol Navgire
import { useCallback, useEffect, useState } from 'react'
import { Archive, Copy, FilePlus2, FileText, Pencil, Play, Power, RefreshCw, X } from 'lucide-react'
import { api, type DocumentExtraction, type DocumentItem, type ExtractionField, type ExtractionTemplate } from '../api'
import { Empty } from '../components/ui'
import { errorMessage } from '../utils/errors'

export default function TemplateGallery() {
  const [templates, setTemplates] = useState<ExtractionTemplate[]>([])
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [selectedDocuments, setSelectedDocuments] = useState<Record<string, string>>({})
  const [extractions, setExtractions] = useState<Record<string, DocumentExtraction>>({})
  const [extractionJson, setExtractionJson] = useState<Record<string, string>>({})
  const [name, setName] = useState('')
  const [category, setCategory] = useState('')
  const [fieldText, setFieldText] = useState('')
  const [validationText, setValidationText] = useState('[]')
  const [approvalText, setApprovalText] = useState('{"required":false,"stages":[]}')
  const [aiText, setAiText] = useState('{"analysis_enabled":false}')
  const [categoryFilter, setCategoryFilter] = useState('All')
  const [detailTemplate, setDetailTemplate] = useState<ExtractionTemplate | null>(null)
  const [editingTemplate, setEditingTemplate] = useState<ExtractionTemplate | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [running, setRunning] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [templateResponse, documentResponse] = await Promise.all([
        api.get<ExtractionTemplate[]>('/intelligence/templates'),
        api.get<DocumentItem[]>('/documents', { params: { status: 'COMPLETED', page_size: 100 } }),
      ])
      setTemplates(templateResponse.data)
      setDocuments(documentResponse.data)
      setSelectedDocuments((current) => Object.fromEntries(templateResponse.data.map((template) => [
        template.id,
        current[template.id] && documentResponse.data.some((document) => document.id === current[template.id])
          ? current[template.id] : documentResponse.data[0]?.id ?? '',
      ])))
    } catch (err) {
      setError(errorMessage(err, 'Could not load extraction templates'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  async function createTemplate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields: ExtractionField[] = fieldText.split(',').map((field) => field.trim()).filter(Boolean).map((field) => ({
      key: field.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, ''),
      label: field,
      type: 'text',
    })).filter((field) => field.key)
    if (!fields.length) {
      setError('Add at least one extraction field.')
      return
    }
    if (new Set(fields.map((field) => field.key)).size !== fields.length) {
      setError('Field names must be unique.')
      return
    }
    let validationRules: Array<Record<string, unknown>>
    let approvalConfig: Record<string, unknown>
    let aiConfig: Record<string, unknown>
    try {
      const parsedValidation: unknown = JSON.parse(validationText)
      const parsedApproval: unknown = JSON.parse(approvalText)
      const parsedAi: unknown = JSON.parse(aiText)
      if (!Array.isArray(parsedValidation)) throw new Error('Validation rules must be a JSON array.')
      if (!parsedApproval || typeof parsedApproval !== 'object' || Array.isArray(parsedApproval)) throw new Error('Approval configuration must be a JSON object.')
      if (!parsedAi || typeof parsedAi !== 'object' || Array.isArray(parsedAi)) throw new Error('AI configuration must be a JSON object.')
      validationRules = parsedValidation as Array<Record<string, unknown>>
      approvalConfig = parsedApproval as Record<string, unknown>
      aiConfig = parsedAi as Record<string, unknown>
    } catch (err) {
      setError(err instanceof Error ? `Invalid template configuration: ${err.message}` : 'Invalid template configuration.')
      return
    }
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post<ExtractionTemplate>('/intelligence/templates', {
        name: name.trim(), document_category: category.trim(), fields,
        validation_rules: validationRules,
        approval_config: approvalConfig,
        ai_config: aiConfig,
      })
      setTemplates((current) => [...current, data].sort((a, b) => a.name.localeCompare(b.name)))
      setSelectedDocuments((current) => ({ ...current, [data.id]: documents[0]?.id ?? '' }))
      setName('')
      setCategory('')
      setFieldText('')
      setValidationText('[]')
      setApprovalText('{"required":false,"stages":[]}')
      setAiText('{"analysis_enabled":false}')
      setNotice('Extraction template created.')
    } catch (err) {
      setError(errorMessage(err, 'Could not create the extraction template'))
    } finally {
      setSaving(false)
    }
  }

  async function runExtraction(template: ExtractionTemplate) {
    const documentId = selectedDocuments[template.id]
    if (!documentId) return
    setRunning(template.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post<DocumentExtraction>(`/intelligence/documents/${documentId}/extract/${template.id}`)
      setExtractions((current) => ({ ...current, [`${documentId}:${template.id}`]: data }))
      setExtractionJson((current) => ({ ...current, [`${documentId}:${template.id}`]: JSON.stringify(data.fields, null, 2) }))
      setNotice(`Extraction finished for ${documents.find((document) => document.id === documentId)?.title || 'selected document'}.`)
    } catch (err) {
      setError(errorMessage(err, 'Could not extract fields from this document'))
    } finally {
      setRunning('')
    }
  }

  async function loadSavedExtraction(template: ExtractionTemplate) {
    const documentId = selectedDocuments[template.id]
    if (!documentId) return
    setRunning(template.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.get<DocumentExtraction[]>(`/intelligence/documents/${documentId}/extractions`)
      const saved = data.find((item) => item.template_id === template.id)
      if (!saved) {
        setExtractions((current) => {
          const next = { ...current }
          delete next[`${documentId}:${template.id}`]
          return next
        })
        setNotice('No saved extraction exists for this document and template.')
      } else {
        setExtractions((current) => ({ ...current, [`${documentId}:${template.id}`]: saved }))
        setExtractionJson((current) => ({ ...current, [`${documentId}:${template.id}`]: JSON.stringify(saved.fields, null, 2) }))
        setNotice('Loaded the saved extraction.')
      }
    } catch (err) {
      setError(errorMessage(err, 'Could not load saved extractions'))
    } finally {
      setRunning('')
    }
  }

  async function saveExtraction(template: ExtractionTemplate, extraction: DocumentExtraction) {
    const key = `${extraction.document_id}:${template.id}`
    let fields: Record<string, unknown>
    try {
      const parsed: unknown = JSON.parse(extractionJson[key] ?? '')
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('Expected a JSON object of extracted fields.')
      fields = parsed as Record<string, unknown>
    } catch (err) {
      setError(err instanceof Error ? `Invalid extraction fields: ${err.message}` : 'Invalid extraction fields.')
      return
    }
    setRunning(template.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.patch<DocumentExtraction>(`/intelligence/documents/${extraction.document_id}/extractions/${extraction.id}`, { fields })
      setExtractions((current) => ({ ...current, [key]: data }))
      setExtractionJson((current) => ({ ...current, [key]: JSON.stringify(data.fields, null, 2) }))
      setNotice('Extraction correction saved.')
    } catch (err) {
      setError(errorMessage(err, 'Could not save extraction correction'))
    } finally {
      setRunning('')
    }
  }

  async function updateTemplate(template: ExtractionTemplate, patch: Record<string, unknown>) {
    setRunning(template.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.patch<ExtractionTemplate>(`/intelligence/templates/${template.id}`, patch)
      setTemplates((current) => current.map((item) => item.id === data.id ? data : item))
      if (detailTemplate?.id === data.id) setDetailTemplate(data)
      setNotice('Template configuration saved.')
    } catch (err) {
      setError(errorMessage(err, 'Could not update the extraction template'))
    } finally {
      setRunning('')
    }
  }

  async function duplicateTemplate(template: ExtractionTemplate) {
    setRunning(template.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post<ExtractionTemplate>(`/intelligence/templates/${template.id}/duplicate`)
      setTemplates((current) => [...current, data].sort((a, b) => a.name.localeCompare(b.name)))
      setNotice(`Created a duplicate named ${data.name}.`)
    } catch (err) {
      setError(errorMessage(err, 'Could not duplicate the extraction template'))
    } finally {
      setRunning('')
    }
  }

  async function archiveTemplate(template: ExtractionTemplate) {
    setRunning(template.id)
    setError('')
    setNotice('')
    try {
      await api.post<ExtractionTemplate>(`/intelligence/templates/${template.id}/archive`)
      setTemplates((current) => current.filter((item) => item.id !== template.id))
      setDetailTemplate(null)
      setEditingTemplate(null)
      setNotice('Template archived.')
    } catch (err) {
      setError(errorMessage(err, 'Could not archive the extraction template'))
    } finally {
      setRunning('')
    }
  }

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">DOCUMENT AUTOMATION</p><h1>Automation Templates</h1><p className="muted">Create, configure, and run persisted extraction templates for your organization.</p></div><div className="page-header-actions"><select aria-label="Filter template category" value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}><option>All</option>{['Finance','Legal','HR','Procurement','Compliance','Operations','Sales','Marketing','Healthcare','Manufacturing','Construction','Insurance','Logistics','Education','IT','Banking'].map((categoryName) => <option key={categoryName}>{categoryName}</option>)}</select><button className="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={16}/>Refresh</button></div></header>
    {error && <div className="inline-error" role="alert">{error}</div>}
    {notice && <p className="inline-success" role="status">{notice}</p>}
    <section className="panel template-create">
      <div className="panel-header"><div><p className="eyebrow">YOUR TEMPLATES</p><h2>Create a template</h2></div><FilePlus2 size={20}/></div>
      <form className="template-form" onSubmit={(event) => void createTemplate(event)}>
        <label className="form-field">Template name<input value={name} onChange={(event) => setName(event.target.value)} required maxLength={200} placeholder="e.g. Vendor agreement"/></label>
        <label className="form-field">Document category<input value={category} onChange={(event) => setCategory(event.target.value)} required maxLength={100} placeholder="e.g. Contract"/></label>
        <label className="form-field template-fields">Fields to extract<input value={fieldText} onChange={(event) => setFieldText(event.target.value)} required placeholder="vendor name, effective date, renewal terms"/></label>
        <label className="form-field">Validation rules (JSON array)<textarea value={validationText} onChange={(event) => setValidationText(event.target.value)} rows={3} spellCheck={false}/></label>
        <label className="form-field">Approval configuration (JSON object)<textarea value={approvalText} onChange={(event) => setApprovalText(event.target.value)} rows={3} spellCheck={false}/></label>
        <label className="form-field">AI analysis configuration (JSON object)<textarea value={aiText} onChange={(event) => setAiText(event.target.value)} rows={3} spellCheck={false}/></label>
        <small className="muted template-help">Separate field names with commas. Templates are saved to your DocuMind account.</small>
        <button className="primary" type="submit" disabled={saving}>{saving ? 'Creating…' : 'Create template'}</button>
      </form>
    </section>
    {loading ? <div className="inline-loading" role="status">Loading templates and processed documents…</div> : templates.length ? <section className="template-grid">{templates.filter((template) => categoryFilter === 'All' || `${template.document_category} ${template.name}`.toLowerCase().includes(categoryFilter.toLowerCase()) || categoryFilter === 'IT' && `${template.document_category} ${template.name}`.toLowerCase().includes('technology')).map((template) => {
      const documentId = selectedDocuments[template.id] ?? ''
      const extraction = extractions[`${documentId}:${template.id}`]
      return <article className="panel template-card" key={template.id}>
        <div className="template-title"><span className="file-icon"><FileText size={18}/></span><div><h2>{template.name}</h2><small>{template.document_category} · {template.is_active ? 'Active' : 'Inactive'}</small></div></div>
        <div className="template-tag-list">{template.fields.map((field) => <span key={field.key}>{field.label || field.key}</span>)}</div>
        {template.is_active && <label className="form-field">Document
          <select value={documentId} onChange={(event) => setSelectedDocuments((current) => ({ ...current, [template.id]: event.target.value }))} disabled={!documents.length}>
            {documents.length ? documents.map((document) => <option value={document.id} key={document.id}>{document.title || document.original_filename}</option>) : <option value="">No processed documents</option>}
          </select>
        </label>}
        {extraction && <div className="extraction-result"><strong>Extracted values · {Math.round(extraction.confidence * 100)}% confidence</strong><label className="form-field">Review or correct fields (JSON)<textarea rows={7} spellCheck={false} value={extractionJson[`${documentId}:${template.id}`] ?? JSON.stringify(extraction.fields, null, 2)} onChange={(event) => setExtractionJson((current) => ({ ...current, [`${documentId}:${template.id}`]: event.target.value }))}/></label><button className="secondary" onClick={() => void saveExtraction(template, extraction)} disabled={running === template.id}>Save correction</button></div>}
        <div className="template-actions">
          <button className="primary" onClick={() => void runExtraction(template)} disabled={!template.is_active || !documentId || running === template.id} title={!template.is_active ? 'This template is inactive' : !documentId ? 'Select a processed document first' : 'Run extraction'}>
            <Play size={15}/>{running === template.id ? 'Working…' : 'Extract'}
          </button>
          <button className="secondary" onClick={() => void loadSavedExtraction(template)} disabled={!documentId || running === template.id} title={!documentId ? 'Select a processed document first' : 'Load a saved extraction'}>Load saved result</button>
          <button className="secondary" onClick={() => setDetailTemplate(template)}><FileText size={15}/>Details</button>
          <button className="secondary" onClick={() => setEditingTemplate(template)}><Pencil size={15}/>Edit</button>
          <button className="secondary" onClick={() => void duplicateTemplate(template)} disabled={running === template.id}><Copy size={15}/>Duplicate</button>
          <button className="secondary" onClick={() => void updateTemplate(template, { is_active: !template.is_active })} disabled={running === template.id}><Power size={15}/>{template.is_active ? 'Disable' : 'Enable'}</button>
          <button className="danger-action" onClick={() => void archiveTemplate(template)} disabled={running === template.id}><Archive size={15}/>Archive</button>
        </div>
        {!documents.length && <small className="muted">Upload and process a document to enable extraction.</small>}
      </article>
    })}</section> : <Empty icon={<FilePlus2/>} title="No extraction templates yet" copy="Create a template above to define fields for structured document extraction."/>}

    {detailTemplate && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setDetailTemplate(null) }}>
      <section className="template-detail-dialog" role="dialog" aria-modal="true" aria-label={`${detailTemplate.name} template details`}>
        <header><div><p className="eyebrow">TEMPLATE DETAILS</p><h2>{detailTemplate.name}</h2><small>{detailTemplate.document_category} · <span className={`status ${detailTemplate.is_active ? 'completed' : 'cancelled'}`}>{detailTemplate.status}</span></small></div><button className="icon-button" title="Close details" onClick={() => setDetailTemplate(null)}><X size={18}/></button></header>
        <div className="template-detail-grid">
          <article><h3>Extraction schema</h3>{detailTemplate.fields.length ? detailTemplate.fields.map((field) => <div className="template-detail-row" key={field.key}><strong>{field.label || field.key}</strong><span>{field.type || 'text'}</span></div>) : <p className="muted">No extraction fields configured.</p>}</article>
          <article><h3>Validation rules</h3><pre>{JSON.stringify(detailTemplate.validation_rules, null, 2)}</pre></article>
          <article><h3>Approval configuration</h3><pre>{JSON.stringify(detailTemplate.approval_config, null, 2)}</pre></article>
          <article><h3>AI analysis</h3><pre>{JSON.stringify(detailTemplate.ai_config, null, 2)}</pre></article>
          <article><h3>Supported formats</h3><div className="domain-formats"><span>PDF</span><span>DOCX</span><span>XLSX</span><span>CSV</span><span>PPTX</span><span>TXT</span><span>Markdown</span><span>HTML</span></div></article>
          <article><h3>Template lifecycle</h3><p><strong>Status:</strong> {detailTemplate.status}</p><p><strong>Workspace scope:</strong> {detailTemplate.workspace_id ? 'Organization workspace' : 'Private owner template'}</p><p><strong>Permissions:</strong> Document view, document update for corrections, and workspace update permission for shared templates.</p></article>
        </div>
      </section>
    </div>}

    {editingTemplate && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setEditingTemplate(null) }}>
      <section className="template-edit-dialog" role="dialog" aria-modal="true" aria-label={`Edit ${editingTemplate.name}`}>
        <header><div><p className="eyebrow">CONFIGURATION</p><h2>Edit template</h2></div><button className="icon-button" title="Close editor" onClick={() => setEditingTemplate(null)}><X size={18}/></button></header>
        <div className="template-edit-form">
          <label className="form-field">Template name<input value={editingTemplate.name} maxLength={200} onChange={(event) => setEditingTemplate((current) => current ? { ...current, name: event.target.value } : current)}/></label>
          <label className="form-field">Document category<input value={editingTemplate.document_category} maxLength={100} onChange={(event) => setEditingTemplate((current) => current ? { ...current, document_category: event.target.value } : current)}/></label>
          <label className="form-field">Extraction fields (JSON array)<textarea rows={7} spellCheck={false} defaultValue={JSON.stringify(editingTemplate.fields, null, 2)} onChange={(event) => { try { const parsed = JSON.parse(event.target.value); if (Array.isArray(parsed)) setEditingTemplate((current) => current ? { ...current, fields: parsed as ExtractionField[] } : current) } catch { setError('Extraction fields must be valid JSON.') } }}/></label>
          <label className="form-field">Validation rules (JSON array)<textarea rows={5} spellCheck={false} defaultValue={JSON.stringify(editingTemplate.validation_rules, null, 2)} onChange={(event) => { try { const parsed = JSON.parse(event.target.value); if (Array.isArray(parsed)) setEditingTemplate((current) => current ? { ...current, validation_rules: parsed as Array<Record<string, unknown>> } : current) } catch { setError('Validation rules must be valid JSON.') } }}/></label>
          <label className="form-field">Approval configuration (JSON object)<textarea rows={4} spellCheck={false} defaultValue={JSON.stringify(editingTemplate.approval_config, null, 2)} onChange={(event) => { try { const parsed = JSON.parse(event.target.value); if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) setEditingTemplate((current) => current ? { ...current, approval_config: parsed as Record<string, unknown> } : current) } catch { setError('Approval configuration must be valid JSON.') } }}/></label>
          <label className="form-field">AI configuration (JSON object)<textarea rows={4} spellCheck={false} defaultValue={JSON.stringify(editingTemplate.ai_config, null, 2)} onChange={(event) => { try { const parsed = JSON.parse(event.target.value); if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) setEditingTemplate((current) => current ? { ...current, ai_config: parsed as Record<string, unknown> } : current) } catch { setError('AI configuration must be valid JSON.') } }}/></label>
        </div>
        <div className="dialog-actions"><button className="secondary" onClick={() => setEditingTemplate(null)}>Cancel</button><button className="primary" disabled={running === editingTemplate.id || !editingTemplate.name.trim()} onClick={() => void updateTemplate(editingTemplate, { name: editingTemplate.name, document_category: editingTemplate.document_category, fields: editingTemplate.fields, validation_rules: editingTemplate.validation_rules, approval_config: editingTemplate.approval_config, ai_config: editingTemplate.ai_config }).then(() => setEditingTemplate(null))}>Save changes</button></div>
      </section>
    </div>}
  </div>
}
