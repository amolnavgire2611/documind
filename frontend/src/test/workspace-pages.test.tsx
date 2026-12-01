// Author: Amol Navgire
import { AxiosHeaders, type AxiosResponse } from 'axios'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { api, getAccessibleWorkspaces, streamChat, type Conversation, type DocumentCollection, type StreamEvent } from '../api'
import ChatPage from '../pages/ChatPage'
import Collections from '../pages/Collections'
import Documents from '../pages/Documents'

vi.mock('../api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
  getAccessibleWorkspaces: vi.fn(),
  streamChat: vi.fn(),
}))

function ok<T>(data: T, headers: AxiosResponse<T>['headers'] = {}): AxiosResponse<T> {
  return {
    data,
    status: 200,
    statusText: 'OK',
    headers,
    config: { headers: new AxiosHeaders() },
  }
}

function renderInRouter(ui: React.ReactNode, initialEntry = '/') {
  return render(<MemoryRouter initialEntries={[initialEntry]}>{ui}</MemoryRouter>)
}

const conversation: Conversation = {
  id: 'conversation-1',
  title: 'Source review',
  is_pinned: false,
  created_at: '2026-11-30T00:00:00Z',
  updated_at: '2026-11-30T00:00:00Z',
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
    configurable: true,
    value: vi.fn(),
  })
  vi.mocked(getAccessibleWorkspaces).mockResolvedValue([])
  vi.mocked(api.get).mockImplementation(async (url) => {
    if (url === '/documents/limits') return ok({ max_upload_size_mb: 25 })
    if (url === '/documents') return ok([], { 'x-total-count': '0' })
    if (url === '/documents/folders') return ok([])
    if (url === '/documents/categories' || url === '/documents/tags') return ok([])
    if (url === '/conversations') return ok([])
    if (url === '/health') return ok({ llm_provider: 'mock' })
    if (url === '/auth/me') return ok({ full_name: 'QA Member' })
    if (url === '/notifications' || url === '/organizations') return ok([])
    return ok([])
  })
  vi.mocked(api.post).mockResolvedValue(ok({}))
  vi.mocked(api.patch).mockResolvedValue(ok({}))
  vi.mocked(api.delete).mockResolvedValue(ok({}))
})

describe('application navigation', () => {
  it('navigates from the sidebar to the Documents page', async () => {
    localStorage.setItem('documind.authenticated', 'true')
    window.history.replaceState({}, '', '/dashboard')

    render(<App />)
    const navigation = await screen.findByRole('navigation', { name: 'Workspace sections' })
    fireEvent.click(within(navigation).getByRole('link', { name: 'Documents' }))

    await waitFor(() => expect(window.location.pathname).toBe('/documents'))
  })
})

