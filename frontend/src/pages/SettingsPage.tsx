// Author: Amol Navgire
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCallback } from 'react'
import { Building2, Copy, Moon, Plus, Sun, UserPlus, Users } from 'lucide-react'
import { api, type Organization, type UsageSummary, type UserProfile, type UserSession, type Workspace } from '../api'
import { ConfirmDialog } from '../components/ui'
import { errorMessage } from '../utils/errors'

type WorkspaceMember = { user_id: string; email: string; full_name: string; role: string; created_at: string }
type OrganizationMember = WorkspaceMember

function OrganizationSettings() {
  const [organizations, setOrganizations] = useState<Organization[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [members, setMembers] = useState<WorkspaceMember[]>([])
  const [organizationMembers, setOrganizationMembers] = useState<OrganizationMember[]>([])
  const [currentUserId, setCurrentUserId] = useState('')
  const [organizationId, setOrganizationId] = useState('')
  const [workspaceId, setWorkspaceId] = useState('')
  const [organizationName, setOrganizationName] = useState('')
  const [workspaceName, setWorkspaceName] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState<'org_admin' | 'manager' | 'employee' | 'viewer'>('employee')
  const [workspaceEmail, setWorkspaceEmail] = useState('')
  const [workspaceRole, setWorkspaceRole] = useState<'workspace_admin' | 'manager' | 'employee' | 'viewer'>('employee')
  const [acceptToken, setAcceptToken] = useState('')
  const [createdToken, setCreatedToken] = useState('')
  const [createdInvitationId, setCreatedInvitationId] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadOrganizations = useCallback(async (preferredId?: string) => {
    const { data } = await api.get<Organization[]>('/organizations')
    setOrganizations(data)
    const chosen = preferredId && data.some((item) => item.id === preferredId)
      ? preferredId
      : data.some((item) => item.id === organizationId) ? organizationId : data[0]?.id || ''
    setOrganizationId(chosen)
    return chosen
  }, [organizationId])

  useEffect(() => {
    Promise.all([loadOrganizations(), api.get<UserProfile>('/auth/me')])
      .then(([, user]) => setCurrentUserId(user.data.id))
      .catch((err: unknown) => setError(errorMessage(err, 'Could not load organization access')))
      .finally(() => setLoading(false))
  }, [loadOrganizations])

  useEffect(() => {
    if (!organizationId) { setWorkspaces([]); setWorkspaceId(''); return }
    let mounted = true
    api.get<Workspace[]>(`/organizations/${organizationId}/workspaces`).then(({ data }) => {
      if (!mounted) return
      setWorkspaces(data)
      setWorkspaceId((current) => data.some((item) => item.id === current) ? current : data[0]?.id || '')
    }).catch((err: unknown) => { if (mounted) setError(errorMessage(err, 'Could not load workspaces')) })
    return () => { mounted = false }
  }, [organizationId])

  useEffect(() => {
    if (!organizationId || !workspaceId) { setMembers([]); return }
    const org = organizations.find((item) => item.id === organizationId)
    const workspace = workspaces.find((item) => item.id === workspaceId)
    if (org?.role !== 'org_admin' && workspace?.role !== 'workspace_admin') { setMembers([]); return }
    api.get<WorkspaceMember[]>(`/organizations/${organizationId}/workspaces/${workspaceId}/members`)
      .then(({ data }) => setMembers(data))
      .catch((err: unknown) => setError(errorMessage(err, 'Could not load workspace members')))
  }, [organizationId, workspaceId, organizations, workspaces])

  useEffect(() => {
    if (organizations.find((item) => item.id === organizationId)?.role !== 'org_admin') { setOrganizationMembers([]); return }
    api.get<OrganizationMember[]>(`/organizations/${organizationId}/members`)
      .then(({ data }) => setOrganizationMembers(data))
      .catch((err: unknown) => setError(errorMessage(err, 'Could not load organization members')))
  }, [organizationId, organizations])

  async function createOrganization(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const { data } = await api.post<Organization>('/organizations', { name: organizationName })
      setOrganizationName(''); await loadOrganizations(data.id); setNotice('Organization created')
    } catch (err) { setError(errorMessage(err, 'Could not create organization')) }
    finally { setBusy(false) }
  }

  async function createWorkspace(event: FormEvent) {
    event.preventDefault(); if (!organizationId) return
    setBusy(true); setError(''); setNotice('')
    try {
      const { data } = await api.post<Workspace>(`/organizations/${organizationId}/workspaces`, { name: workspaceName })
      setWorkspaceName(''); setWorkspaceId(data.id)
      const refreshed = await api.get<Workspace[]>(`/organizations/${organizationId}/workspaces`)
      setWorkspaces(refreshed.data); setNotice('Workspace created')
    } catch (err) { setError(errorMessage(err, 'Could not create workspace')) }
    finally { setBusy(false) }
  }

  async function createInvitation(event: FormEvent) {
    event.preventDefault(); if (!organizationId) return
    setBusy(true); setError(''); setNotice(''); setCreatedToken('')
    try {
      const { data } = await api.post<{ id: string; token: string }>(`/organizations/${organizationId}/invitations`, { email: inviteEmail, role: inviteRole })
      setInviteEmail(''); setCreatedToken(data.token); setCreatedInvitationId(data.id); setNotice('Invitation token created. Share it with the invited user.')
    } catch (err) { setError(errorMessage(err, 'Could not create invitation')) }
    finally { setBusy(false) }
  }

  async function acceptInvitation(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const { data } = await api.post<{ organization_id: string }>('/organizations/invitations/accept', { token: acceptToken.trim() })
      setAcceptToken(''); await loadOrganizations(data.organization_id); setNotice('Organization invitation accepted')
    } catch (err) { setError(errorMessage(err, 'Could not accept invitation')) }
    finally { setBusy(false) }
  }

  async function addWorkspaceMember(event: FormEvent) {
    event.preventDefault(); if (!organizationId || !workspaceId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.post(`/organizations/${organizationId}/workspaces/${workspaceId}/members`, { email: workspaceEmail, role: workspaceRole })
      setWorkspaceEmail(''); setNotice('Workspace member added')
      const { data } = await api.get<WorkspaceMember[]>(`/organizations/${organizationId}/workspaces/${workspaceId}/members`)
      setMembers(data)
    } catch (err) { setError(errorMessage(err, 'Could not add workspace member')) }
    finally { setBusy(false) }
  }

  async function updateWorkspaceMember(member: WorkspaceMember, role: string) {
    if (!organizationId || !workspaceId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.patch(`/organizations/${organizationId}/workspaces/${workspaceId}/members/${member.user_id}`, { role })
      setMembers((items) => items.map((item) => item.user_id === member.user_id ? { ...item, role } : item))
      setNotice('Workspace role updated')
    } catch (err) { setError(errorMessage(err, 'Could not update workspace role')) }
    finally { setBusy(false) }
  }

  async function updateOrganizationMember(member: OrganizationMember, role: string) {
    if (!organizationId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.patch(`/organizations/${organizationId}/members/${member.user_id}`, { role })
      setOrganizationMembers((items) => items.map((item) => item.user_id === member.user_id ? { ...item, role } : item))
      const refreshedOrganizations = await api.get<Organization[]>('/organizations')
      setOrganizations(refreshedOrganizations.data); setNotice('Organization role updated')
    } catch (err) { setError(errorMessage(err, 'Could not update organization role')) }
    finally { setBusy(false) }
  }

  async function removeOrganizationMember(member: OrganizationMember) {
    if (!organizationId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.delete(`/organizations/${organizationId}/members/${member.user_id}`)
      setOrganizationMembers((items) => items.filter((item) => item.user_id !== member.user_id))
      await loadOrganizations(); setNotice('Organization member removed; their workspace memberships were also removed')
    } catch (err) { setError(errorMessage(err, 'Could not remove organization member')) }
    finally { setBusy(false) }
  }

  async function revokeInvitation() {
    if (!organizationId || !createdInvitationId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.delete(`/organizations/${organizationId}/invitations/${createdInvitationId}`)
      setCreatedToken(''); setCreatedInvitationId(''); setNotice('Invitation revoked')
    } catch (err) { setError(errorMessage(err, 'Could not revoke invitation')) }
    finally { setBusy(false) }
  }

  async function copyInvitationToken() {
    try {
      if (!navigator.clipboard) throw new Error('Clipboard access is unavailable in this browser')
      await navigator.clipboard.writeText(createdToken)
      setNotice('Invitation token copied')
    } catch (err) { setError(errorMessage(err, 'Could not copy invitation token')) }
  }

  async function removeWorkspaceMember(member: WorkspaceMember) {
    if (!organizationId || !workspaceId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.delete(`/organizations/${organizationId}/workspaces/${workspaceId}/members/${member.user_id}`)
      setMembers((items) => items.filter((item) => item.user_id !== member.user_id)); setNotice('Workspace member removed')
    } catch (err) { setError(errorMessage(err, 'Could not remove workspace member')) }
    finally { setBusy(false) }
  }

  async function deleteWorkspace() {
    if (!organizationId || !workspaceId) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api.delete(`/organizations/${organizationId}/workspaces/${workspaceId}`)
      const refreshed = await api.get<Workspace[]>(`/organizations/${organizationId}/workspaces`)
      setWorkspaces(refreshed.data); setWorkspaceId(refreshed.data[0]?.id || ''); setMembers([])
      setNotice('Workspace deleted; its documents and conversations are now private')
    } catch (err) { setError(errorMessage(err, 'Could not delete workspace')) }
    finally { setBusy(false) }
  }

  const organization = organizations.find((item) => item.id === organizationId)
  const workspace = workspaces.find((item) => item.id === workspaceId)
  const isOrgAdmin = organization?.role === 'org_admin'
  const canManageWorkspace = isOrgAdmin || workspace?.role === 'workspace_admin'

  return <section className="panel settings-card organization-settings">
    <div className="panel-header"><h2><Building2 size={16}/> Organizations & workspaces</h2><span>{organizations.length}</span></div>
    {error && <p className="inline-error" role="alert">{error}</p>}{notice && <p className="inline-success" role="status">{notice}</p>}
    {loading ? <div className="inline-loading">Loading organization access…</div> : <div className="organization-content">
      <form className="organization-create" onSubmit={createOrganization}><label>Create organization<input value={organizationName} onChange={(event) => setOrganizationName(event.target.value)} placeholder="Organization name" maxLength={200} required/></label><button className="primary" disabled={busy || !organizationName.trim()}><Plus size={15}/>Create</button></form>
      {organizations.length > 0 ? <div className="organization-pickers"><label>Organization<select value={organizationId} onChange={(event) => setOrganizationId(event.target.value)}>{organizations.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.role.replace('_', ' ')}</option>)}</select></label><label>Workspace<select value={workspaceId} onChange={(event) => setWorkspaceId(event.target.value)}><option value="">Choose a workspace</option>{workspaces.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.role.replace('_', ' ')}</option>)}</select></label></div> : <p className="muted organization-note">Create an organization or accept an invitation to start sharing documents.</p>}
      {isOrgAdmin && organization && <><form className="organization-create" onSubmit={createWorkspace}><label>New workspace<input value={workspaceName} onChange={(event) => setWorkspaceName(event.target.value)} placeholder="Workspace name" maxLength={160} required/></label><button className="secondary" disabled={busy || !workspaceName.trim()}><Plus size={15}/>Create workspace</button></form><form className="organization-create invite-create" onSubmit={createInvitation}><label>Invite to {organization.name}<input type="email" value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} placeholder="colleague@company.com" required/></label><select aria-label="Organization role" value={inviteRole} onChange={(event) => setInviteRole(event.target.value as typeof inviteRole)}><option value="employee">Employee</option><option value="manager">Manager</option><option value="viewer">Viewer</option><option value="org_admin">Organization admin</option></select><button className="secondary" disabled={busy || !inviteEmail.trim()}><UserPlus size={15}/>Create invite</button></form></>}
      {createdToken && <div className="invitation-token"><strong>One-time invitation token</strong><code>{createdToken}</code><div><button className="secondary" onClick={() => void copyInvitationToken()}><Copy size={14}/>Copy token</button><button className="text-danger" disabled={busy} onClick={() => void revokeInvitation()}>Revoke invite</button></div></div>}
      <form className="organization-create accept-invite" onSubmit={acceptInvitation}><label>Accept an invitation token<input value={acceptToken} onChange={(event) => setAcceptToken(event.target.value)} placeholder="Paste the token from your organization admin" minLength={32} required/></label><button className="secondary" disabled={busy || acceptToken.trim().length < 32}>Accept invite</button></form>
      {isOrgAdmin && <div className="workspace-members"><strong><Users size={15}/> Organization members · {organizationMembers.length}</strong>{organizationMembers.map((member) => <div className="workspace-member" key={member.user_id}><span><b>{member.full_name}{member.user_id === currentUserId ? ' (you)' : ''}</b><small>{member.email}</small></span><select aria-label={`Organization role for ${member.email}`} value={member.role} disabled={busy} onChange={(event) => void updateOrganizationMember(member, event.target.value)}><option value="org_admin">Organization admin</option><option value="manager">Manager</option><option value="employee">Employee</option><option value="viewer">Viewer</option></select><button className="text-danger" disabled={busy || member.user_id === currentUserId && member.role === 'org_admin' && organizationMembers.filter((item) => item.role === 'org_admin').length <= 1} onClick={() => void removeOrganizationMember(member)}>Remove</button></div>)}</div>}
      {canManageWorkspace && workspace && <>{isOrgAdmin && <button className="text-danger" disabled={busy} onClick={() => void deleteWorkspace()}>Delete workspace</button>}<form className="organization-create invite-create" onSubmit={addWorkspaceMember}><label>Add to {workspace.name}<input type="email" value={workspaceEmail} onChange={(event) => setWorkspaceEmail(event.target.value)} placeholder="Existing organization member" required/></label><select aria-label="Workspace role" value={workspaceRole} onChange={(event) => setWorkspaceRole(event.target.value as typeof workspaceRole)}><option value="employee">Employee</option><option value="manager">Manager</option><option value="viewer">Viewer</option><option value="workspace_admin">Workspace admin</option></select><button className="secondary" disabled={busy || !workspaceEmail.trim()}><UserPlus size={14}/>Add member</button></form><div className="workspace-members"><strong><Users size={15}/> Members · {members.length}</strong>{members.map((member) => <div className="workspace-member" key={member.user_id}><span><b>{member.full_name}</b><small>{member.email}</small></span><select aria-label={`Role for ${member.email}`} value={member.role} disabled={busy} onChange={(event) => void updateWorkspaceMember(member, event.target.value)}><option value="workspace_admin">Workspace admin</option><option value="manager">Manager</option><option value="employee">Employee</option><option value="viewer">Viewer</option></select><button className="text-danger" disabled={busy} onClick={() => void removeWorkspaceMember(member)}>Remove</button></div>)}</div></>}
    </div>}
  </section>
}

