# Author: Amol Navgire
# Recorded UAT Video Index

Recordings are direct Playwright Chromium browser captures. The original WebM capture was transcoded to MP4 without trimming, compositing, or altering the interaction sequence.

| Video | Module | Workflows demonstrated | Result |
|---|---|---|---|
| [01-authentication.mp4](./videos/01-authentication.mp4) | authentication | Registration, login, session verification, and logout. | **PASS** |
| [02-document-upload-processing.mp4](./videos/02-document-upload-processing.mp4) | document-upload-processing | Real PDF, DOCX, XLSX, CSV, and PPTX uploads; processing and extraction status. | **FAIL** |
| [03-document-management.mp4](./videos/03-document-management.mp4) | document-management | Search, sorting, filtering, preview, download, delete, and bulk ZIP operation. | **PARTIAL** |
| [04-knowledge-hub-collections.mp4](./videos/04-knowledge-hub-collections.mp4) | knowledge-hub-collections | Create, search, open, and verify persisted collections. | **PARTIAL** |
| [05-enterprise-search.mp4](./videos/05-enterprise-search.mp4) | enterprise-search | Keyword retrieval, source navigation, and configured embedding-provider limitation. | **FAIL** |
| [06-ai-assistant-real-chat.mp4](./videos/06-ai-assistant-real-chat.mp4) | ai-assistant-real-chat | New chat, streamed questions, follow-up, citation navigation, unsupported question, history export. | **FAIL** |
| [07-ai-studio.mp4](./videos/07-ai-studio.mp4) | ai-studio | Tool selection and actual configured-provider state; generation is blocked in mock mode. | **PARTIAL** |
| [08-document-automation.mp4](./videos/08-document-automation.mp4) | document-automation | Template creation, detail, edit, duplicate, lifecycle, extraction attempt, and workflow draft. | **PARTIAL** |
| [09-organizations-workspaces.mp4](./videos/09-organizations-workspaces.mp4) | organizations-workspaces | Organization/workspace creation, selection persistence, and member-permission limitation. | **PARTIAL** |
| [10-exports-and-error-handling.mp4](./videos/10-exports-and-error-handling.mp4) | exports-and-error-handling | JSON/CSV/ZIP exports, invalid-upload recovery, and disposable-account cleanup. | **FAIL** |

A PARTIAL or BLOCKED result means at least one requested workflow could not be verified; see [DOCUMIND_REAL_USER_UAT_REPORT.md](../DOCUMIND_REAL_USER_UAT_REPORT.md) and `test-results/uat-results.json`.
