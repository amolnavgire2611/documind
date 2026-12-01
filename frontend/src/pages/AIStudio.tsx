// Author: Amol Navgire
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { BookOpen, Brain, Check, Download, FileJson, GitCompareArrows, Lightbulb, LoaderCircle, Table2, WandSparkles } from 'lucide-react'
import { api, type AITool, type AIToolResponse, type DocumentItem } from '../api'
import { Empty, Toast } from '../components/ui'
import { errorMessage } from '../utils/errors'

const tools: { id: AITool; title: string; description: string; icon: typeof BookOpen }[] = [
  { id: 'summary', title: 'Summarize', description: 'Executive summary, key points, and action items.', icon: BookOpen },
  { id: 'compare', title: 'Compare', description: 'Find evidence-backed similarities and differences.', icon: GitCompareArrows },
  { id: 'quiz', title: 'Create a quiz', description: 'Practice with questions grounded in your source.', icon: Brain },
  { id: 'flashcards', title: 'Flashcards', description: 'Turn key concepts into study cards.', icon: Lightbulb },
  { id: 'extract', title: 'Extract tables', description: 'Collect tables and tabular facts for export.', icon: Table2 },
  { id: 'mindmap', title: 'Mind map', description: 'Explore a structured map of the main ideas.', icon: WandSparkles },
]

type MindMapNode = { label: string; children?: MindMapNode[] }

