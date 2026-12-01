// Author: Amol Navgire
import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'

export const api = axios.create({ baseURL: '/api/v1', withCredentials: true })

function csrfToken() {
  const value = document.cookie.split('; ').find((cookie) => cookie.startsWith('documind_csrf='))?.split('=').slice(1).join('=')
  return value ? decodeURIComponent(value) : ''
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('documind.access')
  if (token) config.headers.Authorization = `Bearer ${token}`
  if (!['get', 'head', 'options'].includes((config.method || 'get').toLowerCase())) {
    const csrf = csrfToken()
    if (csrf) config.headers['X-CSRF-Token'] = csrf
  }
  return config
})

export type TokenPair = { access_token: string; refresh_token: string; token_type: 'bearer' }
let refreshInFlight: Promise<void> | null = null

function refreshAccessToken() {
  if (!csrfToken()) return Promise.reject(new Error('The session CSRF token is unavailable'))
  refreshInFlight ??= axios
    .post('/api/v1/auth/session/refresh', {}, { withCredentials: true, headers: { 'X-CSRF-Token': csrfToken() } })
    .then(() => undefined)
    .finally(() => { refreshInFlight = null })
  return refreshInFlight
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const request = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
    const url = request?.url ?? ''
    if (
      error.response?.status !== 401 ||
      !request ||
      request._retried ||
      url.includes('/auth/login') ||
      url.includes('/auth/register') ||
      url.includes('/auth/refresh') ||
      url.includes('/auth/session/login') ||
      url.includes('/auth/session/refresh') ||
      url.includes('/auth/session/upgrade')
    ) {
      return Promise.reject(error)
    }

    if (!csrfToken() && !localStorage.getItem('documind.refresh')) {
      window.dispatchEvent(new Event('documind:unauthenticated'))
      return Promise.reject(error)
    }

    request._retried = true
    try {
      await refreshAccessToken()
      return api(request)
    } catch (refreshError) {
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
      localStorage.removeItem('documind.authenticated')
      window.dispatchEvent(new Event('documind:unauthenticated'))
      return Promise.reject(refreshError)
    }
  },
)

export type DashboardStatistics = {
  total_documents: number
  completed_documents: number
  processing_documents: number
  failed_documents: number
  favorite_documents: number
  storage_bytes: number
  total_pages_processed: number
  conversation_count: number
  answered_questions: number
  category_counts: Record<string, number>
}

export type ChatMessage = {
  id: string
  role: 'user' | 'assistant'
  content: string
  metadata?: {
    citations?: Citation[]
    insufficient_evidence?: boolean
  } | null
  created_at?: string
  streaming?: boolean
}

export type StreamEvent =
  | { type: 'started'; conversation_id: string }
  | { type: 'retrieved'; chunk_count: number; query_info: Record<string, unknown> }
  | { type: 'answer'; content: string }
  | { type: 'complete'; insufficient_evidence: boolean; citations: Citation[] }
  | { type: 'error'; message: string }

export async function* streamChat(
  conversationId: string,
  payload: { question: string; document_ids: string[] | null },
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const endpoint = `${api.defaults.baseURL}/conversations/${conversationId}/stream`
  const send = () => fetch(endpoint, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(csrfToken() ? { 'X-CSRF-Token': csrfToken() } : {}) },
    body: JSON.stringify(payload),
    signal,
  })
  let response = await send()
  if (response.status === 401) {
    if (csrfToken()) {
      try {
        await refreshAccessToken()
        response = await send()
      } catch {
        localStorage.removeItem('documind.access')
        localStorage.removeItem('documind.refresh')
        localStorage.removeItem('documind.authenticated')
      }
    }
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: string } | null
    if (response.status === 401) window.dispatchEvent(new Event('documind:unauthenticated'))
    throw new Error(body?.detail || `Chat request failed (${response.status})`)
  }
  if (!response.body) throw new Error('Streaming is unavailable in this browser')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    buffer += decoder.decode(value, { stream: !done })
    let separator = buffer.indexOf('\n\n')
    while (separator >= 0) {
      const frame = buffer.slice(0, separator)
      buffer = buffer.slice(separator + 2)
      const data = frame
        .split(/\r?\n/)
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trimStart())
        .join('\n')
      if (data) yield JSON.parse(data) as StreamEvent
      separator = buffer.indexOf('\n\n')
    }
    if (done) break
  }
}

