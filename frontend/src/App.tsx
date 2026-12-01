// Author: Amol Navgire
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Activity, ArrowRight, Bell, BookOpen, Building2, ChartNoAxesCombined, ChevronDown, ClipboardCheck, Command, FileText, Folder, GitBranch, HelpCircle, History, Landmark, LayoutDashboard, LockKeyhole, LogOut, Menu, MessageSquare, Moon, PanelLeftClose, PanelLeftOpen, Plug, Search, Settings, ShieldCheck, Sparkles, Sun, Users, Workflow, X } from 'lucide-react'
import { api, getAccessibleWorkspaces, type Organization, type Workspace } from './api'
import { errorMessage } from './utils/errors'
import './custom.css'
import './advanced.css'
import './studio.css'
import './automation.css'
import './premium-pages.css'
import './redesign.css'

const Guide = lazy(() => import('./guide'))
const ChatPage = lazy(() => import('./pages/ChatPage'))
const DashboardPage = lazy(() => import('./pages/Dashboard'))
const DocumentsPage = lazy(() => import('./pages/Documents'))
const GlobalSearchPage = lazy(() => import('./pages/GlobalSearch'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))
const NotificationsPage = lazy(() => import('./pages/Notifications'))
const AIStudioPage = lazy(() => import('./pages/AIStudio'))
const CollectionsPage = lazy(() => import('./pages/Collections'))
const ShellPlaceholderPage = lazy(() => import('./pages/ShellPlaceholderPage'))
const SecurityAuditPage = lazy(() => import('./pages/SecurityAudit'))
const AutomationOverviewPage = lazy(() => import('./pages/AutomationOverview'))
const IntelligenceCenterPage = lazy(() => import('./pages/IntelligenceCenter'))
const TemplateGalleryPage = lazy(() => import('./pages/TemplateGallery'))
const WorkflowBuilderPage = lazy(() => import('./pages/WorkflowBuilder'))
const ApprovalsPage = lazy(() => import('./pages/Approvals'))
const TasksPage = lazy(() => import('./pages/Tasks'))
const AnalyticsPage = lazy(() => import('./pages/Analytics'))
const AllAutomationsPage = lazy(() => import('./pages/AllAutomations'))
const ExecutionHistoryPage = lazy(() => import('./pages/ExecutionHistory'))
const BusinessDomainPage = lazy(() => import('./pages/BusinessDomain'))

function isAuthenticated() {
  return Boolean(localStorage.getItem('documind.authenticated') || localStorage.getItem('documind.access'))
}

let legacySessionUpgrade: Promise<void> | null = null

function upgradeLegacySession() {
  const accessToken = localStorage.getItem('documind.access')
  const refreshToken = localStorage.getItem('documind.refresh')
  if (!accessToken || !refreshToken) return Promise.resolve()
  legacySessionUpgrade ??= api.post('/auth/session/upgrade', { refresh_token: refreshToken })
    .then(() => {
      localStorage.setItem('documind.authenticated', 'true')
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
    })
    .catch((error: unknown) => {
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
      localStorage.removeItem('documind.authenticated')
      throw error
    })
    .finally(() => { legacySessionUpgrade = null })
  return legacySessionUpgrade
}

function Protected({ children }: { children: React.ReactNode }) {
  return isAuthenticated() ? children : <Navigate to="/login" replace />
}

