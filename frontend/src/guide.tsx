// Author: Amol Navgire
import { useMemo, useState } from 'react'
import {
  AlertCircle,
  BookOpen,
  CheckCircle,
  ChevronDown,
  ChevronRight,
  Download,
  FileText,
  HelpCircle,
  Lightbulb,
  MessageSquare,
  Search,
  ShieldCheck,
  Star,
  Trash2,
  Upload,
} from 'lucide-react'
import './guide.css'

type GuideEntry = {
  id: string
  question: string
  answer: string
}

type GuideCategory = {
  id: string
  title: string
  icon: React.ReactNode
  intro: string
  steps?: { title: string; detail: string }[]
  entries: GuideEntry[]
}

const categories: GuideCategory[] = [
  {
    id: 'start',
    title: 'Getting Started',
    icon: <BookOpen size={18} />,
    intro: 'Everything you need to go from zero to your first grounded answer in a few minutes.',
    steps: [
      { title: 'Create an account', detail: 'Register with your email, a full name, and a password of at least 10 characters.' },
      { title: 'Sign in', detail: 'Log in to receive your secure access token. Your session is stored locally in the browser.' },
      { title: 'Upload a document', detail: 'Open the Documents screen and drop a PDF, TXT, DOCX, XLSX, CSV, PPTX, Markdown, or HTML file within the configured upload limit.' },
      { title: 'Ask a question', detail: 'Open AI Chat, create a conversation, and ask about the evidence in your files.' },
    ],
    entries: [
      { id: 'start-welcome', question: 'What is DocuMind AI?', answer: 'DocuMind AI is a document intelligence workspace. You upload documents, the app extracts and indexes their text, and you can then ask questions that are answered with citations pointing back to the exact source pages.' },
      { id: 'start-first-answer', question: 'How do I get my first answer?', answer: 'After uploading at least one COMPLETED document, open AI Chat, click the + button to create a conversation, type a question such as "What are the key terms in this contract?", and press Enter. The assistant answers using retrieved evidence and lists the source pages.' },
    ],
  },
  {
    id: 'account',
    title: 'Account & Security',
    icon: <ShieldCheck size={18} />,
    intro: 'How authentication, sessions, and your private data are protected.',
    entries: [
      { id: 'account-register', question: 'How do I create an account?', answer: 'Click "Create account" on the login screen, enter your full name, email, and a password (minimum 10 characters), then submit. You are signed in automatically and taken to the dashboard.' },
      { id: 'account-password', question: 'How is my password stored?', answer: 'Passwords are never stored in plain text. DocuMind hashes them with Argon2, an industry-standard, memory-hard password hashing algorithm, so even the server cannot recover your original password.' },
      { id: 'account-session', question: 'What happens when I sign out?', answer: 'Signing out clears your access and refresh tokens from this browser and revokes the refresh token on the server. Your documents and conversations remain safely stored and will reappear the next time you sign in.' },
      { id: 'account-privacy', question: 'Who can see my documents?', answer: 'Only you. Every document and conversation query is scoped to your user ID, so other accounts receive a "not found" response rather than another user\'s data. Your files are stored with generated filenames and served only to authenticated requests.' },
    ],
  },
  {
    id: 'documents',
    title: 'Managing Documents',
    icon: <FileText size={18} />,
    intro: 'Upload, organize, preview, and maintain your document library.',
    steps: [
      { title: 'Upload', detail: 'Drag a file onto the drop zone or browse. PDF, TXT, DOCX, XLSX, CSV, PPTX, Markdown, and HTML files within the configured upload limit are supported.' },
      { title: 'Wait for processing', detail: 'The status moves from UPLOADED to COMPLETED once pages are extracted, chunked, and embedded.' },
      { title: 'Organize', detail: 'Use the pencil button to edit the title, category, and tags. Star important files as favorites.' },
      { title: 'Preview & download', detail: 'Open the eye icon to preview a PDF inline, or the download icon to save a copy.' },
    ],
    entries: [
      { id: 'docs-formats', question: 'Which file types can I upload?', answer: 'PDF, Word (.docx), spreadsheet (.xlsx), presentation (.pptx), CSV, Markdown, HTML, and plain text documents are supported, up to the configured upload limit shown on the Documents screen. Scanned image-only PDFs require OCR and may not produce extractable text when OCR is unavailable.' },
      { id: 'docs-status', question: 'What do the status labels mean?', answer: 'UPLOADED means the file was received, PROCESSING means text is being extracted and indexed, COMPLETED means it is ready for search and chat, and FAILED means processing could not finish (the error is shown on the document).' },
      { id: 'docs-trash', question: 'Can I recover a deleted document?', answer: 'Yes. Deleted documents move to Trash, which you can open from the Documents screen. From there you can Restore a document or Delete permanently. Permanently deleted files and their extracted data cannot be recovered.' },
      { id: 'docs-duplicate', question: 'What happens if I upload the same file twice?', answer: 'DocuMind computes a SHA-256 hash of each upload and detects duplicates, so identical files are not indexed twice. You will be notified instead of creating a redundant copy.' },
    ],
  },
  {
    id: 'chat',
    title: 'AI Chat & Answers',
    icon: <MessageSquare size={18} />,
    intro: 'Ask grounded questions and understand how answers and citations are produced.',
    steps: [
      { title: 'Create a conversation', detail: 'Use the + button in the chat sidebar to start a new thread.' },
      { title: 'Choose context', detail: 'Optionally pick specific documents to scope the answer, or leave it on All.' },
      { title: 'Ask your question', detail: 'Type a question and press Enter. The assistant answers using retrieved evidence and cites the source chunks.' },
      { title: 'Manage threads', detail: 'Pin, rename, export, or delete conversations from the sidebar controls.' },
    ],
    entries: [
      { id: 'chat-citations', question: 'What are citations and why do they matter?', answer: 'Each answer includes citations listing the document name and page numbers that support it. This lets you verify the answer against the original source instead of trusting an unsupported claim.' },
      { id: 'chat-insufficient', question: 'What if the answer says evidence is insufficient?', answer: 'When the retrieved passages do not contain enough relevant information, the assistant reports insufficient evidence rather than inventing an answer. Try rephrasing the question or uploading a more relevant document.' },
      { id: 'chat-context', question: 'How do I limit answers to one document?', answer: 'Open the "Context" picker in the chat header and select the documents you want. Only those files are searched for that question. Choose "All" to search your entire library.' },
      { id: 'chat-export', question: 'Can I save a conversation?', answer: 'Yes. Use the download icon on a conversation in the sidebar to export it as a text file containing the questions, answers, and citations.' },
    ],
  },
  {
    id: 'tips',
    title: 'Tips & Best Practices',
    icon: <Lightbulb size={18} />,
    intro: 'Get better, faster, more accurate answers from your documents.',
    entries: [
      { id: 'tips-question', question: 'How should I phrase questions?', answer: 'Be specific and mention the topic or section you care about. "Summarize the payment terms in section 4" works better than "Tell me about the document". Specific questions retrieve more relevant evidence.' },
      { id: 'tips-upload', question: 'How can I improve extraction quality?', answer: 'Upload text-based (not scanned) PDFs for best results. Keep files under the size limit, and give documents clear titles, categories, and tags so they are easier to find and scope in chat.' },
      { id: 'tips-organize', question: 'How should I organize a large library?', answer: 'Use categories and tags consistently (for example Finance, Legal, HR) and star frequently used documents. The dashboard shows category counts so you can see how your library is distributed.' },
    ],
  },
  {
    id: 'faq',
    title: 'Troubleshooting & FAQ',
    icon: <AlertCircle size={18} />,
    intro: 'Common issues and how to resolve them quickly.',
    entries: [
      { id: 'faq-preview-blank', question: 'The PDF preview is blank. What should I do?', answer: 'Confirm the document finished processing (status COMPLETED) and that the file exists in storage. Previews are served only to authenticated requests, so make sure you are still signed in.' },
      { id: 'faq-upload-fails', question: 'My upload fails. Why?', answer: 'Check that the file is a supported format (PDF, TXT, DOCX, XLSX, CSV, PPTX, Markdown, or HTML), is within the configured upload limit, and is valid and uncorrupted. Scanned image-only PDFs may finish with little or no content when OCR is unavailable.' },
      { id: 'faq-401', question: 'I get a 401 or "Missing bearer token" error.', answer: 'Your session token is missing or expired. Sign out and sign in again to refresh your access token. If the problem persists, clear the site data for this app in your browser.' },
      { id: 'faq-404', question: 'I get a 404 for a document or chat.', answer: 'The resource either does not exist or belongs to a different account. Ownership checks are intentionally strict, so you can only access your own documents and conversations.' },
    ],
  },
]

