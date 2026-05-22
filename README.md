# ClauseGuard AI

> Scores every clause in a 50-page contract against GDPR, HIPAA, SOX, CCPA and DORA in under two minutes — replacing a 6-hour line-by-line legal review per agreement.

<p align="center">
  <img src="docs/screenshots/01_HERO_compliance_heatmap.png" alt="Compliance heatmap across five regulators (GDPR, HIPAA, SOX, CCPA, DORA) over six months, with green/amber/red cells and a per-jurisdiction breakdown showing critical and high gaps per regulator." width="720">
</p>

---

## The problem

Legal-ops teams at mid-size SaaS companies need every vendor and customer contract to clear **five regulators at once**: GDPR (EU privacy), HIPAA (US health data), SOX (US financial controls), CCPA (California privacy), DORA (EU digital operational resilience). A single senior lawyer reads each contract clause-by-clause, mapping every term against every regulator's text. Six hours per agreement, multiplied by ~20 agreements per month, equals one full-time lawyer just on multi-jurisdictional review.

## What this does

ClauseGuard uploads the contract PDF, extracts every clause with structured parsing, runs each clause through a per-regulator analyzer, scores compliance from 0–100, surfaces gaps as actionable findings, and renders a monthly heatmap so legal leadership can see whether the portfolio is improving or drifting. A redline-review screen highlights the exact wording to change, and a remediation Kanban tracks each gap to closure.

## Real-world scenario

> A privacy lawyer at a mid-size SaaS company uploads an MSA from a new EU enterprise customer. 90 seconds later ClauseGuard returns: **GDPR 65 % (1 critical, 3 high)** — *missing data-processor sub-clause*, *unbounded retention period in Section 7.3*, *no DPIA reference*; **HIPAA 78 % (0 critical, 1 high)** — *BAA referenced but not attached*; **SOX/CCPA/DORA pass**. She opens *Redline Review*, accepts the AI-suggested rewording on three clauses, drags two gaps into the *Counsel Review* lane of the remediation Kanban, and sends the marked-up PDF back to the customer.

**Before this tool:**
- Print contract (or open in Word with tracked changes)
- Open each regulator's reference text in a separate tab
- Read every clause, mark gaps in margin
- Maintain a manual spreadsheet of open findings per contract
- **Total: ~6 hours per contract; one full-time lawyer per ~20 contracts/month**

**With this tool:**
- Drag PDF into the upload zone
- Wait ~90 s for the analysis
- Review the heatmap + per-regulator gaps
- Accept or edit AI rewording on the redline screen
- **Total: ~15 minutes of focused review per contract**

## Example

**Input** — clause extracted from an uploaded MSA:

```
Section 7.3 — Data Retention.
Provider shall retain Customer Data for as long as Provider deems
operationally necessary, including for analytics and product improvement
purposes.
```

**Output** — finding surfaced by the GDPR analyzer:

```json
{
  "regulator": "GDPR",
  "severity": "high",
  "clause_id": "section-7.3",
  "title": "Unbounded data retention",
  "ai_explanation": "Section 7.3 grants the Provider open-ended retention rights without a stated maximum period or deletion trigger, contradicting GDPR Art. 5(1)(e) storage-limitation principle and Art. 17 right to erasure.",
  "confidence": 0.92,
  "suggested_rewording": "Provider shall retain Customer Data only for as long as necessary to fulfil the purposes set out in this Agreement, and in any event no longer than 24 months after termination, after which Provider shall delete or anonymise the data within 30 days.",
  "regulator_anchor": "GDPR Art. 5(1)(e), Art. 17"
}
```

## Why it saves time

| Metric | Manual approach | ClauseGuard | Improvement |
|---|---|---|---|
| Time per contract | ~6 hours | **~15 min review** | ~24× faster |
| Regulators covered concurrently | 1 at a time | 5 in parallel | 5× breadth |
| Portfolio visibility | spreadsheet | live heatmap + jurisdiction breakdown | qualitative leap |

## Key features

- **Multi-jurisdictional analyzer** for GDPR, HIPAA, SOX, CCPA, DORA running in parallel against each clause.
- **Compliance heatmap** — jurisdictions × months with green/amber/red cells; immediate "are we improving?" answer.
- **Per-regulator breakdown** with contract count, average score, critical-gap count, high-gap count.
- **Redline review** — AI-suggested rewording rendered as a clause-level diff.
- **Remediation Kanban** — gaps move through *Open → Counsel Review → Negotiating → Closed* lanes.
- **Voice query** — ask "show me every contract with an unbounded retention clause" in plain English.
- **Prompt-injection sanitization** on every clause-level AI call.
- **Multi-tenant** with per-tenant billing and admin tabs.

## How it works

