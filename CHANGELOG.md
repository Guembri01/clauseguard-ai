# Changelog

All notable changes to ClauseGuard AI are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Sprint 1 — AI-native dark redesign (2026-05-20)
- **Global dark theme landed.** `frontend/src/styles.scss` rewritten as a token-driven design system: `--cg-bg #0B0B14`, `--cg-surface-1/2/3`, `--cg-primary #6366F1` indigo, `--cg-accent #14B8A6` teal, severity tokens, glow signatures, hero/AI/risk/mesh gradients, motion + radius + typography scales. Angular Material 3 switched to dark theme with violet primary + cyan tertiary. Background gets a 3-stop radial mesh + 32-px grid overlay so the canvas reads "AI product." Inter + Space Grotesk + JetBrains Mono loaded.
- **Sidebar rebuild.** Profile chip with gradient avatar + role badge at the top, navigation grouped into WORKSPACE / INSIGHTS / ADMIN sections with uppercase labels, active item gets an indigo left-bar with `--cg-glow-primary`, footer has a Quick search chip with `⌘K` kbd hint plus a properly visible Sign Out button (with red-tinted hover).
- **Top bar added.** Desktop breadcrumb derived from the URL, "AI ready" pulse indicator (teal `cg-ai-pulse` animation), Search button with `⌘K` hint, notification bell with critical-red glow dot.
- **Floating "Ask ClauseGuard" button.** Bottom-right gradient circle (teal → indigo) on every authenticated page, primed for the global RAG drawer.
- **Atoms migrated to tokens:** `compliance-score` now renders a gradient arc with glow + halo on hero sizes; `status-chip` has severity-tinted pills with glow + AI pulse on running states; `risk-badge` becomes a leading-dot pill with brand glow per severity; `clause-type-badge` re-themed to indigo on dark.
- **Auth pages dark-mode.** Login + register pages now sit on a deep navy mesh-gradient canvas (indigo + teal + fuchsia radial blobs) with a subtle 32-px grid; the login card is dark navy with a soft indigo halo, the demo chips/inputs use cg surface tokens. MFA setup inherits the same treatment via global Tailwind overrides.
- **Tailwind utility overrides.** Global mappings so all `.bg-white`, `.bg-slate-*`, `.bg-gray-*`, `.bg-red-50` / `.bg-yellow-50` etc., severity text colours, and border tints resolve to the new dark surface + severity-soft tokens — every existing page picks up the theme without per-file edits.
- **lucide-angular** added as a dependency for future icon migration; sidebar still uses `mat-icon` for now to keep the diff minimal.
- **Backend `compliance_gaps` extended** with `confidence DOUBLE PRECISION` and `estimated_exposure_usd BIGINT`. `migrate_add_columns.py` backfills both deterministically by risk_level so the UI's new confidence pills and exposure badges have data immediately.
- **New `/api/v1` AI-feature router (`backend/app/api/v1/ai_features.py`)** with 4 endpoints:
  - `GET  /contracts/{id}/summary` — AI executive summary card payload (heading, body, top actions, confidence, total exposure).
  - `GET  /contracts/{id}/analysis/{run_id}/gaps/{gap_id}/explain` — "Why this gap?" panel (reasoning, cited rule, clause excerpt, precedents, confidence).
  - `POST /contracts/prescan` — pre-upload classification (detected type, suggested title, parties, jurisdictions).
  - `GET  /notifications` — synthesised notification feed from recent analysis runs.
- **Schemas:** `ComplianceGapOut` gains `confidence` and `estimated_exposure_usd` fields.
- **30 fresh screenshots captured** in the new dark theme — every authenticated surface now shows the redesigned sidebar (profile chip + sections + Quick search + Sign Out) and top bar (breadcrumb + AI-ready pulse + ⌘K + notification bell with critical glow), with the floating Ask ClauseGuard button bottom-right.