function downloadFile(filename: string, content: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function csvCell(value: unknown) {
  const text = String(value ?? '')
  const safe = /^[\s]*[=+\-@]/.test(text) ? `'${text}` : text
  return `"${safe.replaceAll('"', '""')}"`
}

function mindMapNode(node: MindMapNode, key: string): React.ReactNode {
  return <li key={key}><span>{node.label}</span>{node.children?.length ? <ul>{node.children.map((child, index) => mindMapNode(child, `${key}-${index}`))}</ul> : null}</li>
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
}

export default function AIStudio() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [activeTool, setActiveTool] = useState<AITool>('summary')
  const [focus, setFocus] = useState('')
  const [provider, setProvider] = useState('')
  const [loadingDocuments, setLoadingDocuments] = useState(true)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<AIToolResponse | null>(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [flippedCards, setFlippedCards] = useState<number[]>([])

  useEffect(() => {
    let mounted = true
    Promise.all([
      api.get<DocumentItem[]>('/documents', { params: { status: 'COMPLETED', page_size: 100 } }),
      api.get<{ llm_provider: string }>('/health'),
    ]).then(([documentResponse, healthResponse]) => {
      if (!mounted) return
      setDocuments(documentResponse.data)
      const requestedDocument = searchParams.get('document')
      if (requestedDocument && documentResponse.data.some((document) => document.id === requestedDocument)) setSelected([requestedDocument])
      setProvider(healthResponse.data.llm_provider)
    }).catch((err: unknown) => {
      if (mounted) setError(errorMessage(err, 'Could not load your AI workspace'))
    }).finally(() => { if (mounted) setLoadingDocuments(false) })
    return () => { mounted = false }
  }, [])

  const chosenTool = useMemo(() => tools.find((tool) => tool.id === activeTool) ?? tools[0], [activeTool])
  const hasCorrectSelection = activeTool === 'compare' ? selected.length === 2 : selected.length >= 1 && selected.length <= 2

  function toggleDocument(id: string) {
    setSelected((current) => current.includes(id) ? current.filter((item) => item !== id) : current.length < 2 ? [...current, id] : current)
    setResult(null)
  }

  async function runTool() {
    if (!hasCorrectSelection) return
    setRunning(true)
    setError('')
    setSuccess('')
    setResult(null)
    setFlippedCards([])
    try {
      const response = await api.post<AIToolResponse>('/ai/tools', {
        tool: activeTool,
        document_ids: selected,
        focus: focus.trim() || undefined,
      })
      setResult(response.data)
      setSuccess(`${chosenTool.title} ready`)
    } catch (err) {
      setError(errorMessage(err, 'AI analysis failed'))
    } finally {
      setRunning(false)
    }
  }

  function exportCsv() {
    if (!result) return
    const tables = Array.isArray(result.result.tables) ? result.result.tables as { title?: string; columns?: string[]; rows?: unknown[][] }[] : []
    const csv = tables.map((table) => {
      const rows = [table.columns ?? [], ...(table.rows ?? [])]
      return [`# ${table.title ?? 'Extracted table'}`, ...rows.map((row) => row.map(csvCell).join(','))].join('\r\n')
    }).join('\r\n\r\n')
    downloadFile('documind-extracted-tables.csv', csv, 'text/csv;charset=utf-8')
  }

  function renderResult() {
    if (!result) return null
    const data = result.result
    if (result.tool === 'summary') return <>
      <p className="studio-lead">{String(data.executive_summary ?? '')}</p>
      <ResultList title="Key points" items={stringList(data.key_points)} />
      <ResultList title="Action items" items={stringList(data.action_items)} />
      <ResultList title="Open questions" items={stringList(data.open_questions)} />
    </>
    if (result.tool === 'compare') {
      const differences = Array.isArray(data.differences) ? data.differences as { topic?: string; document_a?: string; document_b?: string }[] : []
      return <>
        <p className="studio-lead">{String(data.conclusion ?? '')}</p>
        <ResultList title="Shared themes" items={stringList(data.similarities)} />
        <section className="studio-results-section"><h3>Differences</h3>{differences.length ? differences.map((item, index) => <article className="difference-row" key={`${item.topic}-${index}`}><strong>{item.topic ?? 'Comparison point'}</strong><div><p>{item.document_a}</p><p>{item.document_b}</p></div></article>) : <p className="muted">No clear differences were found in the supplied evidence.</p>}</section>
      </>
    }
    if (result.tool === 'quiz') {
      const questions = Array.isArray(data.questions) ? data.questions as { question?: string; options?: string[]; answer?: string; explanation?: string }[] : []
      return <section className="studio-quiz-list">{questions.map((item, index) => <article className="studio-quiz-card" key={index}><strong>{index + 1}. {item.question}</strong><ol type="A">{(item.options ?? []).map((option, optionIndex) => <li key={optionIndex}>{option}</li>)}</ol><details><summary>Show answer and explanation</summary><p><b>{item.answer}</b></p><p>{item.explanation}</p></details></article>)}</section>
    }
    if (result.tool === 'flashcards') {
      const cards = Array.isArray(data.cards) ? data.cards as { front?: string; back?: string }[] : []
      return <div className="flashcard-grid">{cards.map((card, index) => { const flipped = flippedCards.includes(index); return <button className={`flashcard${flipped ? ' flipped' : ''}`} key={index} onClick={() => setFlippedCards((current) => flipped ? current.filter((item) => item !== index) : [...current, index])}><small>{flipped ? 'ANSWER' : `CARD ${index + 1}`}</small><span>{flipped ? card.back : card.front}</span><small>Click to {flipped ? 'see prompt' : 'reveal answer'}</small></button> })}</div>
    }
    if (result.tool === 'extract') {
      const tables = Array.isArray(data.tables) ? data.tables as { title?: string; columns?: string[]; rows?: unknown[][] }[] : []
      return <section className="studio-results-section"><div className="studio-result-heading"><h3>Extracted tables</h3>{tables.length > 0 && <button className="secondary" onClick={exportCsv}><Download size={15}/>Export CSV</button>}</div>{tables.length ? tables.map((table, index) => <div className="extracted-table-wrap" key={index}><h4>{table.title ?? `Table ${index + 1}`}</h4><div className="table-scroll"><table><thead><tr>{(table.columns ?? []).map((column, i) => <th key={i}>{column}</th>)}</tr></thead><tbody>{(table.rows ?? []).map((row, rowIndex) => <tr key={rowIndex}>{row.map((cell, cellIndex) => <td key={cellIndex}>{String(cell ?? '')}</td>)}</tr>)}</tbody></table></div></div>) : <p className="muted">The model did not find a table in the supplied pages.</p>}</section>
    }
    const branches = Array.isArray(data.branches) ? data.branches as MindMapNode[] : []
    return <section className="mindmap"><h3>{String(data.root ?? 'Main idea')}</h3><ul>{branches.map((branch, index) => mindMapNode(branch, String(index)))}</ul></section>
  }

  return <div className="page ai-studio-page dm-page dm-studio-page">
    <header className="dm-page-heading dm-studio-heading"><div><div className="dm-page-kicker"><span>WORKSPACE</span><span>/</span><span>AI TOOLS</span></div><h1>AI Studio</h1><p>Turn selected sources into grounded analysis, study materials, and structured outputs.</p></div>{result ? <button className="secondary" onClick={() => downloadFile(`documind-${result.tool}.json`, JSON.stringify(result, null, 2), 'application/json')}><FileJson size={16}/>Export JSON</button> : <span className={`studio-provider-badge ${provider === 'mock' ? 'mock' : ''}`}>{provider === 'mock' ? 'Development mock' : 'Configured provider'}</span>}</header>
    {provider === 'mock' && <div className="mock-provider-notice" role="note">AI Studio needs a configured language model. The current development mock only quotes retrieved passages and does not create summaries or study tools.</div>}
    <Toast message={error} tone="error" onClose={() => setError('')}/>
    <Toast message={success} tone="success" onClose={() => setSuccess('')}/>
    <div className="studio-layout dm-studio-workbench">
      <section className="panel studio-controls dm-studio-source-panel">
        <div className="panel-header"><div><p className="eyebrow">01 · SELECT SOURCES</p><h2>Your documents</h2></div><span>{selected.length}/2</span></div>
        {loadingDocuments ? <div className="inline-loading" role="status">Loading processed documents...</div> : documents.length ? <div className="studio-documents">{documents.map((document) => <label className={`studio-document${selected.includes(document.id) ? ' selected' : ''}`} key={document.id}><input type="checkbox" checked={selected.includes(document.id)} disabled={!selected.includes(document.id) && selected.length === 2} onChange={() => toggleDocument(document.id)}/><span className="file-icon"><BookOpen size={17}/></span><span><strong>{document.title || document.original_filename}</strong><small>{document.page_count} pages · {document.status.toLowerCase()}</small></span>{selected.includes(document.id) && <Check size={16}/>}</label>)}</div> : <Empty icon={<BookOpen/>} title="No processed documents" copy="Upload and wait for a document to finish processing before using AI Studio."/>}
        <label className="studio-focus">Focus (optional)<input value={focus} onChange={(event) => setFocus(event.target.value)} placeholder="e.g. risks, deadlines, or financial assumptions" maxLength={500}/></label>
        <div className="studio-tool-grid"><p className="eyebrow">02 · CHOOSE A TOOL</p>{tools.map(({ id, title, description, icon: Icon }) => <button className={`studio-tool${activeTool === id ? ' active' : ''}`} key={id} onClick={() => { setActiveTool(id); setResult(null) }}><Icon size={18}/><span><strong>{title}</strong><small>{description}</small></span></button>)}</div>
        <button className="primary studio-run" disabled={running || !hasCorrectSelection || provider === 'mock'} onClick={() => void runTool()}>{running ? <><LoaderCircle className="spin" size={17}/>Analyzing sources...</> : <><WandSparkles size={17}/>Generate {chosenTool.title}</>}</button>
        {activeTool === 'compare' && selected.length !== 2 && <small className="studio-hint">Select exactly two documents to compare.</small>}
        {activeTool !== 'compare' && selected.length === 0 && <small className="studio-hint">Select one or two documents to begin.</small>}
      </section>
      <section className="panel studio-output dm-studio-output-panel">
        <div className="panel-header"><div><p className="eyebrow">03 · GROUNDED RESULT</p><h2>{result ? chosenTool.title : 'Your analysis appears here'}</h2></div>{result && <span>{result.coverage.included_pages}/{result.coverage.available_pages} pages</span>}</div>
        {running ? <div className="studio-generating"><LoaderCircle className="spin" size={24}/><strong>Reading your sources</strong><p>Checking document evidence and preparing a structured result.</p></div> : result ? <>
          {!result.coverage.complete && <div className="studio-coverage-warning">This document exceeds the instant analysis context limit. The result covers {result.coverage.included_pages} of {result.coverage.available_pages} extracted pages.</div>}
          {!result.citations.length && <div className="studio-coverage-warning">The provider returned no source references that could be verified against the supplied pages. Review this result carefully.</div>}
          {renderResult()}
          {!!result.citations.length && <section className="studio-sources"><h3>Sources</h3>{result.citations.map((citation, index) => <button key={`${citation.document_id}-${citation.page_numbers.join('-')}-${index}`} onClick={() => navigate(`/documents?preview=${citation.document_id}&page=${citation.page_numbers[0] ?? 1}`)}><BookOpen size={15}/><span>{citation.document_name}</span><small>Page {citation.page_numbers.join(', ')}</small></button>)}</section>}
        </> : <Empty icon={<WandSparkles/>} title="Choose a tool to get started" copy="Outputs are generated from the selected processed documents and include source page references where available."/>}
      </section>
    </div>
  </div>
}

function ResultList({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null
  return <section className="studio-results-section"><h3>{title}</h3><ul>{items.map((item, index) => <li key={`${title}-${index}`}>{item}</li>)}</ul></section>
}
