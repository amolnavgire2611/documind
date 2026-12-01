# Author: Amol Navgire
# AI and Retrieval Architecture

## AI Architecture Overview

```mermaid
flowchart TD
    subgraph Providers["AI Providers"]
        EP[Embedding Provider<br/>mock / OpenAI-compatible]
        LP[LLM Provider<br/>mock / OpenAI-compatible]
    end

    subgraph Ingestion["Ingestion Pipeline"]
        I1[Extract Text: PDF/TXT/DOCX/Office/MD/HTML]
        I2[Normalize & Chunk]
        I3[Generate Embeddings]
        I4[Persist Vectors + Metadata]
    end

    subgraph Retrieval["Retrieval Pipeline"]
        R1[Embed Query]
        R2[Vector Search: Cosine Nearest]
        R3[Full-Text Search (PostgreSQL)]
        R4[Rank Fusion: RRF]
        R5[Scope: Owner / Workspace]
    end

    subgraph Grounding["Grounding & Citations"]
        G1[LLM with Evidence Context]
        G2[Validate Citations vs Chunks]
        G3[Persist Answer + Citations]
    end

    Providers --> Ingestion
    Ingestion --> Retrieval
    Retrieval --> Grounding

    style Providers fill:#e1f5fe,stroke:#01579b
    style Ingestion fill:#fff3e0,stroke:#e65100
    style Retrieval fill:#f3e5f5,stroke:#4a148c
    style Grounding fill:#e8f5e9,stroke:#1b5e20
```

## Providers

The implemented providers are deterministic mock and OpenAI-compatible embedding providers, plus deterministic mock and OpenAI-compatible chat providers. Configure `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_API_KEY`, `EMBEDDING_API_BASE`, `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, and `LLM_API_BASE`. Production rejects mock providers and missing provider keys. Provider names, but no secrets, are exposed by `/api/v1/health` so the frontend can disclose development mock mode.

Mock embeddings are hash-based fixtures and are not semantic. The mock chat provider quotes retrieved passages and does not generate a model answer. Scanned-document OCR, Ollama, custom provider plugins, and rerankers are not implemented.

## Ingestion

The worker extracts PDF/TXT/DOCX text, normalizes it, retains page numbers, chunks it, batches embedding requests, checks vector dimensions, and stores provider/model metadata with each chunk. Upload bytes and document pages have configurable limits. Image-only PDF pages require OCR, which is not available.

## Retrieval

1. Normalize whitespace in the question.
2. Validate any selected document IDs against the authenticated owner and exclude trashed documents.
3. Embed the query and retrieve vector matches using the configured threshold.
4. On PostgreSQL, retrieve English full-text matches and combine both ranked lists with reciprocal-rank fusion. SQLite uses vector similarity only.
5. Build evidence from the selected chunks and call the configured LLM provider.
6. Validate citations against retrieved chunk IDs and persist the answer/citations.

The database query always scopes chunks by `Document.owner_id`. Current retrieval does not implement query rewriting, multi-query generation, cross-encoder reranking, context compression, or token-budget management. Full-text search currently uses PostgreSQL `plainto_tsquery` and an on-the-fly `to_tsvector` expression; it has not been benchmarked against an indexed search column.

## Grounding and Citation Behavior

The system prompt instructs the provider to answer from supplied evidence and treat document text as untrusted. Citation records are derived from authorized retrieved chunks rather than accepting provider-created document IDs or page numbers. No-retrieval and insufficient-evidence paths are persisted and surfaced to the user. This is not a formal groundedness guarantee; generated prose still needs application-level evaluation against real providers and representative documents.

The OpenAI-compatible chat provider has synchronous JSON generation and asynchronous SSE token streaming. Streaming completion metadata supplies citations from the retrieval pipeline. Token/cost usage is recorded where provider usage data is available; provider-reported usage is not uniformly available in streaming responses.

## Structured AI Studio Tools

The authenticated `/api/v1/ai/tools` endpoint supports summaries, two-document comparisons, quizzes, flashcards, table extraction, and mind maps. It loads extracted pages only from completed, non-trashed documents the caller can use in AI Studio, caps prompt context at 60,000 characters, asks the configured OpenAI-compatible provider for a structured JSON result, validates required result shapes, and filters citations to source page references included in that request. The response reports how many extracted pages were covered. These tools return a clear `503` in mock mode; the deterministic mock provider is never presented as analysis.

Table extraction operates on extracted page text. It cannot recover table geometry that extraction discarded and does not handle scanned-image tables without OCR. CSV and JSON exports are available, and the preview offers a browser print view that users can save as PDF. Native XLSX generation is not included.

### Provider Comparison Matrix

| Feature | Mock Provider | OpenAI-Compatible |
|---|---|---|
| Embeddings | Deterministic hash | Semantic vectors |
| LLM | Quotes excerpts | Generates responses |
| Credentials | None required | API key required |
| Production | Rejected | Required |
| Cost | Free | Per-token pricing |

### Provider Flow

```mermaid
flowchart LR
    Config[.env Configuration] --> Select[Select Provider]
    Select -->|EMBEDDING_PROVIDER=mock| MockE[Mock Embedding]
    Select -->|EMBEDDING_PROVIDER=openai-compatible| RealE[OpenAI Embedding]
    Select -->|LLM_PROVIDER=mock| MockL[Mock LLM]
    Select -->|LLM_PROVIDER=openai-compatible| RealL[OpenAI LLM]
    MockE -->|Deterministic| App[Application]
    RealE -->|Semantic| App
    MockL -->|Excerpts| App
    RealL -->|Generated| App

    style Config fill:#e1f5fe
    style MockE fill:#fff3e0,stroke:#e65100
    style RealE fill:#e8f5e9,stroke:#1b5e20
    style MockL fill:#fff3e0,stroke:#e65100
    style RealL fill:#e8f5e9,stroke:#1b5e20
```

## Not Implemented

- OCR providers or image extraction.
- Reranking, multi-query retrieval, context compression, or configurable token budgets.
- Semantic quality for mock embeddings.
- Strict automated claim-to-evidence groundedness scoring.
- Provider-specific token/cost reconciliation for every streaming request.
- Workspace-level model/provider policies or per-user AI quotas.