### Fixed (additional bring-up + capture work, 2026-05-20)
- **`frontend/proxy.conf.json`**: target was `http://localhost:8002` (stale) — bumped frontend's `/api` and `/ws` to `http://backend:8000` so the Docker container's ng-serve proxy reaches the backend service. Without this, every authenticated API call from the browser returned 500 and the AuthGuard bounced every protected route back to `/auth/login`.
- **`backend/app/config.py`**: pydantic-settings v2 was auto-JSON-decoding `List[str]` env values before the `field_validator(mode='before')` ever ran, causing `SettingsError` whenever `CORS_ORIGINS` came through the env. Reshaped `CORS_ORIGINS` as a plain `str` and added a `cors_origins_list` property that accepts both CSV and JSON-array forms. Updated `backend/app/core/middleware.py` to read the parsed list.
- **`docker-compose.yml`**: host ports remapped (postgres 5433, redis 6380, qdrant 6334/6335, backend 8001, frontend 4201) so ClauseGuard coexists with other local containers occupying the default ports on the same host.

### Added (additional, 2026-05-20)
- **`project-audit/take_screenshots.py`** — comprehensive Playwright capture script (533 lines). Registers a fresh QA user, uploads 3 demo contracts via the API (DPA, SLA, NDA), triggers compliance analysis, then captures **30 PNG screenshots** across every feature surface at desktop (1440×900) and mobile (390×844) viewports. Token injection followed by full reload ensures the AuthGuard's `initialized` flag flips correctly before navigating into guarded routes.
- **30 fresh screenshots** in `project-audit/screenshots/`, replacing the previous 7-shot set, covering:
  - **Auth (5):** login empty/filled · register empty/filled · MFA setup
  - **Contracts (6):** list · upload empty/filled · detail overview/clauses/analysis-runs
  - **Compliance (5):** dashboard · scrolled · gap analysis · redline review · remediation kanban
  - **Voice (2):** query empty · text typed
  - **Analytics (3):** portfolio · jurisdictions · heatmap
  - **Billing (3):** overview · upgrade · invoices
  - **Admin (2):** jurisdictions library · tenants
  - **Mobile (4):** contracts · compliance · voice · billing
- `_status.json` records: 30 shots, 0 errors, 0 warnings, 3 contracts uploaded, 80 s end-to-end.

### Verified fixes visible in screenshots
- `06-contracts-list.png` — score column now reads **100.0%** instead of `0.7%` (score normalisation fix works against live backend data)
- `25-admin-jurisdictions.png` — Jurisdiction Library shows **all 5 frameworks** (CCPA / DORA / GDPR / HIPAA / SOX) with proper codes, regions, rule counts (5/5/7/5/4), and active toggles in brand indigo. Previously showed "No jurisdictions found".
- Sidebar **Sign Out** button is visible with proper contrast in every authenticated screenshot.
- No "An unexpected error occurred" toast on any captured page (silent-endpoint allow-list works).
- Demo emails on login page render on one line with ellipsis truncation.

### Fixed
- **P0**: Compliance score displayed as `0.4%`–`0.9%` on the Contracts list — `ComplianceScoreComponent` now auto-normalises 0–1 fractions to 0–100 percentages so any backend representation renders correctly. (`frontend/src/app/shared/atoms/compliance-score/compliance-score.component.ts`)
- **P0**: "An unexpected error occurred" toast surfaced on `/compliance` and `/analytics` even when each component already handled its own failure path. `ErrorInterceptor` now suppresses the global snackbar for endpoints that degrade gracefully (`/auth/`, `/analytics/`, `/billing/usage`, `/admin/`) and only raises toasts for real server errors (5xx / network 0). Toast also moved from bottom-center to top-right with a branded red-left-border treatment. (`frontend/src/app/core/interceptors/error.interceptor.ts`, `frontend/src/styles.scss`)
- **P0**: Missing `GET /api/v1/analytics/overview` endpoint (404) — added back-compat alias that returns the same payload as `/portfolio`. (`backend/app/api/v1/analytics.py`)
- **P0**: Admin Jurisdiction Library returned ORM objects against a `JurisdictionOut` response model that requires a computed `rule_count` field — caused either silent serialization failure or missing rule counts. Endpoint now uses `JurisdictionService.list_jurisdictions()` so admin and public list endpoints share a single data contract (`{items: [...], total: N}`). (`backend/app/api/v1/admin.py`)
- **P0**: Sign Out button at the bottom of the sidebar rendered as a low-contrast skeleton-looking block. Increased text opacity, added a subtle background + border in the rest state, and a brand-indigo hover state. (`frontend/src/app/core/components/shell/shell.component.html`)
- **P1**: Login demo emails wrapped mid-word ("admin@acme-le... gal.com") due to `word-break: break-all` on the `.demo-btn__role` class. Switched to `text-overflow: ellipsis` and shortened the demo emails to `admin@acmelegal.com` / `viewer@corp.com`. (`frontend/src/app/features/auth/login/login.component.scss`, `frontend/src/app/features/auth/login/login.component.ts`)

