// Author: Amol Navgire
import { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, CirclePlus, GitBranch, Save, Trash2 } from 'lucide-react'

type WorkflowStep = { id: string; name: string; description: string }
type WorkflowDraft = { name: string; description: string; steps: WorkflowStep[]; savedAt: string | null }
const storageKey = 'documind.workflow-draft.v1'
const emptyDraft: WorkflowDraft = { name: '', description: '', steps: [], savedAt: null }

function readDraft(): WorkflowDraft {
  const raw = localStorage.getItem(storageKey)
  if (!raw) return emptyDraft
  const parsed: unknown = JSON.parse(raw)
  if (!parsed || typeof parsed !== 'object') throw new Error('Saved workflow draft has an invalid format.')
  const candidate = parsed as Partial<WorkflowDraft>
  if (typeof candidate.name !== 'string' || typeof candidate.description !== 'string' || !Array.isArray(candidate.steps)) {
    throw new Error('Saved workflow draft is incomplete. Clear the damaged local draft to start over.')
  }
  return {
    name: candidate.name,
    description: candidate.description,
    steps: candidate.steps.filter((step): step is WorkflowStep => Boolean(step && typeof step.id === 'string' && typeof step.name === 'string' && typeof step.description === 'string')),
    savedAt: typeof candidate.savedAt === 'string' ? candidate.savedAt : null,
  }
}

export default function WorkflowBuilder() {
  const [draft, setDraft] = useState<WorkflowDraft>(emptyDraft)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    try {
      setDraft(readDraft())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the local workflow draft.')
    } finally {
      setLoading(false)
    }
  }, [])

  function update(patch: Partial<WorkflowDraft>) {
    setDraft((current) => ({ ...current, ...patch }))
    setNotice('')
  }

  function addStep() {
    setDraft((current) => ({
      ...current,
      steps: [...current.steps, { id: `${Date.now()}-${current.steps.length}`, name: `Step ${current.steps.length + 1}`, description: '' }],
    }))
    setNotice('')
  }

  function updateStep(id: string, patch: Partial<WorkflowStep>) {
    setDraft((current) => ({ ...current, steps: current.steps.map((step) => step.id === id ? { ...step, ...patch } : step) }))
    setNotice('')
  }

  function moveStep(index: number, offset: number) {
    const target = index + offset
    if (target < 0 || target >= draft.steps.length) return
    const steps = [...draft.steps]
    ;[steps[index], steps[target]] = [steps[target], steps[index]]
    update({ steps })
  }

  function save() {
    setError('')
    try {
      const savedAt = new Date().toISOString()
      const next = { ...draft, savedAt }
      localStorage.setItem(storageKey, JSON.stringify(next))
      setDraft(next)
      setNotice(`Draft saved in this browser at ${new Date(savedAt).toLocaleTimeString()}. It has not been published or sent to a server.`)
    } catch (err) {
      setError(err instanceof Error ? `Could not save this browser-local draft: ${err.message}` : 'Could not save this browser-local draft.')
    }
  }

  function clearDraft() {
    try {
      localStorage.removeItem(storageKey)
      setDraft(emptyDraft)
      setError('')
      setNotice('The browser-local draft was cleared.')
    } catch (err) {
      setError(err instanceof Error ? `Could not clear the local draft: ${err.message}` : 'Could not clear the local draft.')
    }
  }

  if (loading) return <div className="page"><div className="inline-loading" role="status">Loading local workflow draft…</div></div>

  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">AUTOMATION · DEVELOPMENT</p><h1>Workflow Builder</h1><p className="muted">Compose a workflow outline. Execution, publishing, and server persistence are not available.</p></div><span className="dev-state-badge">Local draft only</span></header>
    <div className="dev-notice" role="note"><strong>Development state</strong><span>There is no workflow backend yet. This draft is stored only in this browser and will not trigger actions.</span></div>
    {error && <div className="inline-error" role="alert">{error}<button className="secondary" onClick={clearDraft}>Clear local draft</button></div>}
    {notice && <p className="inline-success" role="status">{notice}</p>}
    <section className="panel workflow-editor">
      <div className="panel-header"><div><p className="eyebrow">DRAFT</p><h2>Workflow details</h2></div><GitBranch size={19}/></div>
      <label className="form-field">Workflow name<input value={draft.name} onChange={(event) => update({ name: event.target.value })} maxLength={120} placeholder="e.g. Contract intake review"/></label>
      <label className="form-field">Description<textarea value={draft.description} onChange={(event) => update({ description: event.target.value })} maxLength={1000} rows={3} placeholder="Describe the intended outcome"/></label>
      <div className="workflow-steps-heading"><div><h2>Steps</h2><small className="muted">Outline only · no step is executable</small></div><button className="secondary" onClick={addStep}><CirclePlus size={16}/>Add step</button></div>
      {draft.steps.length ? <ol className="workflow-step-list">{draft.steps.map((step, index) => <li className="workflow-step" key={step.id}>
        <span className="workflow-step-number">{index + 1}</span>
        <div className="workflow-step-fields"><label className="form-field">Step name<input value={step.name} onChange={(event) => updateStep(step.id, { name: event.target.value })} maxLength={120}/></label><label className="form-field">Description<input value={step.description} onChange={(event) => updateStep(step.id, { description: event.target.value })} maxLength={500} placeholder="What should happen?"/></label></div>
        <div className="workflow-step-controls"><button className="icon-button" title="Move step up" onClick={() => moveStep(index, -1)} disabled={index === 0}><ArrowUp size={16}/></button><button className="icon-button" title="Move step down" onClick={() => moveStep(index, 1)} disabled={index === draft.steps.length - 1}><ArrowDown size={16}/></button><button className="icon-button danger-button" title={`Remove ${step.name}`} onClick={() => update({ steps: draft.steps.filter((item) => item.id !== step.id) })}><Trash2 size={16}/></button></div>
      </li>)}</ol> : <p className="workflow-empty">No steps in this draft. Add a step to define an outline.</p>}
      <div className="workflow-footer"><small className="muted">{draft.savedAt ? `Last local save: ${new Date(draft.savedAt).toLocaleString()}` : 'Unsaved browser-local changes'}</small><div><button className="secondary" onClick={clearDraft} disabled={!draft.name && !draft.description && !draft.steps.length}>Clear draft</button><button className="primary" onClick={save} disabled={!draft.name.trim()} title={!draft.name.trim() ? 'Enter a workflow name before saving' : 'Save draft in this browser'}><Save size={16}/>Save local draft</button><button className="secondary disabled-reason" disabled title="Publishing is unavailable until a workflow backend exists">Publish · unavailable</button></div></div>
    </section>
  </div>
}