The non-obvious decision was to **run one analyzer per regulator instead of a single mega-prompt** asking the model to check all five at once. Per-regulator analyzers stay short (one regulator's vocabulary + one regulator's clause patterns), which keeps prompt cost low and lets the system add a sixth regulator without retraining the others. Each analyzer is hardened with input sanitization, which matters because every clause is attacker-controlled text from a vendor's contract.

## Architecture

```mermaid
flowchart LR
    PDF[Contract PDF] -->|extract| Clauses[Clause Records]
    Clauses --> GDPR[GDPR Analyzer]
    Clauses --> HIPAA[HIPAA Analyzer]
    Clauses --> SOX[SOX Analyzer]
    Clauses --> CCPA[CCPA Analyzer]
    Clauses --> DORA[DORA Analyzer]
    GDPR --> Findings[(Findings + Scores)]
    HIPAA --> Findings
    SOX --> Findings
    CCPA --> Findings
    DORA --> Findings
    Findings --> Heatmap[Compliance Heatmap]
    Findings --> Redline[Redline Review]
    Findings --> Kanban[Remediation Kanban]
```

## Screenshots

### Multi-jurisdictional compliance heatmap

<img src="docs/screenshots/01_HERO_compliance_heatmap.png" alt="Heatmap of GDPR/HIPAA/SOX/CCPA/DORA compliance over six months with colour-coded cells and a jurisdiction-breakdown table beneath." width="720">

*The "are we improving?" question answered in one glance.*

### Contract overview with extracted clauses

<img src="docs/screenshots/10_contract_overview.png" alt="Contract detail showing extracted clauses with per-clause regulator tags." width="640">

### Redline review

<img src="docs/screenshots/02_redline_review.png" alt="Redline review with AI-suggested rewording shown as a clause-level diff." width="640">

### Remediation Kanban

<img src="docs/screenshots/03_remediation_kanban.png" alt="Kanban with Open / Counsel Review / Negotiating / Closed lanes." width="640">

### Gap analysis

<img src="docs/screenshots/04_gap_analysis.png" alt="Gap analysis page with severity counts and per-clause anchor links." width="640">

### Voice query

<img src="docs/screenshots/05_voice_query.png" alt="Voice query bar with a natural-language question entered." width="640">

## Stack

- **Backend:** `fastapi` (async API), `sqlalchemy` + PostgreSQL (clause + finding persistence), `openai` SDK (per-regulator analyzers with prompt-injection sanitization), `azure-ai-documentintelligence` (clause extraction from PDFs), `reportlab` (compliance brief PDF).
- **Frontend:** `react` + `vite`, `@tanstack/react-query`, `zustand`, `react-hook-form` + `zod`, `cmdk` for ⌘K, `recharts` for the heatmap.
- **Infra:** Docker Compose (api, worker, postgres, redis, frontend).

## Quick start

```bash
git clone https://github.com/Guembri01/clauseguard-ai.git
cd clauseguard-ai
cp .env.example .env   # OPENAI_API_KEY, AZURE_DI_*, JWT_SECRET
docker compose up -d
# API: http://localhost:8002/docs — UI: http://localhost:5002
```

## Limitations

- **English contracts only.** Per-regulator analyzers reason on English clause text. French DPAs need a localized analyzer set.
- **Five regulators built-in.** PCI-DSS, NIS2, AI Act and others need new analyzer modules (the pattern is in place, but the prompts and clause anchors are not).
- **PDF-first, not Word-first.** DOCX input flows through PDF conversion and loses some structured formatting that lawyers expect.
- **Per-clause AI calls cost money.** A 50-page contract triggers ~80 per-regulator analyzer calls; the cost is bounded but it isn't zero.

## Roadmap

- [ ] PCI-DSS + NIS2 + EU AI Act analyzer modules.
- [ ] Native DOCX ingestion with track-changes export.
- [ ] Customer-facing portal so vendors can self-review before submitting.
- [ ] Negotiation history: compare clause v1 vs v2 vs v3 over the redline lifecycle.
- [x] Five-regulator parallel analysis.
- [x] Compliance heatmap.
- [x] Redline review with AI rewording.
- [x] Remediation Kanban.

## What I learned

- **One analyzer per regulator beats one mega-prompt** — both on cost and on adding the next regulator without breaking the previous ones.
- **Prompt-injection sanitization on legal text is non-optional.** Every clause is attacker-controlled input; treat it like that.

## License

Released under the [MIT License](LICENSE).

## Acknowledgements

Built with [FastAPI](https://fastapi.tiangolo.com/), [SQLAlchemy](https://www.sqlalchemy.org/), [React](https://react.dev/), [TanStack Query](https://tanstack.com/query), [Azure Document Intelligence](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/), and [ReportLab](https://www.reportlab.com/).
