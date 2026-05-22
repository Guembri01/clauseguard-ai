# Architecture — ClauseGuard AI

## Overview
ClauseGuard AI is a multi-jurisdictional contract compliance platform. It extracts clauses from uploaded contract PDFs via Azure Document Intelligence OCR, classifies them using GPT-4.1-nano, and evaluates each clause against compliance rules for GDPR, HIPAA, SOX, CCPA, and DORA frameworks. Attorneys and compliance officers track remediation via a Kanban workflow.

## System Components

```
┌─────────────────────────────────────────────┐
│                  Browser                    │
│       Angular 18 SPA (port 4200)            │
└──────────────────┬──────────────────────────┘
                   │ HTTP / REST API (proxied)
                   ▼
┌─────────────────────────────────────────────┐
│         FastAPI Backend (port 8000)         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │  Auth    │  │ Contract │  │ Billing  │  │
│  │  Router  │  │ Routers  │  │  Router  │  │
│  └──────────┘  └──────────┘  └──────────┘  │
└───────┬────────────┬───────────┬────────────┘
        │            │           │
  ┌─────▼────┐  ┌────▼─────┐  ┌─▼───────────────────┐
  │PostgreSQL│  │  Redis + │  │  External Services   │
  │ (async)  │  │  Celery  │  │  OpenAI / Azure DI  │
  │SQLAlchemy│  │ 6 queues │  │  Stripe / Qdrant    │
  └──────────┘  └──────────┘  └─────────────────────┘
```

## Key Modules

### Backend (`backend/app/`)
| Module | Responsibility |
|--------|---------------|
| `main.py` | FastAPI app factory with lifespan management |
| `config.py` | Pydantic Settings — all env vars typed and validated |
| `database.py` | Async SQLAlchemy engine and session factory |
| `api/v1/auth.py` | JWT authentication, MFA, refresh tokens |
| `api/v1/contracts.py` | Contract upload, list, detail, clauses |
| `api/v1/analysis.py` | Trigger compliance analysis, list analysis runs |
| `api/v1/clauses.py` | Clause extraction and classification |
| `api/v1/analytics.py` | Portfolio KPIs and risk breakdown |
| `api/v1/billing.py` | Stripe integration, plan management |
| `api/v1/jurisdictions.py` | Jurisdiction library (GDPR, HIPAA, SOX, CCPA, DORA) |
| `api/v1/admin.py` | Tenant management and admin operations |
| `api/v1/query.py` | RAG voice/text query against contract clauses |
| `services/ocr.py` | Azure Document Intelligence clause extraction |
| `services/analysis.py` | GPT-4.1-nano compliance gap analysis |
| `services/rag.py` | Qdrant vector search for RAG queries |

### Frontend (`frontend/src/app/`)
| Module | Responsibility |
|--------|---------------|
| `features/auth/` | Login, register, MFA setup pages |
| `features/contracts/` | Upload, list, detail, PDF viewer with annotations |
| `features/compliance/` | Gap analysis, redline suggestions, Kanban remediation |
| `features/analytics/` | Portfolio KPIs and risk breakdown charts |
| `features/billing/` | Plan, usage quota, invoice management |
| `features/admin/` | Jurisdiction library, tenant management |
| `core/` | Auth guard, HTTP interceptors, services |
| `store/` | NgRx state management (auth, contracts, compliance) |

## Authentication Flow
1. User submits credentials to `POST /api/v1/auth/login`
2. Backend validates with bcrypt, returns JWT (15 min) + httpOnly refresh cookie
3. If MFA enabled, user completes TOTP verification
4. Angular HTTP interceptor attaches `Authorization: Bearer <token>` to all requests
5. Refresh token rotation happens automatically on token expiry

## AI Pipeline: Contract Analysis
1. User uploads PDF to `POST /api/v1/contracts` (multipart/form-data)
2. File stored in Azure Blob (or local fallback)
3. Celery [ocr queue]: Azure Document Intelligence `prebuilt-layout` extracts text
4. GPT-4.1-nano classifies each paragraph into one of 17 clause types
5. User triggers `POST /api/v1/contracts/{id}/analysis` with jurisdiction IDs
6. Celery [analysis queue]: GPT-4.1-nano evaluates each clause against jurisdiction rules
7. Compliance gaps created with severity (CRITICAL/HIGH/MEDIUM/LOW) and remediation suggestions
8. Compliance score computed (0–100) per jurisdiction

## Data Flow
1. User action → Angular component → NgRx action dispatch
2. NgRx effect calls service function
3. Angular HTTP interceptor adds JWT header
4. FastAPI router handler → SQLAlchemy async query → PostgreSQL
5. Long-running tasks → Celery queue → Redis broker → worker process
6. Worker → AI service → result stored in DB
7. Frontend polls for task completion and updates NgRx store
