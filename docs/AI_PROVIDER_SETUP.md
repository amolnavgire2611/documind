# Author: Amol Navgire
# Using a Real AI Provider (OpenAI-Compatible)

By default the app uses `mock` providers (development only). To use a real model:

## Provider Setup Flow

```mermaid
flowchart LR
    S1[Get API Key & Base URL] --> S2[Update .env]
    S2 --> S3[Restart Backend]
    S3 --> S4[Verify /chat & /studio]
    S4 --> S5[Production: APP_ENV=production]
    
    style S1 fill:#e1f5fe
    style S2 fill:#fff3e0
    style S3 fill:#f3e5f5
    style S4 fill:#e8f5e9
    style S5 fill:#fce4ec
```

## 1. Get Credentials

- Obtain an API key from an OpenAI-compatible provider (OpenAI, Azure, Ollama, LM Studio, etc.).
- Note the base URL (e.g. `https://api.openai.com/v1` or `http://localhost:11434/v1` for Ollama).

## 2. Update `.env`

```
APP_ENV=development
EMBEDDING_PROVIDER=openai-compatible
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
EMBEDDING_API_KEY=sk-...
EMBEDDING_API_BASE=https://api.openai.com/v1

LLM_PROVIDER=openai-compatible
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-...
LLM_API_BASE=https://api.openai.com/v1
```

Ensure `EMBEDDING_DIMENSIONS` matches the embedding model output.

## 3. Restart Services

- Backend: `.venv/bin/uvicorn app.main:app --reload`
- Or Compose: `docker compose up --build`

## 4. Verify

- Open `/chat` and `/studio`; AI Studio will be enabled only with a real LLM.
- Search quality improves with real embeddings.

## 5. Production

- Set `APP_ENV=production` (rejects mock providers and missing keys).
- Set a strong `JWT_SECRET`, `CORS_ORIGINS`, and database password.
- Run migrations: `alembic upgrade head`.
- Put TLS termination in front of nginx.

### Provider Selection Decision Tree

```mermaid
flowchart TD
    Start[Need AI Provider?] --> Dev[Development Mode?]
    Dev -->|Yes| Mock[Use Mock Provider<br/>No credentials needed]
    Dev -->|No| Prod[Production Mode?]
    Prod -->|Yes| Real[Use OpenAI-Compatible<br/>Requires API key]
    Prod -->|No| Hybrid[Hybrid Mode<br/>Mock for dev, real for prod]
    
    Mock -->|Non-semantic| Limit1[Testing only]
    Real -->|Semantic| Limit2[Production ready]
    Hybrid -->|Flexible| Limit3[Environment-dependent]

    style Start fill:#e1f5fe
    style Mock fill:#fff3e0,stroke:#e65100
    style Real fill:#e8f5e9,stroke:#1b5e20
    style Hybrid fill:#fce4ec,stroke:#880e4f
```

## Notes

- Mock embeddings are deterministic but non-semantic; mock LLM quotes excerpts without generation.
- OCR (scanned PDFs) requires Tesseract installed separately.