describe('Knowledge Hub', () => {
  it('shows the collection loading state before rendering the empty state', async () => {
    let resolveFolders: ((value: AxiosResponse<DocumentCollection[]>) => void) | undefined
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === '/documents/folders') {
        return new Promise((resolve) => { resolveFolders = resolve })
      }
      return Promise.resolve(ok([]))
    })

    renderInRouter(<Collections />)
    expect(screen.getByLabelText('Loading collections')).toBeInTheDocument()
    resolveFolders?.(ok([]))

    expect(await screen.findByRole('heading', { name: 'Start with a collection' })).toBeInTheDocument()
  })

  it('creates a collection and renders its saved card', async () => {
    let collections: DocumentCollection[] = []
    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url === '/documents/folders') return ok(collections)
      return ok([])
    })
    vi.mocked(api.post).mockImplementation(async (url, payload) => {
      if (url === '/documents/folders') {
        const created = { id: 'collection-1', name: (payload as { name: string }).name, document_count: 0 }
        collections = [created]
        return ok(created)
      }
      return ok({})
    })

    renderInRouter(<Collections />)
    fireEvent.click(await screen.findByRole('button', { name: 'Create your first collection' }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.change(within(dialog).getByLabelText('Collection name'), { target: { value: 'Policy library' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create collection' }))

    expect(await screen.findByRole('button', { name: /Policy library/ })).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/documents/folders', { name: 'Policy library' })
    expect(await screen.findByText('Collection created')).toBeInTheDocument()
  })

  it('surfaces collection API errors', async () => {
    vi.mocked(api.get).mockRejectedValue(new Error('Collection service unavailable'))
    renderInRouter(<Collections />)

    expect(await screen.findByRole('alert')).toHaveTextContent('Collection service unavailable')
  })
})

describe('Documents', () => {
  it('applies the selected status filter to the document request', async () => {
    renderInRouter(<Documents />)
    await screen.findByRole('heading', { name: 'Documents' })
    fireEvent.change(screen.getByRole('combobox', { name: 'Filter document status' }), { target: { value: 'FAILED' } })

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/documents', expect.objectContaining({
        params: expect.objectContaining({ status: 'FAILED' }),
      }))
    })
  })

  it('rejects unsupported files without calling the upload API', async () => {
    const { container } = renderInRouter(<Documents />)
    const input = container.querySelector<HTMLInputElement>('input[type="file"]')
    if (!input) throw new Error('Document upload input was not rendered')
    fireEvent.change(input, { target: { files: [new File(['bad'], 'payload.exe')] } })

    expect(await screen.findByText('payload.exe is not a supported document format')).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalledWith('/documents', expect.anything(), expect.anything())
  })

  it('uploads supported files and reports the queued success state', async () => {
    renderInRouter(<Documents />)
    const input = document.querySelector<HTMLInputElement>('input[type="file"]')
    if (!input) throw new Error('Document upload input was not rendered')
    fireEvent.change(input, { target: { files: [new File(['hello'], 'notes.txt', { type: 'text/plain' })] } })

    expect(await screen.findByText('1 document uploaded and queued for processing')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/documents', expect.any(FormData), expect.objectContaining({
      onUploadProgress: expect.any(Function),
    }))
  })
})

describe('AI Assistant', () => {
  it('surfaces conversation-loading API errors', async () => {
    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url === '/conversations') throw new Error('Conversation service unavailable')
      if (url === '/documents') return ok([])
      if (url === '/health') return ok({ llm_provider: 'mock' })
      return ok([])
    })
    renderInRouter(<ChatPage />)

    expect(await screen.findByText('Conversation service unavailable')).toBeInTheDocument()
  })

  it('shows the empty state and creates a conversation', async () => {
    vi.mocked(api.post).mockImplementation(async (url) => url === '/conversations' ? ok(conversation) : ok({}))
    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url === '/conversations') return ok([])
      if (url === '/conversations/conversation-1') return ok({ messages: [] })
      if (url === '/documents') return ok([])
      if (url === '/health') return ok({ llm_provider: 'mock' })
      return ok([])
    })
    renderInRouter(<ChatPage />)

    expect(await screen.findByRole('heading', { name: 'What would you like to understand?' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Start a conversation' }))

    expect(await screen.findByRole('heading', { name: 'Source review' })).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/conversations', { title: 'New question thread', workspace_id: null })
  })

  it('renders streamed answers and their source citations', async () => {
    const citation = {
      document_id: 'document-1',
      document_name: 'policy.txt',
      page_numbers: [2],
      chunk_id: 'chunk-1',
      excerpt: 'Approved policy source',
    }
    async function* answerEvents(): AsyncGenerator<StreamEvent> {
      yield { type: 'answer', content: 'The policy requires review.' }
      yield { type: 'complete', insufficient_evidence: false, citations: [citation] }
    }
    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url === '/conversations') return ok([conversation])
      if (url === '/conversations/conversation-1') return ok({ messages: [] })
      if (url === '/documents') return ok([])
      if (url === '/health') return ok({ llm_provider: 'mock' })
      return ok([])
    })
    vi.mocked(streamChat).mockImplementation(() => answerEvents())
    renderInRouter(<ChatPage />)

    await screen.findByRole('heading', { name: 'Source review' })
    const question = await screen.findByRole('textbox', { name: 'Your question' })
    fireEvent.change(question, { target: { value: 'What does the policy require?' } })
    fireEvent.click(screen.getByTitle('Send question'))

    expect(await screen.findByText('The policy requires review.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'policy.txt · p. 2' })).toBeInTheDocument()
    expect(streamChat).toHaveBeenCalledWith('conversation-1', {
      question: 'What does the policy require?',
      document_ids: null,
    }, expect.any(AbortSignal))
  })
})
