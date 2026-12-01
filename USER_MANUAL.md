# Author: Amol Navgire
# DocuMind User Manual — Full Deep Step-by-Step Guide

This manual walks through every module and submodule of DocuMind AI with detailed, actionable steps. Screens are reached via the left sidebar unless noted.

---

## 0. Prerequisites

- Backend running on `http://localhost:8000` (uvicorn).
- Frontend running on `http://localhost:5173` (Vite).
- Vite proxies `/api` → backend, so use the frontend URL only.

---

## 1. Authentication

### 1.1 Register
1. Open `http://localhost:5173`. You are redirected to `/login`.
2. Click **Create account** (or `/register`).
3. Fill **Full name**, **Email**, **Password** (min 10 chars).
4. Click **Create account**. On success you are signed in and redirected to `/dashboard`.
5. A cookie session (`documind_access`, `documind_refresh`, `documind_csrf`) is set; localStorage keeps `documind.authenticated=true`.

### 1.2 Login
1. Enter email + password.
2. Click **Sign in**. Redirects to `/dashboard`.
3. Failed attempts are tracked; after 5 failures the account locks for 30 minutes.

### 1.3 Logout
1. Click the sign-out icon in sidebar footer.
2. Cookies cleared; localStorage cleared; redirected to `/login`.

### 1.4 Session Refresh
- Happens automatically on 401 via `/auth/session/refresh` using the CSRF token.
- If refresh fails, you are redirected to `/login`.

---

## 2. Dashboard

1. **Overview** shows: total documents, completed, processing, failed, favorites, storage bytes, pages processed, conversation count, answered questions, category counts.
2. Click any metric card to drill into the relevant page.
3. **Provider status** in top bar shows `mock` (Local AI) or `AI ready`.
4. **Notifications bell** shows unread count; click to open Notifications.

---

## 3. Documents Module

### 3.1 Upload a Document
1. Sidebar → **Documents**.
2. Click **Upload** (or drag-and-drop area).
3. Select files (PDF recommended). Max 25 MB, up to 500 pages.
4. Choose destination workspace from "Save new uploads to" dropdown (optional; default = Personal library).
5. Watch status progress: UPLOADED → QUEUED → PROCESSING → COMPLETED.
6. On failure, `processing_error` is shown; re-upload or check logs.

### 3.2 Browse & Filter
1. Use view toggle (list/grid).
2. Filter by folder, tags, category, favorites, trash.
3. Search within filename via the page search box.
4. Click a document row to open detail pane (pages, metadata, tags, category, folder).

### 3.3 Manage a Document
- **Favorite**: click star icon.
- **Move to folder**: use folder dropdown in detail pane.
- **Add tags**: type in tags field, comma-separated.
- **Set category**: choose from category dropdown.
- **Trash**: click delete → moves to trash (soft delete).
- **Restore**: open Trash view → restore.
- **Permanent delete**: delete from trash.

### 3.4 Folders
1. Click **New folder** in Documents sidebar/tree.
2. Name it; submit.
3. Drag or move documents into it.
4. Rename/delete folder (documents move to root).

### 3.5 Versions
1. Open document → **Versions** tab.
2. View version list with size, sha256, created_at.
3. (Upload new version replaces current; old retained.)

### 3.6 Collections
1. Sidebar → **Collections**.
2. Click **New collection**, name it.
3. Add documents via "Add to collection" on document detail.
4. Open collection to view members; remove members.

### 3.7 Expiry & Reminders
1. Document detail → set **Expires at** date and **Review reminder at** date.
2. Backend job purges expired documents per policy.

---

## 4. AI Assistant (Chat)

1. Sidebar → **AI Assistant**.
2. **Workspace scope**: choose Personal library or an org workspace from dropdown.
3. **Context picker**: click "Sources" to select specific documents; empty = all in scope.
4. Type question → Enter. Answer streams in with citations (document name + pages).
5. Click a citation to open the source document page.
6. Conversations list on left: click to reopen; pin with pin icon; rename; delete.
7. "New conversation" button starts fresh.

---

## 5. AI Studio

1. Sidebar → **AI Studio**.
2. Select documents (multi-select).
3. Choose tool: Summary / Compare / Quiz / Flashcards / Extract / Mindmap.
4. Click **Run**. Results render with citations and coverage info.
5. For Extract, choose an extraction template first.

---

## 6. Enterprise Search

1. Sidebar → **Enterprise Search**.
2. Enter query; optionally filter by workspace/category.
3. Results: ranked chunks with document name, page numbers, excerpt, score.
4. Click result to open document.

---

## 7. Knowledge Hub

1. Sidebar → **Knowledge Hub** (alias of Collections).
2. Browse collections; open to view documents.

---

## 8. Document Intelligence

1. Sidebar → **Document Intelligence** (under Document Automation) or open a document → Intelligence tab.
2. View classification: category, subtype, industry, department, business_function, sensitivity, language, confidence, source, status.
3. Click **Correct** to override fields; save.
4. Click **Reclassify** to re-run deterministic/AI classification.

---

## 9. Automation

### 9.1 Automation Overview
- KPIs: total automations, templates, tasks, executions, approvals pending.