export type DocumentItem = {
  id: string
  workspace_id?: string | null
  original_filename: string
  mime_type: string
  file_size: number
  status: 'UPLOADED' | 'QUEUED' | 'PROCESSING' | 'COMPLETED' | 'FAILED' | 'CANCELLED'
  page_count: number
  title: string | null
  processing_error: string | null
  folder_id: string | null
  tags: string[]
  category: string
  is_favorite: boolean
  deleted_at: string | null
  last_accessed_at: string | null
  created_at: string
}

export type DocumentAnalysis = {
  document_type?: string
  summary?: string
  keywords?: string[]
  action_items?: string[]
}

export type AITool = 'summary' | 'compare' | 'quiz' | 'flashcards' | 'extract' | 'mindmap'
export type AIToolResponse = {
  tool: AITool
  result: Record<string, unknown>
  citations: { document_id: string; document_name: string; page_numbers: number[] }[]
  coverage: { included_pages: number; available_pages: number; included_characters: number; complete: boolean }
}

export type Citation = {
  document_id: string
  document_name: string
  page_numbers: number[]
  chunk_id: string
  excerpt: string
}

export type Answer = {
  answer: string
  insufficient_evidence: boolean
  citations: Citation[]
}

export type Conversation = {
  id: string
  workspace_id?: string | null
  title: string
  is_pinned: boolean
  created_at: string
  updated_at: string
}

export type UserProfile = { id: string; email: string; full_name: string; is_active: boolean; created_at: string }
export type UserSession = { id: string; user_agent: string | null; ip_address: string | null; created_at: string; last_accessed_at: string; expires_at: string }
export type UsageSummary = { feature: string; total_requests: number; tokens_input: number; tokens_output: number; cost_cents: number }
export type SearchResult = { chunk_id: string; document_id: string; document_name: string; page_numbers: number[]; text: string; score: number }
export type NotificationItem = { id: string; type: string; title: string; body: string | null; data: Record<string, unknown> | null; is_read: boolean; read_at: string | null; created_at: string }
export type ActivityItem = { id: string; action: string; resource_type: string; resource_id: string | null; created_at: string }
export type DocumentClassification = {
  id: string
  document_id: string
  category: string
  subtype: string | null
  industry: string | null
  department: string | null
  business_function: string | null
  sensitivity: 'public' | 'internal' | 'confidential' | 'restricted'
  language: string
  confidence: number
  source: string
  status: string
  evidence: Record<string, unknown>
  corrected_at: string | null
  created_at: string
  updated_at: string
}
export type ExtractionField = { key: string; label?: string; type?: string; description?: string }
export type ExtractionTemplate = {
  id: string
  name: string
  document_category: string
  workspace_id: string | null
  fields: ExtractionField[]
  validation_rules: Array<Record<string, unknown>>
  approval_config: Record<string, unknown>
  ai_config: Record<string, unknown>
  status: 'active' | 'disabled' | 'archived'
  archived_at: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}
export type DocumentExtraction = {
  id: string
  document_id: string
  template_id: string | null
  status: string
  fields: Record<string, unknown>
  source_evidence: Record<string, unknown>
  confidence: number
  corrected_at: string | null
  created_at: string
  updated_at: string
}

export type Organization = { id: string; name: string; role: 'org_admin' | 'manager' | 'employee' | 'viewer'; created_at: string }
export type Workspace = { id: string; organization_id: string; department_id: string | null; name: string; role: string; created_at: string; organization_name?: string }
export type DocumentCollection = { id: string; name: string; document_count: number }

export async function getAccessibleWorkspaces() {
  const { data: organizations } = await api.get<Organization[]>('/organizations')
  const groups = await Promise.all(organizations.map(async (organization) => {
    const { data } = await api.get<Workspace[]>(`/organizations/${organization.id}/workspaces`)
    return data.map((workspace) => ({ ...workspace, organization_name: organization.name }))
  }))
  return groups.flat()
}