function AuthPage({ register = false }: { register?: boolean }) {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (register) await api.post('/auth/register', { email, full_name: fullName, password })
      await api.post('/auth/session/login', { email, password })
      localStorage.setItem('documind.authenticated', 'true')
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
      navigate('/dashboard')
    } catch (err) {
      setError(errorMessage(err, 'Authentication failed'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="dm-auth-shell">
      <section className="dm-auth-story">
        <div className="dm-auth-brand"><span><BookOpen size={20}/></span><strong>DocuMind</strong><small>AI</small></div>
        <div className="dm-auth-message"><p className="dm-page-kicker">KNOWLEDGE, IN CONTEXT</p><h2>Your documents.<br/>A clearer way forward.</h2><p>Bring your team’s knowledge together. Find the answer, see the source, and move work forward with confidence.</p></div>
        <div className="dm-auth-proof"><span><FileText size={16}/> Document intelligence</span><span><MessageSquare size={16}/> Cited AI answers</span><span><ShieldCheck size={16}/> Private by design</span></div>
      </section>
      <section className="dm-auth-panel">
        <p className="dm-auth-eyebrow">{register ? 'GET STARTED' : 'WELCOME BACK'}</p>
        <h1>{register ? 'Create your workspace' : 'Sign in to DocuMind'}</h1>
        <p className="dm-auth-subtitle">{register ? 'Set up your account to start organizing your knowledge.' : 'Your knowledge workspace is ready when you are.'}</p>
        <form onSubmit={submit}>
          {register && <label>Full name<input value={fullName} onChange={(e) => setFullName(e.target.value)} required /></label>}
          <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={register ? 10 : 1} required /></label>
          {error && <p className="error">{error}</p>}
          <button className="primary dm-auth-submit" disabled={busy}>{busy ? 'Please wait...' : register ? 'Create account' : 'Sign in'}<ArrowRight size={17}/></button>
        </form>
        <p className="dm-auth-switch">{register ? 'Already have an account?' : 'New to DocuMind?' } <NavLink to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Create account'}</NavLink></p>
      </section>
    </main>
  )
}

function Shell() {
  const navigate = useNavigate()
  const location = useLocation()
  const [themeDark, setThemeDark] = useState(() => localStorage.getItem('documind.theme') === 'dark')
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('documind.sidebarCollapsed') === 'true')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [commandOpen, setCommandOpen] = useState(false)
  const [commandQuery, setCommandQuery] = useState('')
  const [organizations, setOrganizations] = useState<Organization[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspaceLoading, setWorkspaceLoading] = useState(true)
  const [workspaceMenuOpen, setWorkspaceMenuOpen] = useState(false)
  const [activeWorkspace, setActiveWorkspace] = useState(() => localStorage.getItem('documind.activeWorkspace') || '')
  const [sessionReady, setSessionReady] = useState(false)
  const [profileName, setProfileName] = useState('')
  const [providerStatus, setProviderStatus] = useState('')
  const [unreadCount, setUnreadCount] = useState(0)
  const commandInput = useRef<HTMLInputElement>(null)

  const navigation = [
    { title: 'Workspace', items: [
      { label: 'Overview', path: '/dashboard', icon: LayoutDashboard },
      { label: 'Documents', path: '/documents', icon: FileText },
      { label: 'Collections', path: '/collections', icon: Folder },
      { label: 'Knowledge Hub', path: '/knowledge-hub', icon: BookOpen },
      { label: 'AI Assistant', path: '/chat', icon: MessageSquare },
      { label: 'AI Studio', path: '/studio', icon: Sparkles },
      { label: 'Enterprise Search', path: '/enterprise-search', icon: Search },
    ] },
    { title: 'Document Automation', items: [
      { label: 'Automation Overview', path: '/automation', icon: LayoutDashboard },
      { label: 'All Automations', path: '/automation/all', icon: Workflow },
      { label: 'Automation Templates', path: '/automation/templates', icon: FileText },
      { label: 'Document Intelligence', path: '/intelligence', icon: BookOpen },
      { label: 'Workflow Builder', path: '/workflows', icon: GitBranch },
      { label: 'Approvals', path: '/approvals', icon: ClipboardCheck },
      { label: 'Tasks', path: '/tasks', icon: Activity },
      { label: 'Execution History', path: '/automation/history', icon: History },
    ] },
    { title: 'Business Domains', items: [
      { label: 'Finance', path: '/domains/finance', icon: Landmark },
      { label: 'Legal & Contracts', path: '/domains/legal', icon: ShieldCheck },
      { label: 'Human Resources', path: '/domains/hr', icon: Users },
      { label: 'Procurement', path: '/domains/procurement', icon: Building2 },
      { label: 'Compliance', path: '/domains/compliance', icon: ClipboardCheck },
      { label: 'Operations', path: '/domains/operations', icon: Workflow },
      { label: 'Sales & Marketing', path: '/domains/sales', icon: ChartNoAxesCombined },
      { label: 'Healthcare', path: '/domains/healthcare', icon: Activity },
      { label: 'Manufacturing', path: '/domains/manufacturing', icon: Building2 },
      { label: 'Construction', path: '/domains/construction', icon: Building2 },
      { label: 'Insurance', path: '/domains/insurance', icon: ShieldCheck },
      { label: 'Logistics', path: '/domains/logistics', icon: Building2 },
      { label: 'Education', path: '/domains/education', icon: BookOpen },
      { label: 'IT & Technology', path: '/domains/it', icon: GitBranch },
      { label: 'Banking', path: '/domains/banking', icon: Landmark },
    ] },
    { title: 'Management', items: [
      { label: 'Analytics', path: '/analytics', icon: ChartNoAxesCombined },
      { label: 'Integrations', path: '/integrations', icon: Plug },
      { label: 'Team & Members', path: '/team', icon: Users },
      { label: 'Organization Settings', path: '/settings', icon: Settings },
      { label: 'Security & Audit', path: '/security-audit', icon: LockKeyhole },
      { label: 'Notifications', path: '/notifications', icon: Bell },
      { label: 'Guidance', path: '/guide', icon: HelpCircle },
    ] },
  ]
  const allNavigationItems = navigation.flatMap((section) => section.items)
  const matchingCommands = useMemo(() => {
    const query = commandQuery.trim().toLowerCase()
    return allNavigationItems.filter((item) => !query || item.label.toLowerCase().includes(query) || item.path.includes(query))
  }, [commandQuery])
  const activePage = allNavigationItems.find((item) => location.pathname === item.path) ?? allNavigationItems[0]
  const activeSection = navigation.find((section) => section.items.some((item) => item.path === activePage.path))?.title ?? 'Workspace'
  const selectedWorkspace = workspaces.find((item) => item.id === activeWorkspace)

  function chooseWorkspace(workspaceId: string) {
    setActiveWorkspace(workspaceId)
    if (workspaceId) localStorage.setItem('documind.activeWorkspace', workspaceId)
    else localStorage.removeItem('documind.activeWorkspace')
    setWorkspaceMenuOpen(false)
  }

  useEffect(() => {
    void upgradeLegacySession()
      .catch((error: unknown) => {
        console.warn('Could not exchange the saved bearer session for a cookie session', error)
        window.dispatchEvent(new Event('documind:unauthenticated'))
      })
      .finally(() => setSessionReady(true))
  }, [])

  useEffect(() => {
    localStorage.setItem('documind.theme', themeDark ? 'dark' : 'light')
  }, [themeDark])

  useEffect(() => {
    localStorage.setItem('documind.sidebarCollapsed', String(collapsed))
  }, [collapsed])

  useEffect(() => {
    api.get<{ full_name: string }>('/auth/me')
      .then(({ data }) => setProfileName(data.full_name))
      .catch((err: unknown) => console.warn('Could not load profile', err))
    api.get<{ llm_provider: string }>('/health')
      .then(({ data }) => setProviderStatus(data.llm_provider))
      .catch((err: unknown) => console.warn('Could not load provider status', err))
    api.get<Array<{ is_read: boolean }>>('/notifications', { params: { limit: 100 } })
      .then(({ data }) => setUnreadCount(data.filter((item) => !item.is_read).length))
      .catch((err: unknown) => console.warn('Could not load notification status', err))
  }, [])

  useEffect(() => {
    let mounted = true
    Promise.all([
      api.get<Organization[]>('/organizations'),
      getAccessibleWorkspaces(),
    ]).then(([organizationResponse, accessibleWorkspaces]) => {
      if (!mounted) return
      setOrganizations(organizationResponse.data)
      setWorkspaces(accessibleWorkspaces)
      setActiveWorkspace((current) => accessibleWorkspaces.some((workspace) => workspace.id === current) ? current : '')
    }).catch((err: unknown) => console.warn('Could not load organization and workspace choices', err))
      .finally(() => { if (mounted) setWorkspaceLoading(false) })
    return () => { mounted = false }
  }, [])

  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setCommandOpen((open) => !open)
        setCommandQuery('')
      }
      if (event.key === 'Escape') {
        setCommandOpen(false)
        setWorkspaceMenuOpen(false)
        setMobileOpen(false)
      }
    }
    window.addEventListener('keydown', onShortcut)
    return () => window.removeEventListener('keydown', onShortcut)
  }, [])

  useEffect(() => {
    if (commandOpen) commandInput.current?.focus()
  }, [commandOpen])

  useEffect(() => {
    setMobileOpen(false)
    setWorkspaceMenuOpen(false)
  }, [location.pathname])

  useEffect(() => {
    const expired = () => navigate('/login', { replace: true })
    window.addEventListener('documind:unauthenticated', expired)
    return () => window.removeEventListener('documind:unauthenticated', expired)
  }, [navigate])

  async function logout() {
    try {
      await api.post('/auth/session/logout')
    } catch {
      // Local sign-out remains available if the API cannot revoke the cookie session.
      console.warn('The server could not confirm cookie-session revocation during sign-out.')
    }
    localStorage.removeItem('documind.authenticated')
    localStorage.removeItem('documind.access')
    localStorage.removeItem('documind.refresh')
    navigate('/login')
  }

  if (!sessionReady) return <div className="page-loading" role="status">Securing your session…</div>

  return (
    <div className={`dm-shell${themeDark ? ' theme-dark' : ''}${collapsed ? ' dm-sidebar-collapsed' : ''}${mobileOpen ? ' dm-mobile-open' : ''}`}>
      <button className="dm-mobile-menu" aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={mobileOpen} onClick={() => setMobileOpen((open) => !open)}>{mobileOpen ? <X size={20}/> : <Menu size={20}/>}</button>
      {mobileOpen && <button className="dm-mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className="dm-sidebar" aria-label="Main navigation">
        <div className="dm-brand"><div className="dm-brand-mark"><BookOpen size={20} /></div><strong>DocuMind</strong><button className="dm-collapse-sidebar" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed((value) => !value)}>{collapsed ? <PanelLeftOpen size={17}/> : <PanelLeftClose size={17}/>}</button></div>
        <div className="dm-workspace-switcher-wrap">
          <button className="dm-workspace-switcher" aria-expanded={workspaceMenuOpen} onClick={() => setWorkspaceMenuOpen((open) => !open)}>
            <span className="switcher-icon"><Building2 size={16}/></span>
            <span className="switcher-label"><small>WORKSPACE</small><strong>{selectedWorkspace?.name || 'Personal library'}</strong><em>{selectedWorkspace?.organization_name || 'Private workspace'}</em></span>
            <ChevronDown size={15}/>
          </button>
          {workspaceMenuOpen && <div className="dm-workspace-switcher-menu" role="menu">
            <p>Switch workspace</p>
            <button role="menuitem" className={!activeWorkspace ? 'selected' : ''} onClick={() => chooseWorkspace('')}><span><strong>Personal library</strong><small>Your private documents and chats</small></span>{!activeWorkspace && <span className="selection-mark">✓</span>}</button>
            {workspaceLoading && <div className="switcher-empty">Loading organizations…</div>}
            {!workspaceLoading && organizations.length === 0 && <div className="switcher-empty">No organizations available</div>}
            {organizations.map((organization) => {
              const choices = workspaces.filter((workspace) => workspace.organization_id === organization.id)
              return <section key={organization.id} className="dm-switcher-group"><h3>{organization.name}</h3>
                {choices.length ? choices.map((workspace) => <button key={workspace.id} role="menuitem" className={activeWorkspace === workspace.id ? 'selected' : ''} onClick={() => chooseWorkspace(workspace.id)}><span><strong>{workspace.name}</strong><small>{workspace.role.replaceAll('_', ' ')}</small></span>{activeWorkspace === workspace.id && <span className="selection-mark">✓</span>}</button>) : <div className="switcher-empty">No accessible workspaces</div>}
              </section>
            })}
          </div>}
        </div>
        <nav className="dm-nav" aria-label="Workspace sections">
          {navigation.map((section) => <section className="dm-nav-section" key={section.title}>
            <h2>{section.title}</h2>
            {section.items.map(({ label, path, icon: Icon }) => <NavLink key={path} title={label} to={path} onClick={() => setMobileOpen(false)}><Icon size={18} /><span>{label}</span></NavLink>)}
          </section>)}
        </nav>
        <div className="dm-sidebar-bottom">
          <button className="dm-icon-button" title={themeDark ? 'Switch to light theme' : 'Switch to dark theme'} onClick={() => setThemeDark((value) => !value)}>{themeDark ? <Sun size={18}/> : <Moon size={18}/>}</button>
          <span className="dm-sidebar-bottom-label">{themeDark ? 'Dark appearance' : 'Light appearance'}</span>
          <button className="dm-icon-button" title="Sign out" onClick={() => void logout()}><LogOut size={18} /></button>
        </div>
      </aside>
      <main className="dm-content">
        <div className="dm-topbar">
          <button className="dm-command-trigger" onClick={() => { setCommandQuery(''); setCommandOpen(true) }} aria-label="Open command palette">
            <Search size={16}/>
            <span>Search or jump to...</span>
            <kbd>Ctrl K</kbd>
          </button>
          <div className="dm-topbar-actions">
            <span className="dm-provider-status" title={`AI provider: ${providerStatus || 'Unknown'}`}><span/> {providerStatus === 'mock' ? 'Local AI' : 'AI ready'}</span>
            <button className="dm-icon-button dm-topbar-notification" title="Notifications" onClick={() => navigate('/notifications')}>
              <Bell size={18}/>
              {unreadCount > 0 && <span className="notification-badge">{unreadCount > 99 ? '99+' : unreadCount}</span>}
            </button>
            <button className="dm-profile-button" title="Open settings" onClick={() => navigate('/settings')}>
              <span>{profileName ? profileName.split(/\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase() : 'DM'}</span>
              <div><strong>{profileName || 'DocuMind user'}</strong><small>Workspace member</small></div>
            </button>
          </div>
        </div>
        <div className="dm-breadcrumb-bar" aria-label="Breadcrumb">
          <span>{activeSection}</span><span aria-hidden="true">/</span><strong>{activePage.label}</strong>
          {selectedWorkspace && <><span aria-hidden="true">·</span><span>{selectedWorkspace.organization_name} / {selectedWorkspace.name}</span></>}
        </div>
        <div className="dm-route-content"><Routes>
          <Route path="/dashboard" element={<Suspense fallback={<div className="page-loading" role="status">Loading overview...</div>}><DashboardPage /></Suspense>} />
          <Route path="/documents" element={<Suspense fallback={<div className="page-loading" role="status">Loading documents...</div>}><DocumentsPage /></Suspense>} />
          <Route path="/collections" element={<Suspense fallback={<div className="page-loading" role="status">Loading collections...</div>}><CollectionsPage /></Suspense>} />
          <Route path="/knowledge-hub" element={<Suspense fallback={<div className="page-loading" role="status">Loading knowledge hub...</div>}><CollectionsPage /></Suspense>} />
          <Route path="/guide" element={<Suspense fallback={<div className="page-loading" role="status">Loading guide...</div>}><Guide /></Suspense>} />
          <Route path="/chat" element={<Suspense fallback={<div className="page-loading" role="status">Loading chat...</div>}><ChatPage /></Suspense>} />
          <Route path="/studio" element={<Suspense fallback={<div className="page-loading" role="status">Loading AI Studio...</div>}><AIStudioPage /></Suspense>} />
          <Route path="/intelligence" element={<Suspense fallback={<div className="page-loading" role="status">Loading intelligence center...</div>}><IntelligenceCenterPage /></Suspense>} />
          <Route path="/templates" element={<Navigate to="/automation/templates" replace />} />
          <Route path="/automation/templates" element={<Suspense fallback={<div className="page-loading" role="status">Loading template gallery...</div>}><TemplateGalleryPage /></Suspense>} />
          <Route path="/automation" element={<Suspense fallback={<div className="page-loading" role="status">Loading automation overview...</div>}><AutomationOverviewPage /></Suspense>} />
          <Route path="/automation/all" element={<Suspense fallback={<div className="page-loading" role="status">Loading automations...</div>}><AllAutomationsPage /></Suspense>} />
          <Route path="/automation/history" element={<Suspense fallback={<div className="page-loading" role="status">Loading execution history...</div>}><ExecutionHistoryPage /></Suspense>} />
          <Route path="/workflows" element={<Suspense fallback={<div className="page-loading" role="status">Loading workflow builder...</div>}><WorkflowBuilderPage /></Suspense>} />
          <Route path="/approvals" element={<Suspense fallback={<div className="page-loading" role="status">Loading approvals...</div>}><ApprovalsPage /></Suspense>} />
          <Route path="/tasks" element={<Suspense fallback={<div className="page-loading" role="status">Loading tasks...</div>}><TasksPage /></Suspense>} />
          <Route path="/analytics" element={<Suspense fallback={<div className="page-loading" role="status">Loading analytics...</div>}><AnalyticsPage /></Suspense>} />
          <Route path="/search" element={<Navigate to="/enterprise-search" replace />} />
          <Route path="/enterprise-search" element={<Suspense fallback={<div className="page-loading" role="status">Loading enterprise search...</div>}><GlobalSearchPage /></Suspense>} />
          <Route path="/settings" element={<Suspense fallback={<div className="page-loading" role="status">Loading settings...</div>}><SettingsPage themeDark={themeDark} onThemeChange={setThemeDark} /></Suspense>} />
          <Route path="/notifications" element={<Suspense fallback={<div className="page-loading" role="status">Loading notifications...</div>}><NotificationsPage /></Suspense>} />
          <Route path="/team" element={<Suspense fallback={<div className="page-loading" role="status">Loading team access...</div>}><SettingsPage themeDark={themeDark} onThemeChange={setThemeDark} /></Suspense>} />
          <Route path="/integrations" element={<Suspense fallback={<div className="page-loading" role="status">Loading integrations...</div>}><ShellPlaceholderPage title="Integrations" section="Management" description="Connect the tools your teams already use to their trusted knowledge." status="Integrations are not connected yet. This area will be available when the integration service is ready." icon="integrations" /></Suspense>} />
          <Route path="/security-audit" element={<Suspense fallback={<div className="page-loading" role="status">Loading security and audit...</div>}><SecurityAuditPage /></Suspense>} />
          {[
            ['finance', 'Finance'], ['legal', 'Legal & Contracts'], ['hr', 'Human Resources'],
            ['procurement', 'Procurement'], ['compliance', 'Compliance'], ['operations', 'Operations'],
            ['sales', 'Sales & Marketing'], ['healthcare', 'Healthcare Administration'],
            ['manufacturing', 'Manufacturing'], ['construction', 'Construction'], ['insurance', 'Insurance'],
            ['logistics', 'Logistics'], ['education', 'Education'], ['it', 'IT & Technology'], ['banking', 'Banking Administration'],
          ].map(([slug, name]) => <Route key={slug} path={`/domains/${slug}`} element={<Suspense fallback={<div className="page-loading" role="status">Loading {name}...</div>}><BusinessDomainPage domain={name} /></Suspense>} />)}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes></div>
      </main>
      {commandOpen && <div className="dm-command-overlay" onMouseDown={(event) => { if (event.target === event.currentTarget) setCommandOpen(false) }}>
        <section className="dm-command-dialog" role="dialog" aria-modal="true" aria-labelledby="command-title">
          <h2 id="command-title" className="sr-only">Command palette</h2>
          <div className="dm-command-search"><Search size={18}/><input ref={commandInput} value={commandQuery} onChange={(event) => setCommandQuery(event.target.value)} placeholder="Search pages and actions..." aria-label="Search commands" onKeyDown={(event) => { if (event.key === 'Enter' && matchingCommands[0]) { navigate(matchingCommands[0].path); setCommandOpen(false) } }} /><kbd>ESC</kbd></div>
          <p className="dm-command-caption">{commandQuery ? 'MATCHING PAGES' : 'NAVIGATION'}</p>
          <div className="dm-command-results">
            {matchingCommands.map(({ label, path, icon: Icon }) => <button key={path} onClick={() => { navigate(path); setCommandOpen(false) }}><Icon size={17}/><span>{label}</span><kbd>↵</kbd></button>)}
            {!matchingCommands.length && <div className="dm-command-empty">No pages match “{commandQuery}”.</div>}
          </div>
          <footer><span><Command size={13}/> K to open</span><span>Navigate anywhere in DocuMind</span></footer>
        </section>
      </div>}
    </div>
  )
}

export default function App() {
  // Created by Amol Navgire
  return <BrowserRouter><Routes><Route path="/login" element={<AuthPage />} /><Route path="/register" element={<AuthPage register />} /><Route path="/*" element={<Protected><Shell /></Protected>} /></Routes></BrowserRouter>
}
