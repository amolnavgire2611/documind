# Author: Amol Navgire
# AI Studio Setup (http://localhost:5173/studio)

AI Studio (summaries, comparison, quiz, flashcards, table extraction, mind maps) requires a **real LLM provider**. In mock mode it returns "unavailable".

## Studio Setup Flow

```mermaid
flowchart LR
    S1[Configure .env with Real LLM] --> S2[Restart Backend]
    S2 --> S3[Login at :5173]
    S3 --> S4[Upload Document to COMPLETED]
    S4 --> S5[Open Studio & Select Tool]
    S5 --> S6[Run & Export Results]
    
    style S1 fill:#e1f5fe
    style S2 fill:#fff3e0
    style S3 fill:#f3e5f5
    style S4 fill:#e8f5e9
    style S5 fill:#fce4ec
    style S6 fill:#f1f8e9
```

## Prerequisites

- Backend running on :8000, frontend on :5173
- A valid API key for an OpenAI-compatible provider

## Steps

1. **Configure provider** in `.env`:
   ```
   LLM_PROVIDER=openai-compatible
   LLM_MODEL=gpt-4o-mini
   LLM_API_KEY=sk-...
   LLM_API_BASE=https://api.openai.com/v1
   EMBEDDING_PROVIDER=openai-compatible
   EMBEDDING_MODEL=text-embedding-3-small
   EMBEDDING_DIMENSIONS=1536
   EMBEDDING_API_KEY=sk-...
   EMBEDDING_API_BASE=https://api.openai.com/v1
   ```

2. **Restart backend** so settings reload:
   ```bash
   cd backend && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

3. **Log in** at http://localhost:5173/login with your account.

4. **Upload a document** (PDF/TXT/DOCX/etc.) on the Documents page and wait until status = COMPLETED.

5. **Open Studio** at http://localhost:5173/studio:
   - Select the document
   - Choose a tool (Summary, Compare, Quiz, Flashcards, Table extraction, Mind map)
   - For Compare, select two documents
   - Click Run; results render and can be exported as CSV/JSON or printed to PDF

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| "AI Studio unavailable" | LLM still set to `mock` or key missing | Check `.env` and restart backend |
| 401/403 | Token expired | Re-login |
| Slow responses | Large documents | Reduce page count or use a faster model |
| No documents listed | Upload not yet completed | Upload first and wait for COMPLETED status |
| CORS errors | Origin not in CORS_ORIGINS | Add `http://localhost:5173` to `CORS_ORIGINS` |

### Studio Tool Flow

```mermaid
flowchart TD
    User[User Selects Tool] --> Doc[Select Document(s)]
    Doc --> Tool[Choose Tool: Summary/Compare/Quiz/etc.]
    Tool --> Run[Click Run]
    Run --> API[POST /api/v1/ai/tools]
    API -->|Validate| Validate[Check Ownership & Permissions]
    Validate -->|Load| Load[Load Extracted Pages]
    Load -->|Cap| Cap[Cap Context at 60K chars]
    Cap -->|Provider| Provider[Call OpenAI-Compatible LLM]
    Provider -->|Validate| ValidateOut[Validate Output Structure]
    ValidateOut -->|Citations| Citations[Filter to Verified Page Refs]
    Citations -->|Result| Result[Return Result + Citations + Coverage]
    Result -->|Export| Export[Export CSV/JSON or Print PDF]

    style User fill:#e1f5fe
    style Result fill:#e8f5e9,stroke:#1b5e20
    style Export fill:#fce4ec,stroke:#880e4f
```

## Notes

- Production (`APP_ENV=production`) rejects mock providers and missing keys.
- Live model quality is environment-dependent; verify with your provider's docs.