function matches(entry: GuideEntry, query: string) {
  if (!query) return true
  const haystack = entry.question + ' ' + entry.answer
  return haystack.toLowerCase().includes(query.toLowerCase())
}

function GuideSection({ category: cat, query }: { category: GuideCategory; query: string }) {
  const [openId, setOpenId] = useState<string | null>(null)
  const visibleEntries = cat.entries.filter((entry) => matches(entry, query))
  const visibleSteps = (cat.steps || []).filter(
    (step) => !query || (step.title + ' ' + step.detail).toLowerCase().includes(query.toLowerCase()),
  )

  if (query && visibleEntries.length === 0 && visibleSteps.length === 0) return null

  return (
    <section className='guide-card'>
      <header className='guide-card-head'>
        <div className='guide-card-icon'>{cat.icon}</div>
        <div>
          <h2>{cat.title}</h2>
          <p>{cat.intro}</p>
        </div>
      </header>

      {visibleSteps.length > 0 && (
        <ol className='guide-steps'>
          {visibleSteps.map((step, index) => (
            <li key={step.title}>
              <span className='guide-step-num'>{index + 1}</span>
              <div>
                <strong>{step.title}</strong>
                <p>{step.detail}</p>
              </div>
            </li>
          ))}
        </ol>
      )}

      <div className='guide-accordion'>
        {visibleEntries.map((entry) => {
          const open = openId === entry.id
          return (
            <div className={'guide-item' + (open ? ' open' : '')} key={entry.id}>
              <button
                className='guide-question'
                aria-expanded={open}
                onClick={() => setOpenId(open ? null : entry.id)}
              >
                <span>{entry.question}</span>
                {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
              </button>
              {open && <div className='guide-answer'>{entry.answer}</div>}
            </div>
          )
        })}
      </div>
    </section>
  )
}

export default function Guide() {
  const [query, setQuery] = useState('')

  const results = useMemo(() => {
    const q = query.trim()
    if (!q) return categories
    return categories
      .map((category) => ({
        ...category,
        entries: category.entries.filter((entry) => matches(entry, q)),
        steps: (category.steps || []).filter((step) =>
          (step.title + ' ' + step.detail).toLowerCase().includes(q.toLowerCase()),
        ),
      }))
      .filter((category) => category.entries.length > 0 || (category.steps && category.steps.length > 0))
  }, [query])

  return (
    <div className='page guide-page'>
      <header className='page-header'>
        <div>
          <p className='eyebrow'>HELP CENTER</p>
          <h1>User Guidance Manual</h1>
          <p className='muted guide-subtitle'>
            A complete guide to using DocuMind AI — from your first upload to grounded answers.
          </p>
        </div>
      </header>

      <div className='guide-search'>
        <Search size={18} />
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder='Search the manual (e.g. upload, citations, password)'
          aria-label='Search the user manual'
        />
      </div>

      <div className='guide-quicklinks'>
        <span className='guide-quicklink'><Upload size={15} /> Upload documents</span>
        <span className='guide-quicklink'><MessageSquare size={15} /> Ask questions in AI Chat</span>
        <span className='guide-quicklink'><Download size={15} /> Preview & download</span>
        <span className='guide-quicklink'><Star size={15} /> Favorite important files</span>
        <span className='guide-quicklink'><Trash2 size={15} /> Recover from Trash</span>
        <span className='guide-quicklink'><CheckCircle size={15} /> Track processing status</span>
      </div>

      {results.length === 0 ? (
        <div className='guide-empty'>
          <div className='guide-empty-icon'><HelpCircle size={26} /></div>
          <strong>No matching topics</strong>
          <p>Try a different keyword such as 'upload', 'chat', or 'security'.</p>
        </div>
      ) : (
        <div className='guide-grid'>
          {results.map((category) => (
            <GuideSection key={category.id} category={category} query={query.trim()} />
          ))}
        </div>
      )}

      <footer className='guide-footer'>
        <Lightbulb size={16} />
        <span>Tip: use the search box above to jump straight to the answer you need.</span>
      </footer>
    </div>
  )
}
