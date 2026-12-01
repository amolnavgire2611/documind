# Author: Amol Navgire
# RAG Pipeline

## RAG Pipeline Flow

```mermaid
flowchart TD
    R1[1. Authenticate User & Scope Document IDs] --> R2[2. Extract PDF Text Page by Page with PyMuPDF]
    R2 --> R3[3. Normalize and Chunk Text, Retain Page Numbers]
    R3 --> R4[4. Generate Embeddings with Configured Provider]
    R4 --> R5[5. Persist Vectors + Provider/Model Metadata]
    R5 --> R6[6. Embed the Question]
    R6 --> R7[7. Retrieve Cosine-Nearest Authorized Chunks]
    R7 --> R8[8. PostgreSQL: Full-Text + RRF Fusion<br/>SQLite: Vector Similarity Only]
    R8 --> R9[9. Apply Owner/Workspace Scope + Similarity Threshold]
    R9 --> R10[10. Construct Evidence Context]
    R10 --> R11[11. Call LLM Provider<br/>Streaming: SSE Token Events]
    R11 --> R12[12. Build Citations from Authorized Retrieved Chunks]
    R12 --> R13[13. Persist Answer + Citations]

    style R1 fill:#e1f5fe,stroke:#01579b
    style R2 fill:#fff3e0,stroke:#e65100
    style R3 fill:#f3e5f5,stroke:#4a148c
    style R4 fill:#e8f5e9,stroke:#1b5e20
    style R5 fill:#fce4ec,stroke:#880e4f
    style R6 fill:#e1f5fe,stroke:#01579b
    style R7 fill:#fff3e0,stroke:#e65100
    style R8 fill:#f3e5f5,stroke:#4a148c
    style R9 fill:#e8f5e9,stroke:#1b5e20
    style R10 fill:#fce4ec,stroke:#880e4f
    style R11 fill:#f1f8e9,stroke:#33691e
    style R12 fill:#e8f5e9,stroke:#1b5e20
    style R13 fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px
```

1. Authenticate the user and scope document IDs.
2. Extract PDF text page by page with PyMuPDF.
3. Normalize and chunk text while retaining page numbers.
4. Generate embeddings with the configured provider.
5. Persist vectors and provider/model metadata.
6. Embed the question and retrieve cosine-nearest authorized chunks.
7. On PostgreSQL, retrieve full-text candidates and fuse both ranked lists; SQLite uses vector similarity only.
8. Apply private-owner/workspace role scope and the similarity threshold, then construct the evidence context.
9. Call the configured LLM provider. Streaming chat sends SSE token events and persists the completed response.
10. Build citations from the authorized retrieved chunks and persist them with the answer.

### Retrieval Strategy Comparison

| Strategy | SQLite | PostgreSQL |
|---|---|---|
| Vector Search | Cosine similarity (Python) | pgvector cosine distance |
| Full-Text | Not available | `plainto_tsquery` + RRF |
| Rank Fusion | N/A | Reciprocal Rank Fusion |
| Scope | Owner only | Owner + Workspace |
| Scale | Small libraries | Production workloads |

Mock providers are deterministic and clearly labeled. Mock vectors are not semantic, and mock chat quotes excerpts without calling an LLM. Scanned PDFs require OCR, which is not integrated. Query rewriting, reranking, context compression, and per-user token budgets are not implemented.
