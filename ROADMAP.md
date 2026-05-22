# ClauseGuard AI — Roadmap

> Living document. Single source of truth for what's done, what's next, and why.
> Replaces the previous `PLAN.md` + `FIXES_PLAN.md` (consolidated 2026-05-20).

---

## Snapshot — 2026-05-20

After the audit & fix pass on 2026-05-20:

| Dimension | Score / 10 | Trend |
|---|---|---|
| Backend architecture | 8.0 | stable |
| Frontend architecture | 7.5 | stable |
| Database design | 8.5 | stable |
| UI / visual polish | 7.0 | ↑ from 6.5 (sign-out fixed, score bug fixed, toast styled & repositioned, login emails fixed) |
| UX clarity | 7.0 | ↑ from 6.0 (no false error toasts on dashboards) |
| AI value perception | 5.5 | stable — awaiting AI exec summary card |
| Documentation | 7.0 | ↑ from 4.5 (README rewritten to match reality, CHANGELOG modernised, planning docs consolidated) |
| Project hygiene | 8.0 | ↑ from 3.5 (logs/caches/dist removed, .gitignore restored, leaked API-key in .env.example replaced) |
| Investor readiness | 6.5 | ↑ from 5.0 |

**Verdict:** moved from "moderate BETA-prototype" to "credible BETA" in one cleanup pass. The remaining gap to "world-class" is in Sprint 1 (AI perception) and Sprint 2 (architecture & observability).

---

## Sprint 0 — Done (2026-05-20)

- [x] Score display bug — `ComplianceScoreComponent` auto-normalises 0–1 to 0–100
- [x] False "An unexpected error occurred" toast — error interceptor now suppresses non-fatal endpoints
- [x] Snackbar moved from bottom-center to top-right with branded red-left-border treatment
- [x] Missing `/api/v1/analytics/overview` endpoint — added as alias of `/portfolio`
- [x] Admin Jurisdiction Library data contract — admin endpoint now returns `{items, total}` like the public one
- [x] Sign Out button visibility regression — restored contrast + brand hover state
- [x] Login demo emails wrapping mid-word — fixed CSS + shortened emails
- [x] `requirements.txt` duplicate `slowapi` removed
- [x] `/health/live` and `/health/ready` Kubernetes-style probes added
- [x] `.gitignore` expanded + restored
- [x] `.env.example` cleaned of what looked like a live Azure DI key; Pinecone references corrected to Qdrant
- [x] README reduced from 417 → 145 lines, all known documentation drift reconciled (Pinecone→Qdrant, Highcharts→D3, port 8002→8000, tasks/→workers/, screenshot count truthful)
- [x] CHANGELOG modernised to Keep-a-Changelog format with full Unreleased section
- [x] Stale logs (`backend_stderr.log`, `backend_stdout.log`, etc.), `celerybeat-schedule`, `frontend/dist/`, May-19 duplicate screenshots, broken `08_contracts/`/`09_contracts/` directories removed

### ⚠️ User action still required (cannot do unilaterally)

- [ ] **Rotate the Azure Document Intelligence key** that was pasted as a live value into the old `.env.example` (line 26). Do this in the Azure Portal → your-resource → Keys and Endpoint → **Regenerate**. Then update your local `.env`.
- [ ] **Rotate any OpenAI API key** that has been committed to history. OpenAI dashboard → **API keys** → revoke + create a new `sk-proj-...`.
- [ ] **If this project was ever pushed to a remote**, purge `.env` from history with `git filter-repo --path .env --invert-paths`.

---

## Sprint 1 — AI value perception (2 weeks)

Goal: make the AI capabilities obvious in the UI, not just in the database.

- [ ] AI Executive Summary card at the top of `/contracts/:id` (1 paragraph, top 3 actions, confidence)
- [ ] AI confidence badge on every compliance gap (`Critical · 94%`)
- [ ] "Explain this gap" expandable panel per row (prompt evidence + article citation)
- [ ] Show analysis latency post-run (`Completed in 12.4 s`)
- [ ] Mid-flight progress states: `Extracting → Classifying → Checking rules → Generating remediation`
- [ ] Hero compliance gauge on contract detail (220 px radial + severity pills)
- [ ] Persistent "Ask ClauseGuard" floating button (RAG entry from anywhere)

---

## Sprint 2 — Architecture & observability (3 weeks)

- [ ] Initialise Alembic properly; baseline V001 as a real revision, generate migrations for subsequent column adds
- [ ] Expand `gap_type_enum` to ~18 values; deprecate the workaround `title` column in `compliance_gaps`
- [ ] Add `CHECK (compliance_score_avg BETWEEN 0 AND 100)` constraint on `contracts`
- [ ] Add Sentry SDK (`sentry-sdk[fastapi]` + `@sentry/angular`)
- [ ] Add OpenTelemetry instrumentation (`opentelemetry-instrumentation-fastapi` + sqlalchemy)
- [ ] Migrate Angular feature modules → standalone components
- [ ] Verify lazy loading on every feature route in `app-routing.module.ts`
- [ ] Replace `requirements.txt` with `pyproject.toml` + a `uv` lockfile
- [ ] Add structured logging (`structlog`) — JSON to stdout for log aggregator
- [ ] Audit & either rename or fold `_phase_bc_endpoints.py` into a proper router
- [ ] Add JWT auth to WebSocket endpoints

---

## Sprint 3 — Premium SaaS feel (3 weeks)

- [ ] Command palette (⌘K / Ctrl+K) — global nav + contract search + AI Q&A entry
- [ ] Dark mode toggle (Material 3 theming + `prefers-color-scheme`)
- [ ] Split-screen login with animated SVG of contract scanning
- [ ] Pre-upload AI preview panel (extract contract type, parties, dates from filename + page-1 text)
- [ ] Replace Material icons with `lucide-angular` for consistent stroke weight
- [ ] PWA / service worker for mobile installability
- [ ] Migrate Karma → Jest
- [ ] Add Playwright E2E + `@axe-core/playwright` accessibility tests

---

## Sprint 4 — Investor positioning (3 weeks)

- [ ] Reorganise to monorepo layout: `apps/api/` + `apps/web/` + `infra/` + `tools/`
- [ ] Terraform or Bicep deployment blueprint in `infra/`
- [ ] GitHub Actions CI: lint + test + build + `pip-audit` + `npm audit`
- [ ] Automated screenshot regression in CI (Playwright snapshots)
- [ ] STRIDE threat model + SOC 2 readiness checklist in `docs/SECURITY.md`
- [ ] Investor pitch deck pulling metrics from this roadmap

---

## North Star

A senior compliance officer should be able to:

1. Drag a 60-page contract onto the upload zone
2. Watch the AI work (sub-90 s) with named, meaningful progress steps
3. See an AI-written one-paragraph executive summary at the top of the detail page
4. Drill into any gap and read the AI's reasoning + suggested replacement clause
5. Drag the gap onto the remediation board — and have the AI re-analyse on resolve

When all five feel inevitable instead of clever, ClauseGuard AI is ready for a Series A.