export default function SettingsPage({ themeDark, onThemeChange }: { themeDark: boolean; onThemeChange: (dark: boolean) => void }) {
  const navigate = useNavigate()
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [sessions, setSessions] = useState<UserSession[]>([])
  const [usage, setUsage] = useState<UsageSummary | null>(null)
  const [fullName, setFullName] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [deletePassword, setDeletePassword] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function loadSettings() {
    setLoading(true)
    try {
      const [profileResponse, sessionsResponse, usageResponse] = await Promise.all([
        api.get<UserProfile>('/auth/me'),
        api.get<UserSession[]>('/auth/sessions'),
        api.get<UsageSummary>('/usage'),
      ])
      setProfile(profileResponse.data)
      setFullName(profileResponse.data.full_name)
      setSessions(sessionsResponse.data)
      setUsage(usageResponse.data)
      setError('')
    } catch (err) {
      setError(errorMessage(err, 'Settings could not be loaded'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void loadSettings() }, [])

  async function saveProfile(event: FormEvent) {
    event.preventDefault()
    setBusy(true); setMessage(''); setError('')
    try {
      const { data } = await api.patch<UserProfile>('/auth/me', { full_name: fullName })
      setProfile(data)
      setFullName(data.full_name)
      setMessage('Profile updated')
    } catch (err) { setError(errorMessage(err, 'Profile could not be updated')) }
    finally { setBusy(false) }
  }

  async function changePassword(event: FormEvent) {
    event.preventDefault()
    setBusy(true); setMessage(''); setError('')
    try {
      await api.post('/auth/password/change', { current_password: currentPassword, new_password: newPassword })
      localStorage.removeItem('documind.authenticated')
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
      navigate('/login', { replace: true })
    } catch (err) { setError(errorMessage(err, 'Password could not be changed')) }
    finally { setBusy(false) }
  }

  async function revokeSessions() {
    setBusy(true); setMessage(''); setError('')
    try {
      await api.delete('/auth/sessions')
      localStorage.removeItem('documind.authenticated')
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
      navigate('/login', { replace: true })
    } catch (err) { setError(errorMessage(err, 'Sessions could not be revoked')) }
    finally { setBusy(false) }
  }

  async function deleteAccount() {
    setBusy(true); setError('')
    try {
      await api.delete('/auth/me', { data: { current_password: deletePassword } })
      localStorage.removeItem('documind.authenticated')
      localStorage.removeItem('documind.access')
      localStorage.removeItem('documind.refresh')
      navigate('/login', { replace: true })
    } catch (err) { setError(errorMessage(err, 'Account could not be deleted')) }
    finally { setBusy(false); setConfirmDelete(false) }
  }

  return <div className="page settings-page">
    <header className="page-header"><div><p className="eyebrow">PREFERENCES & SECURITY</p><h1>Settings</h1><p className="muted">Manage your profile, appearance, and account security.</p></div></header>
    {error && <div className="inline-error" role="alert">{error}</div>}
    {message && <div className="inline-success" role="status">{message}</div>}
    {loading ? <div className="result-skeleton"/> : <div className="settings-grid">
      <section className="panel settings-card"><div className="panel-header"><h2>Profile</h2></div><form className="settings-form" onSubmit={saveProfile}><label>Full name<input value={fullName} onChange={(event) => setFullName(event.target.value)} minLength={1} maxLength={200} required /></label><label>Email address<input value={profile?.email ?? ''} disabled /></label><button className="primary" disabled={busy || fullName.trim() === profile?.full_name}>Save profile</button></form></section>
      <OrganizationSettings />
      <section className="panel settings-card"><div className="panel-header"><h2>Appearance</h2></div><div className="settings-row"><div><strong>Color theme</strong><small>Choose the theme used on this device.</small></div><button className="secondary" onClick={() => onThemeChange(!themeDark)}>{themeDark ? <Sun size={16}/> : <Moon size={16}/>} {themeDark ? 'Light theme' : 'Dark theme'}</button></div></section>
      <section className="panel settings-card"><div className="panel-header"><h2>Change password</h2></div><form className="settings-form" onSubmit={changePassword}><label>Current password<input type="password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} required autoComplete="current-password" /></label><label>New password<input type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} minLength={10} required autoComplete="new-password" /></label><small>At least 10 characters. Changing it signs out all active sessions.</small><button className="primary" disabled={busy}>Update password</button></form></section>
      <section className="panel settings-card"><div className="panel-header"><h2>Active sessions</h2><span>{sessions.length}</span></div><div className="settings-sessions">{sessions.length ? sessions.map((session) => <div className="session-row" key={session.id}><div><strong>{session.user_agent || 'Browser session'}</strong><small>{session.ip_address || 'Unknown network'} · Last active {new Date(session.last_accessed_at).toLocaleString()}</small></div></div>) : <p className="muted settings-note">No active sessions were found.</p>}<button className="danger" onClick={revokeSessions} disabled={busy || sessions.length === 0}>Sign out all sessions</button></div></section>
      <section className="panel settings-card"><div className="panel-header"><h2>Usage</h2></div><div className="usage-grid"><div><strong>{usage?.total_requests ?? 0}</strong><small>AI requests</small></div><div><strong>{usage?.tokens_input ?? 0}</strong><small>Input tokens</small></div><div><strong>{usage?.tokens_output ?? 0}</strong><small>Output tokens</small></div><div><strong>{((usage?.cost_cents ?? 0) / 100).toLocaleString(undefined, { style: 'currency', currency: 'USD' })}</strong><small>Recorded provider cost</small></div></div></section>
      <section className="panel settings-card danger-zone"><div className="panel-header"><h2>Delete account</h2></div><p className="muted">Your private documents and conversations will be removed. Shared workspace records are handed to an organization admin so teammates keep access. An organization must retain another admin.</p><label>Confirm with your password<input type="password" value={deletePassword} onChange={(event) => setDeletePassword(event.target.value)} autoComplete="current-password" /></label><button className="danger" disabled={busy || !deletePassword} onClick={() => setConfirmDelete(true)}>Delete my account</button></section>
    </div>}
    <ConfirmDialog open={confirmDelete} title="Permanently delete your account?" description="Private records and files will be removed. Shared workspace documents and conversations will be transferred to an organization admin." confirmLabel="Delete account" busy={busy} onCancel={() => setConfirmDelete(false)} onConfirm={() => void deleteAccount()}/>
  </div>
}