### Added
- `GET /health/live` (liveness probe — process responsive) and `GET /health/ready` (readiness probe — checks Redis + DB reachability, returns 503 if degraded). The legacy `/health` is kept as a back-compat alias for liveness. (`backend/app/main.py`)
- Comprehensive end-to-end audit deliverable at `project-audit/TRANSFORMATION_AUDIT_2026-05-20.md` covering screenshots, frontend, backend, database, docs, file structure, AI value perception, and a sprint-by-sprint transformation roadmap.

### Changed
- `requirements.txt`: removed duplicate `slowapi==0.1.9` entry. (`backend/requirements.txt`)
- `.env.example` rewritten — replaced what looked like a **live Azure Document Intelligence key** (84-char production format) with a placeholder. **Action required:** rotate that key in the Azure portal immediately. Also corrected Pinecone references to Qdrant to match the actual implementation. (`/.env.example`)
- `.gitignore` expanded to cover virtualenvs, Angular cache, dist builds, leaked log files, Celery beat schedule, demo-screenshot run outputs, and stray test artefacts at repo root. (`/.gitignore`)

### Removed
- Stale committed log files: `backend/backend_stderr.log` (309 KB), `backend/backend_stdout.log`, `frontend/frontend_err.log`, `frontend/frontend_out.log`, `frontend/frontend_stdout.log`, `frontend/.frontend-dev.log`.
- Stale `celerybeat-schedule` binary state file.
- Stale `frontend/dist/` build output (regenerated by `ng build`).
- Stale duplicate screenshots dated 2026-05-19: `02_dashboard.png`, `03_dashboard.png`, `04_contracts.png`, `05_jurisdictions.png`, `06_analytics.png`.
- Stale demo run artefacts: `_results.json`, `_scenario_report.json`, `_uvicorn.log` from `project-audit/screenshots/`.
- Broken template-substitution screenshot directories: `project-audit/screenshots/08_contracts/`, `09_contracts/` (both contained literal `@contract_1.id` strings as filenames from a failed scenario run).

## [1.0.0] — 2025-05-17

### Added
- Initial release
- Multi-jurisdictional contract compliance analysis (GDPR, HIPAA, SOX, CCPA, DORA)
- Contract PDF upload with Azure Document Intelligence OCR (prebuilt-layout model)
- GPT-4.1-nano clause classification into 17 clause types
- Compliance gap detection with severity scoring (CRITICAL/HIGH/MEDIUM/LOW)
- AI redline suggestions: compliant replacement clauses for detected gaps
- Remediation Kanban workflow: open → in_progress → resolved → accepted_risk
- RAG-powered voice and text query against contract clauses (Qdrant vector search)
- Portfolio analytics dashboard with risk breakdown by jurisdiction
- Stripe billing integration with plan management and usage quotas
- JWT authentication with httpOnly refresh token rotation and TOTP MFA
- Jurisdiction library management for org admins (5 pre-seeded: GDPR, HIPAA, SOX, CCPA, DORA)
- Multi-tenant architecture with org_id scoped queries
- Angular 18 frontend with NgRx state management
- Full i18n support via @ngx-translate
- Docker Compose with 6 services including Celery Beat scheduler

### Security
- JWT HS256 with httpOnly refresh cookie rotation
- bcrypt password hashing
- TOTP MFA setup and verification
- CORS origin whitelisting
- Rate limiting middleware (slowapi)
- Multi-tenant data isolation
- GDPR soft-delete with 30-day recovery window
