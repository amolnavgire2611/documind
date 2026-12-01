# Author: Amol Navgire
# Implementation Roadmap

Checklist status reflects the current implementation: checked items are implemented and exercised where indicated in [`development-status.md`](development-status.md); unchecked items remain planned or need environment-level verification. Product capability and production-runtime verification are tracked separately.

## Roadmap Timeline

```mermaid
flowchart LR
    subgraph Phase1["Phase 1: Audit & Tech Debt"]
        P1[Inspect all modules]
        P2[Identify gaps & weaknesses]
    end
    subgraph Phase2["Phase 2: Architecture & Security"]
        P3[Enhanced documentation]
        P4[JWT secret fix]
        P5[Argon2 + refresh rotation]
        P6[CORS + security headers]
        P7[Audit logging]
    end
    subgraph Phase3["Phase 3: Ingestion & Workers"]
        P8[Celery + Redis]
        P9[Job state tracking]
        P10[Retry & backoff]
    end
    subgraph Phase4["Phase 4: RAG & Citations"]
        P11[Hybrid retrieval]
        P12[Rank fusion]
        P13[Grounded generation]
    end
    subgraph Phase5["Phase 5: Chat & Streaming"]
        P14[SSE streaming]
        P15[Conversation persistence]
    end
    subgraph Phase6["Phase 6: AI Studio"]
        P16[Summaries, quizzes, flashcards]
        P17[Table extraction, mind maps]
    end
    subgraph Phase9["Phase 9: Enterprise Tenancy"]
        P18[Organizations, workspaces, RBAC]
        P19[Invitations, scoped docs/chat]
    end
    subgraph Phase12["Phase 12: CI/CD & Ops"]
        P20[Multi-stage Docker]
        P21[CI workflow]
        P22[Backup & disaster recovery]
    end

    Phase1 --> Phase2 --> Phase3 --> Phase4 --> Phase5 --> Phase6 --> Phase9 --> Phase12

    style Phase1 fill:#e1f5fe
    style Phase2 fill:#fff3e0
    style Phase3 fill:#f3e5f5
    style Phase4 fill:#e8f5e9
    style Phase5 fill:#fce4ec
    style Phase6 fill:#f1f8e9
    style Phase9 fill:#f5f5f5
    style Phase12 fill:#e8f5e9
```

## Phase 1: Existing Repository Audit and Technical Debt

- [x] Inspect all backend modules
- [x] Inspect all frontend modules
- [x] Inspect database models and relationships
- [x] Inspect authentication and authorization
- [x] Inspect repositories and service layers
- [x] Inspect AI provider implementations
- [x] Inspect document ingestion
- [x] Inspect vector storage and retrieval
- [x] Inspect RAG implementation
- [x] Inspect frontend API integration
- [x] Inspect Docker configuration
- [x] Inspect existing tests
- [x] Identify incomplete implementations and security weaknesses

## Phase 2: Architecture, Configuration, Database Integrity, and Security Foundations

- [x] Create enhanced documentation (ARCHITECTURE, DATABASE_DESIGN, SECURITY, AI_ARCHITECTURE)
- [x] Fix JWT secret default (replace development-only-change-me)
- [x] Implement Argon2 password hashing verification
- [x] Add refresh-token reuse detection
- [x] Implement session management
- [x] Add CORS restrictions and security headers
- [x] Implement input validation and bounded upload/page limits
- [x] Add upload type/signature validation (antivirus scanning remains unimplemented)
- [x] Create secure generated storage filenames
- [x] Implement path traversal protections for stored files
- [x] Use parameterized SQLAlchemy queries
- [ ] Implement CSRF protections
- [x] Create audit logging framework

## Phase 3: Production Document Ingestion, OCR, Storage, and Background Workers

- [ ] Add S3-compatible storage abstraction
- [x] Implement local development storage
- [ ] Create signed download URLs
- [ ] Implement storage quotas and document retention
- [x] Introduce Celery with Redis background task system
- [x] Job creation and state tracking
- [x] Retry policies and exponential backoff
- [ ] Dead-letter handling
- [ ] Idempotent task execution
- [x] Worker health checks in Compose configuration (runtime verification remains open)
- [ ] Processing concurrency limits

## Phase 4: Advanced RAG, Hybrid Retrieval, Reranking, and Citations

- [x] Implement hybrid retrieval (semantic + full-text on PostgreSQL)
- [x] Implement Reciprocal Rank Fusion (RRF)
- [ ] Optional cross-encoder reranking
- [x] Metadata/document-scope filtering before retrieval
- [ ] Context deduplication
- [ ] Context compression
- [ ] Context window management
- [x] Grounded generation with citation validation
- [x] Insufficient evidence detection
- [ ] Citation coverage calculation
- [ ] Groundedness evaluation

## Phase 5: AI Chat and Streaming

- [x] Implement Server-Sent Events (SSE) for streaming
- [ ] Streaming support: initial metadata, token events, citation events, completion events, error events
- [ ] Client disconnection and cancellation handling
- [x] Provider timeout handling
- [x] Conversation history and message persistence
- [ ] Suggested questions and citation cards
- [x] Source previews and PDF page navigation

