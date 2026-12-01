// Author: Amol Navgire
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { CheckCircle, Download, MessageSquare, Mic, Pencil, Pin, Plus, Search, Send, Speaker, Square, Trash2, X } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { api, getAccessibleWorkspaces, streamChat, type ChatMessage, type Conversation, type DocumentItem, type Workspace } from '../api'
import { ConfirmDialog, CitationList, Toast } from '../components/ui'
import { errorMessage } from '../utils/errors'

type SpeechResultEvent = Event & { results: ArrayLike<ArrayLike<{ transcript: string }>> }
type SpeechRecognitionLike = {
  lang: string
  interimResults: boolean
  onresult: ((event: SpeechResultEvent) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}
type SpeechWindow = Window & {
  SpeechRecognition?: new () => SpeechRecognitionLike
  webkitSpeechRecognition?: new () => SpeechRecognitionLike
}

export default function ChatPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const endOfMessages = useRef<HTMLDivElement | null>(null)
  const streamController = useRef<AbortController | null>(null)
  const speechRecognition = useRef<SpeechRecognitionLike | null>(null)
  const speechBase = useRef('')
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [active, setActive] = useState<string | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [question, setQuestion] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [chatSearch, setChatSearch] = useState('')
  const [deleteId, setDeleteId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [contextDocuments, setContextDocuments] = useState<DocumentItem[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [newWorkspaceId, setNewWorkspaceId] = useState(() => localStorage.getItem('documind.chatWorkspace') || '')
  const [selectedContext, setSelectedContext] = useState<string[]>([])
  const [llmProvider, setLlmProvider] = useState('')
  const [listening, setListening] = useState(false)
  const [renameValue, setRenameValue] = useState('')
  const requestedConversation = searchParams.get('conversation')

  async function loadConversations() {
    try {
      const { data } = await api.get<Conversation[]>('/conversations')
      setConversations(data)
      if (requestedConversation && data.some((item) => item.id === requestedConversation)) setActive(requestedConversation)
      else if (!active && data[0]) setActive(data[0].id)
    } catch (err) { setError(errorMessage(err, 'Could not load conversations')) }
  }
  useEffect(() => {
    void loadConversations()
    api.get<DocumentItem[]>('/documents', { params: { page_size: 100 } }).then(({ data }) => setContextDocuments(data)).catch((err: unknown) => setError(errorMessage(err, 'Could not load documents for chat context')))
    getAccessibleWorkspaces().then((items) => {
      setWorkspaces(items)
      if (newWorkspaceId && !items.some((workspace) => workspace.id === newWorkspaceId)) {
        setNewWorkspaceId('')
        localStorage.removeItem('documind.chatWorkspace')
      }
    }).catch((err: unknown) => console.warn('Could not load conversation workspaces', err))
    api.get<{ llm_provider: string }>('/health').then(({ data }) => setLlmProvider(data.llm_provider)).catch((err: unknown) => console.warn('Could not read the configured chat provider', err))
  }, [])
  useEffect(() => {
    if (requestedConversation && conversations.some((item) => item.id === requestedConversation)) setActive(requestedConversation)
  }, [requestedConversation, conversations])
  useEffect(() => { setSelectedContext([]) }, [active])
  useEffect(() => {
    streamController.current?.abort()
    streamController.current = null
    if (!active) { setMessages([]); return }
    let mounted = true
    api.get<{ messages: ChatMessage[] }>(`/conversations/${active}`).then(({ data }) => {
      if (mounted) setMessages(data.messages)
    }).catch((err: unknown) => {
      if (mounted) { setMessages([]); setError(errorMessage(err, 'Could not load chat history')) }
    })
    return () => { mounted = false; streamController.current?.abort() }
  }, [active])
  useEffect(() => {
    endOfMessages.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages])
  useEffect(() => () => {
    speechRecognition.current?.stop()
    window.speechSynthesis?.cancel()
  }, [])

  async function createConversation() {
    try { const { data } = await api.post('/conversations', { title: 'New question thread', workspace_id: newWorkspaceId || null }); setConversations((items) => [data, ...items]); setActive(data.id); setMessages([]); setSelectedContext([]); setSuccess('Conversation created') }
    catch (err) { setError(errorMessage(err, 'Could not create conversation')) }
  }

  async function deleteConversation() {
    if (!deleteId) return
    setDeleting(true)
    try {
      await api.delete(`/conversations/${deleteId}`)
      const remaining = conversations.filter((item) => item.id !== deleteId)
      setConversations(remaining)
      if (active === deleteId) { setActive(remaining[0]?.id || null); setMessages([]) }
      setDeleteId(null); setSuccess('Conversation deleted')
    } catch (err) { setError(errorMessage(err, 'Could not delete conversation')) }
    finally { setDeleting(false) }
  }

  async function renameConversation(id: string) {
    const title = renameValue.trim()
    if (!title) return
    try {
      const { data } = await api.patch(`/conversations/${id}`, { title })
      setConversations((items) => items.map((item) => item.id === id ? data : item))
      setRenamingId(null); setRenameValue(''); setSuccess('Conversation renamed')
    } catch (err) { setError(errorMessage(err, 'Could not rename conversation')) }
  }

  async function togglePin(item: Conversation) {
    try {
      const { data } = await api.patch(`/conversations/${item.id}`, { title: item.title, is_pinned: !item.is_pinned })
      setConversations((items) => items.map((entry) => entry.id === item.id ? data : entry)); setSuccess(data.is_pinned ? 'Conversation pinned' : 'Conversation unpinned')
    } catch (err) { setError(errorMessage(err, 'Could not update conversation')) }
  }

  async function exportConversation(item: Conversation) {
    try {
      const response = await api.get(`/conversations/${item.id}/export`, { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = `conversation-${item.title.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}.txt`; anchor.click(); URL.revokeObjectURL(url)
    } catch (err) { setError(errorMessage(err, 'Could not export conversation')) }
  }

  async function send(event: FormEvent) {
    event.preventDefault()
    if (!active || !question.trim()) return
    setSending(true); setError('')
    const text = question; setQuestion('')
    const answerId = crypto.randomUUID()
    const controller = new AbortController()
    streamController.current = controller
    setMessages((items) => [...items, { id: crypto.randomUUID(), role: 'user', content: text }, { id: answerId, role: 'assistant', content: '', streaming: true }])
    try {
      for await (const event of streamChat(active, { question: text, document_ids: selectedContext.length ? selectedContext : null }, controller.signal)) {
        if (event.type === 'answer') {
          setMessages((items) => items.map((item) => item.id === answerId ? { ...item, content: item.content + event.content } : item))
        } else if (event.type === 'complete') {
          setMessages((items) => items.map((item) => item.id === answerId ? {
            ...item,
            streaming: false,
            metadata: { citations: event.citations, insufficient_evidence: event.insufficient_evidence },
          } : item))
          void loadConversations()
        } else if (event.type === 'error') {
          throw new Error(event.message)
        }
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(errorMessage(err, 'Answer request failed'))
      setMessages((items) => items.map((item) => item.id === answerId ? { ...item, streaming: false } : item))
    } finally {
      if (streamController.current === controller) streamController.current = null
      setSending(false)
    }
  }

  function toggleVoiceInput() {
    if (listening) {
      speechRecognition.current?.stop()
      return
    }
    const browserWindow = window as SpeechWindow
    const Recognition = browserWindow.SpeechRecognition ?? browserWindow.webkitSpeechRecognition
    if (!Recognition) {
      setError('Voice input is not supported by this browser. You can still type your question.')
      return
    }
    const recognition = new Recognition()
    speechRecognition.current = recognition
    speechBase.current = question.trim()
    recognition.lang = navigator.language || 'en-US'
    recognition.interimResults = true
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results).map((result) => result[0]?.transcript ?? '').join(' ').trim()
      setQuestion([speechBase.current, transcript].filter(Boolean).join(' '))
    }
    recognition.onerror = () => {
      setListening(false)
      setError('Voice input stopped. Check your microphone permission and try again.')
    }
    recognition.onend = () => { setListening(false); speechRecognition.current = null }
    try { recognition.start(); setListening(true) }
    catch { setError('Could not start voice input. Check your microphone permission.') }
  }

  function readMessageAloud(content: string) {
    if (!('speechSynthesis' in window)) {
      setError('Text-to-speech is not supported by this browser.')
      return
    }
    window.speechSynthesis.cancel()
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(content))
  }

  const visibleChats = conversations.filter((item) => item.title.toLowerCase().includes(chatSearch.toLowerCase())).sort((a, b) => Number(b.is_pinned) - Number(a.is_pinned))
  const activeConversation = conversations.find((item) => item.id === active)
  const scopedContextDocuments = activeConversation?.workspace_id
    ? contextDocuments.filter((doc) => doc.workspace_id === activeConversation.workspace_id)
    : !activeConversation && newWorkspaceId
      ? contextDocuments.filter((doc) => doc.workspace_id === newWorkspaceId)
      : contextDocuments

  return <div className="chat-layout dm-chat-workspace">
    <aside className="conversation-list dm-chat-history">
      <div className="chat-heading dm-chat-history-heading"><div><p className="eyebrow">YOUR WORKSPACE</p><h1>Conversations</h1></div><button className="icon-button" title="New conversation" onClick={createConversation}><Plus size={18}/></button></div>
      <div className="chat-search"><Search size={15}/><input value={chatSearch} onChange={(event) => setChatSearch(event.target.value)} placeholder="Search chats" aria-label="Search chats"/></div>
      {visibleChats.map((item) => <div className={active === item.id ? 'conversation-item active' : 'conversation-item'} key={item.id}>
        {renamingId === item.id ? <form className="rename-row" onSubmit={(event) => { event.preventDefault(); renameConversation(item.id) }}><input autoFocus value={renameValue} onChange={(event) => setRenameValue(event.target.value)} aria-label="Conversation title"/><button type="submit" title="Save title"><CheckCircle size={15}/></button><button type="button" title="Cancel rename" onClick={() => setRenamingId(null)}><X size={15}/></button></form> : <>
          <button className="conversation-main" onClick={() => { setActive(item.id); navigate(`/chat?conversation=${item.id}`) }}><MessageSquare size={16}/><span>{item.title}</span></button>
          <button className={`conversation-action${item.is_pinned ? ' favorite' : ''}`} title={item.is_pinned ? 'Unpin conversation' : 'Pin conversation'} onClick={() => togglePin(item)}><Pin size={14} fill={item.is_pinned ? 'currentColor' : 'none'}/></button>
          <button className="conversation-action" title="Export conversation" onClick={() => exportConversation(item)}><Download size={14}/></button>
          <button className="conversation-action" title="Rename conversation" onClick={() => { setRenamingId(item.id); setRenameValue(item.title) }}><Pencil size={14}/></button>
          <button className="conversation-action danger-action" title="Delete conversation" onClick={() => setDeleteId(item.id)}><Trash2 size={14}/></button>
        </>}
      </div>)}
      {!visibleChats.length && <div className="chat-empty">{chatSearch ? 'No matching chats' : <><p>No conversations yet</p><button className="secondary" onClick={createConversation}>Start a conversation</button></>}</div>}
    </aside>
    <section className="chat-pane dm-chat-main">
      <div className="chat-header dm-chat-toolbar"><div><p className="eyebrow">{llmProvider === 'mock' ? 'DEVELOPMENT MOCK' : 'AI ASSISTANT'}</p><h2>{activeConversation?.title || 'Ask your knowledge base'}</h2></div><label className="chat-workspace-select">Workspace<select value={newWorkspaceId} onChange={(event) => { setNewWorkspaceId(event.target.value); setSelectedContext([]); if (event.target.value) localStorage.setItem('documind.chatWorkspace', event.target.value); else localStorage.removeItem('documind.chatWorkspace') }}><option value="">Personal library</option>{workspaces.map((workspace) => <option key={workspace.id} value={workspace.id}>{workspace.organization_name} · {workspace.name}</option>)}</select></label>{scopedContextDocuments.length > 0 && <details className="context-picker"><summary>Sources · {selectedContext.length || 'All'}</summary><div>{scopedContextDocuments.map((doc) => <label key={doc.id}><input type="checkbox" checked={selectedContext.includes(doc.id)} onChange={() => setSelectedContext((items) => items.includes(doc.id) ? items.filter((id) => id !== doc.id) : [...items, doc.id])}/><span>{doc.original_filename}</span></label>)}</div></details>}</div>
      {llmProvider === 'mock' && <div className="mock-provider-notice" role="note">Development mock is active. Responses quote retrieved text; no language model is being called.</div>}
      <div className="messages dm-chat-messages">{messages.length ? messages.map((message) => <article className={`message ${message.role}`} key={message.id}>{message.role === 'assistant' ? <><ReactMarkdown>{message.content}</ReactMarkdown>{message.streaming && <span className="typing-cursor" aria-label="Generating answer">▍</span>}{message.content && !message.streaming && <button className="message-speak" title="Read answer aloud" onClick={() => readMessageAloud(message.content)}><Speaker size={14}/>Listen</button>}</> : <p>{message.content}</p>}<CitationList citations={message.metadata?.citations || []} onSelect={(citation) => navigate(`/documents?preview=${citation.document_id}&page=${citation.page_numbers[0] ?? 1}`)}/></article>) : <div className="assistant-welcome dm-assistant-welcome"><span className="assistant-welcome-icon"><MessageSquare size={22}/></span><p className="eyebrow">GROUNDED IN YOUR DOCUMENTS</p><h2>What would you like to understand?</h2><p>Ask a question to get an answer with source citations, or start with one of these prompts.</p><div className="assistant-prompts"><button onClick={() => setQuestion('Summarize the key decisions and open actions')}>Summarize decisions and actions</button><button onClick={() => setQuestion('What risks or deadlines should I review?')}>Find risks and deadlines</button><button onClick={() => setQuestion('Compare the selected documents and identify differences')}>Compare selected sources</button></div></div>}<div ref={endOfMessages}/></div>
      <Toast message={error} tone="error" onClose={() => setError('')} />
      <Toast message={success} tone="success" onClose={() => setSuccess('')} />
      <form className="composer" onSubmit={send}><input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder={listening ? 'Listening… speak your question' : 'Ask about your documents...'} aria-label="Your question" /><button className={`icon-button voice-input${listening ? ' listening' : ''}`} type="button" title={listening ? 'Stop voice input' : 'Ask by voice'} aria-pressed={listening} onClick={toggleVoiceInput}><Mic size={17}/></button><button className="send" disabled={sending || !active || !question.trim()} title="Send question"><Send size={18}/></button>{sending && <button className="secondary stop-generation" type="button" title="Stop generation" onClick={() => streamController.current?.abort()}><Square size={14}/>Stop</button>}</form>
    </section>
    <ConfirmDialog open={Boolean(deleteId)} title="Delete conversation?" description="This permanently removes the chat and all of its questions and answers." confirmLabel="Delete chat" busy={deleting} onCancel={() => setDeleteId(null)} onConfirm={deleteConversation}/>
  </div>
}