### 9.2 All Automations
- List workflows; create new; edit; enable/disable; delete.

### 9.3 Templates (Template Gallery)
1. Sidebar → **Automation Templates**.
2. Browse gallery; click **Use template** to create an automation from it.
3. Or **Create template** with name, document_category, fields, validation_rules, ai_config.

### 9.4 Workflow Builder
1. Sidebar → **Workflow Builder**.
2. Drag steps onto canvas: extract, classify, notify, approve, etc.
3. Connect steps; set conditions.
4. Save workflow; run manually or on trigger.

### 9.5 Approvals
1. Sidebar → **Approvals**.
2. List pending approvals with document + requester.
3. Click **Approve** or **Reject** with optional comment.

### 9.6 Tasks
1. Sidebar → **Tasks**.
2. View task queue: queued/running/completed/failed.
3. Click task for details and logs.

### 9.7 Execution History
1. Sidebar → **Execution History**.
2. Filter by status/date; click run to see step-by-step results.

---

## 10. Business Domains

1. Sidebar → **Business Domains** → pick a domain (Finance, Legal, etc.).
2. View documents tagged/classified to that domain.
3. Use filters and open documents.

---

## 11. Analytics

1. Sidebar → **Analytics**.
2. Select date range.
3. View requests, tokens input/output, cost by feature.

---

## 12. Organization & Workspace Management

### 12.1 Create Organization
1. Sidebar → **Organization Settings** (`/settings`).
2. **Organizations** section → **New organization**.
3. Enter name → submit. You become org_admin.

### 12.2 Invite Members
1. Open org → **Members** → **Invite**.
2. Enter email + role (org_admin/manager/employee/viewer).
3. Invitee receives email link; on accept, membership created.

### 12.3 Workspaces
1. Org detail → **Workspaces** → **New workspace**.
2. Name + optional department.
3. Members inherit org access; workspace roles can be overridden.

### 12.4 Departments
1. Org detail → **Departments** → **New department**.
2. Name it; assign to workspaces.

### 12.5 Roles
- super_admin, org_admin, manager, employee, viewer (org level).
- workspace_admin, manager, employee, viewer (workspace level).

---

## 13. Notifications

1. Click bell icon (top bar) or Sidebar → **Notifications**.
2. List shows title, body, type, read status, created_at.
3. Click to mark read; "Mark all read" button.
4. Unread count updates in top bar.

---

## 14. Settings (Deep)

### 14.1 Profile
1. Settings → **Profile**.
2. Edit full name → **Save**. (Email not editable.)

### 14.2 Password Change
1. Settings → **Security** → **Change password**.
2. Enter current + new password → submit. All sessions revoked; re-login required.

### 14.3 MFA
1. Settings → **Security** → **MFA** → **Set up**.
2. Scan QR / enter secret in authenticator app.
3. Enter 6-digit code → **Verify** to enable.
4. **Disable** requires current password.

### 14.4 Notification Preferences
1. Settings → **Notifications**.
2. Toggle email / push channels → auto-saved.

### 14.5 Retention Policies
1. Settings → **Retention**.
2. Per document_type: set retain_days (0 = disabled) and action (trash/archive).
3. Save.

### 14.6 API Keys
1. Settings → **API Keys** → **Create key**.
2. Name + permissions (array) + optional expiry.
3. Copy the raw key (shown once).
4. Use header `X-API-Key: <key>` or `Authorization: Bearer <key>` depending on route.
5. Revoke/delete keys as needed.

### 14.7 Sessions
1. Settings → **Sessions**.
2. List active sessions (user_agent, ip, created, last_accessed, expires).
3. **Revoke all** signs you out everywhere.

### 14.8 Account Deletion
1. Settings → **Danger zone** → **Delete account**.
2. Enter current password → confirm.
3. Shared org content reassigned; private docs deleted; files removed.

---

## 15. API Reference (Quick)

- Base: `/api/v1`.
- Auth: `/auth/register`, `/auth/login`, `/auth/me`, `/auth/session/login`, `/auth/session/refresh`, `/auth/session/logout`, `/auth/refresh`, `/auth/logout`.
- Resources: `/documents`, `/conversations`, `/organizations`, `/notifications`, `/search`, `/usage`, `/activity`, `/retention`, `/intelligence`, `/ai-tools`, `/api-keys`.
- Health: `/health`, `/health/db`, `/health/ready`, `/health/redis`, `/health/live`.

Full details: `API_DOCUMENTATION.md`.

---

## 16. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| 401 on all calls | No/invalid session | Sign in at `/login` |
| 403 CSRF | Missing X-CSRF-Token | Frontend auto-adds; check cookies |
| CORS error | Origin not allowed | Set CORS_ORIGINS in .env |
| Backend unreachable | uvicorn down | Start backend |
| Empty org list | New user | Create an organization first |
| Processing stuck | Worker down | Run celery worker |
| Upload fails >25MB | Size limit | Reduce file or raise MAX_UPLOAD_SIZE_MB |

---

## 17. Environment Variables (Key)

See `backend/.env`. Critical: `JWT_SECRET`, `DATABASE_URL`, `CORS_ORIGINS`, `APP_ENV`, `UPLOAD_DIR`, provider keys.

---

End of manual.