## Phase 6: AI Studio, Summarization, Report Generation, Comparison, and Extraction

- [x] Provider-backed focused document summaries with page citations (configurable summary-length variants remain open)
- [ ] Document generation: business reports, technical reports, proposals, minutes, BRDs, documentation, study notes, email drafts, FAQs, executive reports
- [ ] Document transformation: rewrite, simplify, professional tone, grammar improvement, translation, bullet points, technical explanation, content expansion
- [x] Learning: flashcards, quiz generation, MCQs, and answer explanations
- [x] Structured table extraction with provider output validation
- [x] Two-document comparison with page citations (specialized version/contradiction analysis remains open)
- [x] Mind map generation
- [ ] Presentation generation: outlines, slide content, downloadable PPTX

## Phase 7: Deep Research Engine

- [ ] Research question submission across selected documents
- [ ] Research planning and sub-question generation
- [ ] Evidence retrieval and source comparison
- [ ] Conflict detection
- [ ] Evidence synthesis
- [ ] Citation validation
- [ ] Exportable research reports
- [ ] Bounded iterations, tokens, time, and tool calls

## Phase 8: Knowledge Graph and Document Intelligence

- [ ] Entity extraction (people, organizations, dates, events, concepts)
- [ ] Relationship extraction with source provenance
- [ ] Entity deduplication
- [ ] Graph visualization data
- [ ] Search by entity
- [ ] Related document discovery
- [ ] Cross-document relationship exploration
- [ ] PostgreSQL-compatible entity/relationship storage

## Phase 9: Enterprise Organizations, RBAC, and Audit Logging

- [x] Organization model and membership
- [x] Invitations and role-based access control
- [x] Admin and member roles with custom roles
- [x] Shared document collections
- [x] Folder management
- [x] Document ownership and sharing
- [ ] Resource-level permissions
- [ ] Organization settings and usage analytics
- [x] Strict resource isolation
- [x] Audit history logging

## Phase 10: Usage Analytics, AI Evaluation, and Governance

- [ ] Document/upload/page tracking
- [ ] AI request token tracking (input/output)
- [ ] Storage consumption tracking
- [ ] Processing time tracking
- [ ] Provider cost tracking
- [ ] User activity logging
- [ ] Usage quotas and organization limits
- [ ] Per-feature limits and rate limits
- [ ] Cost alerts and usage dashboards
- [ ] AI evaluation framework (precision, recall, groundedness, etc.)
- [ ] Deterministic evaluation datasets
- [ ] Regression tests for known questions and expected citations

## Phase 11: Frontend Integration and UX Improvements

- [x] Main navigation: Dashboard, Documents, AI Assistant, AI Studio, Search, Notifications, Activity, Settings (Deep Research, Knowledge Graph, Collections, and Generated Reports remain planned)
- [x] Dashboard: total/processed/failed documents, storage usage, recent items, and category chart (AI cost analytics remain limited)
- [x] Document workspace: PDF viewer, page navigation, search/highlighting in extracted text, metadata, and AI Studio handoff
- [x] AI chat: conversation sidebar, streaming responses, markdown rendering, citation cards, source previews, stop, and document selector (regenerate/copy/suggested prompts remain open)
- [x] AI Studio: summarization, comparison, table extraction, quiz generation, flashcards, and mind maps (report generation, translation, rewriting, and presentations remain open)
- [ ] Deep Research: research question, document collection selector, progress panel, evidence panel, source comparison, final report, export controls
- [x] Enterprise workspace foundation: organizations/workspaces, roles, invitations, membership controls, scoped documents/chat, and Settings/upload/chat integration (workspace deletion and shared collections remain open)
- [x] UI requirements: responsive layouts, light/dark themes, accessible controls, loading/empty/error states, toast notifications, confirmation dialogs, pagination, search/filtering, and strict TypeScript build checks (React Query cache integration remains open)

### Phase Priority Distribution

```mermaid
pie title Roadmap Phase Distribution
    "Completed (1-6, 9)" : 7
    "In Progress (7, 8)" : 2
    "Planned (10-12)" : 3
```
```

## Phase 12: CI/CD, Deployment, Observability, Performance, and Security Verification

- [ ] Multi-stage Docker builds
- [ ] Non-root containers
- [ ] Dependency pinning
- [ ] Container health checks
- [ ] Production Nginx configuration
- [ ] PostgreSQL persistence
- [ ] Redis persistence where required
- [ ] Environment-specific configuration
- [ ] Secret management
- [ ] Alembic migrations with rollback considerations
- [ ] Worker deployment
- [ ] Automated tests in CI
- [ ] Static analysis and linting
- [ ] Dependency vulnerability scanning
- [ ] Container vulnerability scanning
- [ ] Deployment rollback documentation
- [ ] .env.example creation
- [ ] Docker Compose development setup
- [ ] Production Compose or deployment configuration
- [ ] CI workflow
- [ ] Backup and restore documentation
- [ ] Disaster recovery documentation
- [ ] Operational runbook
