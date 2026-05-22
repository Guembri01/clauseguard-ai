-- ============================================================
-- ClauseGuard AI — V001 Initial Schema
-- PostgreSQL 16
-- ============================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- ============================================================
-- ENUMS
-- ============================================================

DO $$ BEGIN
    CREATE TYPE user_role_enum AS ENUM ('org_admin', 'legal_admin', 'reviewer', 'viewer');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE contract_type_enum AS ENUM ('nda', 'msa', 'sla', 'employment', 'vendor', 'partnership', 'license', 'other');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE contract_status_enum AS ENUM ('uploaded', 'ocr_processing', 'ocr_complete', 'analysis_pending', 'analysis_running', 'analysis_complete', 'archived', 'deleted');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE clause_type_enum AS ENUM ('confidentiality', 'limitation_of_liability', 'indemnification', 'data_protection', 'intellectual_property', 'termination', 'governing_law', 'dispute_resolution', 'force_majeure', 'payment_terms', 'warranties', 'audit_rights', 'subcontracting', 'notice', 'amendment', 'entire_agreement', 'other');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE analysis_status_enum AS ENUM ('pending', 'running', 'complete', 'failed');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE risk_level_enum AS ENUM ('critical', 'high', 'medium', 'low');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE gap_type_enum AS ENUM ('missing_clause', 'insufficient_clause', 'conflicting_clause', 'non_compliant_language', 'missing_disclosure');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE gap_status_enum AS ENUM ('open', 'accepted', 'rejected', 'remediated', 'deferred');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE task_status_enum AS ENUM ('pending', 'in_progress', 'in_review', 'complete', 'overdue');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE task_priority_enum AS ENUM ('critical', 'high', 'medium', 'low');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE subscription_status_enum AS ENUM ('active', 'past_due', 'canceled', 'trialing', 'incomplete');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ============================================================
-- TABLES
-- ============================================================

-- Organizations
CREATE TABLE IF NOT EXISTS organizations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                    VARCHAR(255) NOT NULL,
    domain                  VARCHAR(255) UNIQUE,
    plan                    VARCHAR(50) NOT NULL DEFAULT 'starter',
    jurisdiction_licenses   JSONB NOT NULL DEFAULT '{}',
    contract_quota          INTEGER NOT NULL DEFAULT 10,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS org_settings (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id      UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    key         VARCHAR(100) NOT NULL,
    value       TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (org_id, key)
);

-- Users
CREATE TABLE IF NOT EXISTS users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id              UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    email               VARCHAR(255) UNIQUE NOT NULL,
    hashed_password     VARCHAR(255) NOT NULL,
    full_name           VARCHAR(255),
    role                user_role_enum NOT NULL DEFAULT 'reviewer',
    mfa_secret          VARCHAR(64),
    mfa_enabled         BOOLEAN NOT NULL DEFAULT FALSE,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at       TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_org_id ON users(org_id);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- API Keys
CREATE TABLE IF NOT EXISTS api_keys (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id          UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            VARCHAR(100) NOT NULL,
    key_prefix      VARCHAR(12) NOT NULL,
    key_hash        VARCHAR(255) NOT NULL,
    scopes          JSONB NOT NULL DEFAULT '{}',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_used_at    TIMESTAMPTZ
);

-- Contracts
CREATE TABLE IF NOT EXISTS contracts (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    title                   VARCHAR(500) NOT NULL,
    vendor_name             VARCHAR(255),
    contract_type           contract_type_enum NOT NULL DEFAULT 'other',
    effective_date          DATE,
    expiry_date             DATE,
    status                  contract_status_enum NOT NULL DEFAULT 'uploaded',
    compliance_score_avg    DOUBLE PRECISION,
    blob_url                VARCHAR(2048) NOT NULL,
    file_size_bytes         BIGINT NOT NULL DEFAULT 0,
    sha256_hash             VARCHAR(64) NOT NULL,
    current_version         INTEGER NOT NULL DEFAULT 1,
    uploaded_by             UUID REFERENCES users(id) ON DELETE SET NULL,
    departments             VARCHAR(500),
    is_deleted              BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at              TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_contracts_org_status ON contracts(org_id, status);
CREATE INDEX IF NOT EXISTS idx_contracts_org_deleted ON contracts(org_id, is_deleted);
CREATE INDEX IF NOT EXISTS idx_contracts_expiry ON contracts(expiry_date) WHERE expiry_date IS NOT NULL;

-- Contract Clauses
CREATE TABLE IF NOT EXISTS contract_clauses (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id                 UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    contract_version            INTEGER NOT NULL DEFAULT 1,
    clause_type                 clause_type_enum NOT NULL DEFAULT 'other',
    clause_text                 TEXT NOT NULL,
    page_number                 INTEGER,
    paragraph_index             INTEGER,
    ocr_confidence              DOUBLE PRECISION,
    classification_confidence   DOUBLE PRECISION,
    pinecone_vector_id          VARCHAR(100),
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Full-text search vector (auto-updated by trigger)
    fts_vector                  TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', clause_text)) STORED
);

CREATE INDEX IF NOT EXISTS idx_clauses_contract_type ON contract_clauses(contract_id, clause_type);
CREATE INDEX IF NOT EXISTS idx_clauses_fts ON contract_clauses USING GIN(fts_vector);

-- Jurisdictions
CREATE TABLE IF NOT EXISTS jurisdictions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) UNIQUE NOT NULL,
    code            VARCHAR(50) NOT NULL DEFAULT '',
    region          VARCHAR(100) NOT NULL,
    version         VARCHAR(50) NOT NULL DEFAULT '1.0',
    effective_date  DATE,
    description     TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- Add code column if it doesn't exist (idempotent migration for existing DBs)
DO $$ BEGIN
    ALTER TABLE jurisdictions ADD COLUMN IF NOT EXISTS code VARCHAR(50) NOT NULL DEFAULT '';
END $$;

-- Jurisdiction Rules
CREATE TABLE IF NOT EXISTS jurisdiction_rules (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    jurisdiction_id     UUID NOT NULL REFERENCES jurisdictions(id) ON DELETE CASCADE,
    article_ref         VARCHAR(100) NOT NULL,
    clause_types        TEXT[] NOT NULL DEFAULT '{}',
    requirement_text    TEXT NOT NULL,
    mandatory           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rules_jurisdiction ON jurisdiction_rules(jurisdiction_id);
CREATE INDEX IF NOT EXISTS idx_rules_clause_types ON jurisdiction_rules USING GIN(clause_types);

-- Analysis Runs
CREATE TABLE IF NOT EXISTS analysis_runs (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id             UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    initiated_by            UUID REFERENCES users(id) ON DELETE SET NULL,
    jurisdictions           JSONB NOT NULL DEFAULT '[]',
    status                  analysis_status_enum NOT NULL DEFAULT 'pending',
    started_at              TIMESTAMPTZ,
    completed_at            TIMESTAMPTZ,
    rule_version_snapshot   JSONB NOT NULL DEFAULT '{}',
    error_message           TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_runs_contract ON analysis_runs(contract_id);

-- Compliance Gaps
CREATE TABLE IF NOT EXISTS compliance_gaps (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_run_id     UUID NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
    clause_id           UUID REFERENCES contract_clauses(id) ON DELETE SET NULL,
    jurisdiction_id     UUID NOT NULL REFERENCES jurisdictions(id) ON DELETE CASCADE,
    rule_id             UUID NOT NULL REFERENCES jurisdiction_rules(id) ON DELETE CASCADE,
    gap_type            gap_type_enum NOT NULL,
    title               VARCHAR(300),
    risk_level          risk_level_enum NOT NULL,
    gpt_explanation     TEXT NOT NULL,
    redline_suggestion  TEXT,
    status              gap_status_enum NOT NULL DEFAULT 'open',
    reviewed_by         UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at         TIMESTAMPTZ,
    attorney_note       TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- Add title column if it doesn't exist (idempotent migration for existing DBs)
DO $$ BEGIN
    ALTER TABLE compliance_gaps ADD COLUMN IF NOT EXISTS title VARCHAR(300);
END $$;

CREATE INDEX IF NOT EXISTS idx_gaps_run_risk_level ON compliance_gaps(analysis_run_id, risk_level);
CREATE INDEX IF NOT EXISTS idx_gaps_status ON compliance_gaps(status);
CREATE INDEX IF NOT EXISTS idx_gaps_jurisdiction ON compliance_gaps(jurisdiction_id);

-- Remediation Tasks
CREATE TABLE IF NOT EXISTS remediation_tasks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    gap_id          UUID NOT NULL REFERENCES compliance_gaps(id) ON DELETE CASCADE,
    contract_id     UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    assigned_to     UUID REFERENCES users(id) ON DELETE SET NULL,
    created_by      UUID NOT NULL REFERENCES users(id) ON DELETE SET NULL,
    priority        task_priority_enum NOT NULL DEFAULT 'medium',
    status          task_status_enum NOT NULL DEFAULT 'pending',
    title           VARCHAR(500) NOT NULL,
    instructions    TEXT,
    due_date        DATE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tasks_assignee_status ON remediation_tasks(assigned_to, status);
CREATE INDEX IF NOT EXISTS idx_tasks_contract ON remediation_tasks(contract_id);
CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON remediation_tasks(due_date) WHERE due_date IS NOT NULL;

-- Audit Logs (append-only, partitioned by month)
CREATE TABLE IF NOT EXISTS audit_logs (
    id              UUID NOT NULL DEFAULT gen_random_uuid(),
    org_id          UUID REFERENCES organizations(id) ON DELETE SET NULL,
    user_id         UUID REFERENCES users(id) ON DELETE SET NULL,
    action          VARCHAR(100) NOT NULL,
    resource_type   VARCHAR(100) NOT NULL,
    resource_id     VARCHAR(100),
    metadata        JSONB NOT NULL DEFAULT '{}',
    ip_address      VARCHAR(50),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Create initial partitions (current year)
CREATE TABLE IF NOT EXISTS audit_logs_2026_01 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_02 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_03 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_04 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-04-01') TO ('2026-05-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_05 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_06 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_07 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-07-01') TO ('2026-08-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_08 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_09 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_10 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-10-01') TO ('2026-11-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_11 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
CREATE TABLE IF NOT EXISTS audit_logs_2026_12 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE INDEX IF NOT EXISTS idx_audit_org ON audit_logs(org_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action, created_at);

-- Voice Queries
CREATE TABLE IF NOT EXISTS voice_queries (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id     UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    audio_url       VARCHAR(2048),
    transcription   TEXT,
    answer          TEXT,
    citations       JSONB NOT NULL DEFAULT '[]',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_voice_queries_contract ON voice_queries(contract_id);
CREATE INDEX IF NOT EXISTS idx_voice_queries_user ON voice_queries(user_id);

-- Subscriptions
CREATE TABLE IF NOT EXISTS subscriptions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    stripe_subscription_id  VARCHAR(100) UNIQUE NOT NULL,
    stripe_customer_id      VARCHAR(100) NOT NULL,
    plan_name               VARCHAR(50) NOT NULL,
    status                  subscription_status_enum NOT NULL DEFAULT 'active',
    current_period_start    TIMESTAMPTZ,
    current_period_end      TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Invoices
CREATE TABLE IF NOT EXISTS invoices (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id              UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    stripe_invoice_id   VARCHAR(100) UNIQUE NOT NULL,
    amount_cents        INTEGER NOT NULL,
    currency            VARCHAR(3) NOT NULL DEFAULT 'usd',
    status              VARCHAR(50) NOT NULL,
    invoice_url         VARCHAR(2048),
    paid_at             TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- SEED DATA — 5 Jurisdictions with rules
-- ============================================================

-- GDPR
INSERT INTO jurisdictions (id, name, code, region, version, effective_date, description, is_active)
VALUES (
    '11111111-1111-1111-1111-111111111111',
    'GDPR',
    'GDPR-EU',
    'EU',
    '2016/679',
    '2018-05-25',
    'General Data Protection Regulation — EU data protection law applicable to processing of personal data of EU residents.',
    TRUE
) ON CONFLICT (name) DO UPDATE SET code = EXCLUDED.code;

INSERT INTO jurisdiction_rules (jurisdiction_id, article_ref, clause_types, requirement_text, mandatory)
VALUES
    ('11111111-1111-1111-1111-111111111111', 'Art. 5(1)(a)', ARRAY['data_protection'], 'Personal data shall be processed lawfully, fairly, and in a transparent manner.', TRUE),
    ('11111111-1111-1111-1111-111111111111', 'Art. 6', ARRAY['data_protection'], 'Processing shall be lawful only if at least one legal basis applies (consent, contract, legal obligation, vital interests, public task, legitimate interests).', TRUE),
    ('11111111-1111-1111-1111-111111111111', 'Art. 13', ARRAY['data_protection'], 'Controller must provide data subjects with information about processing at the time data is collected.', TRUE),
    ('11111111-1111-1111-1111-111111111111', 'Art. 17', ARRAY['data_protection'], 'Data subjects have the right to erasure (right to be forgotten) without undue delay.', TRUE),
    ('11111111-1111-1111-1111-111111111111', 'Art. 28', ARRAY['data_protection', 'subcontracting'], 'Controller shall only use processors who provide sufficient guarantees via a written Data Processing Agreement (DPA).', TRUE),
    ('11111111-1111-1111-1111-111111111111', 'Art. 32', ARRAY['data_protection'], 'Implement appropriate technical and organisational measures to ensure security appropriate to risk (encryption, pseudonymisation).', TRUE),
    ('11111111-1111-1111-1111-111111111111', 'Art. 44', ARRAY['data_protection'], 'Transfers of personal data to third countries may only take place if adequacy decision or appropriate safeguards exist.', TRUE)
ON CONFLICT DO NOTHING;

-- SOX
INSERT INTO jurisdictions (id, name, code, region, version, effective_date, description, is_active)
VALUES (
    '22222222-2222-2222-2222-222222222222',
    'SOX',
    'SOX-US-FED',
    'US',
    '2002',
    '2002-07-30',
    'Sarbanes-Oxley Act — US federal law governing financial reporting and internal controls for publicly traded companies.',
    TRUE
) ON CONFLICT (name) DO UPDATE SET code = EXCLUDED.code;

INSERT INTO jurisdiction_rules (jurisdiction_id, article_ref, clause_types, requirement_text, mandatory)
VALUES
    ('22222222-2222-2222-2222-222222222222', 'Sec. 302', ARRAY['warranties', 'audit_rights'], 'CEO and CFO must personally certify accuracy of financial statements and internal controls disclosure.', TRUE),
    ('22222222-2222-2222-2222-222222222222', 'Sec. 404', ARRAY['audit_rights'], 'Management must assess and report on adequacy of internal controls over financial reporting; auditor must attest.', TRUE),
    ('22222222-2222-2222-2222-222222222222', 'Sec. 802', ARRAY['entire_agreement'], 'Destruction, alteration, or falsification of financial records is prohibited; records must be retained for 5 years.', TRUE),
    ('22222222-2222-2222-2222-222222222222', 'Sec. 806', ARRAY['termination'], 'Whistleblower protections must be in place; retaliation against employees reporting violations is prohibited.', TRUE)
ON CONFLICT DO NOTHING;

-- CCPA
INSERT INTO jurisdictions (id, name, code, region, version, effective_date, description, is_active)
VALUES (
    '33333333-3333-3333-3333-333333333333',
    'CCPA',
    'CCPA-US-CA',
    'US-CA',
    '2018',
    '2020-01-01',
    'California Consumer Privacy Act — California law granting consumers rights over their personal information.',
    TRUE
) ON CONFLICT (name) DO UPDATE SET code = EXCLUDED.code;

INSERT INTO jurisdiction_rules (jurisdiction_id, article_ref, clause_types, requirement_text, mandatory)
VALUES
    ('33333333-3333-3333-3333-333333333333', 'Sec. 1798.100', ARRAY['data_protection'], 'Consumers have the right to know what personal information is being collected, used, shared, or sold.', TRUE),
    ('33333333-3333-3333-3333-333333333333', 'Sec. 1798.105', ARRAY['data_protection'], 'Consumers have the right to request deletion of their personal information.', TRUE),
    ('33333333-3333-3333-3333-333333333333', 'Sec. 1798.120', ARRAY['data_protection'], 'Consumers have the right to opt out of the sale of their personal information.', TRUE),
    ('33333333-3333-3333-3333-333333333333', 'Sec. 1798.135', ARRAY['data_protection'], 'Businesses must provide a "Do Not Sell My Personal Information" link on their website homepage.', TRUE),
    ('33333333-3333-3333-3333-333333333333', 'Sec. 1798.150', ARRAY['limitation_of_liability'], 'Consumers may bring a civil action for data breaches resulting from failure to implement reasonable security.', TRUE)
ON CONFLICT DO NOTHING;

-- HIPAA
INSERT INTO jurisdictions (id, name, code, region, version, effective_date, description, is_active)
VALUES (
    '44444444-4444-4444-4444-444444444444',
    'HIPAA',
    'HIPAA-US-FED',
    'US',
    '1996',
    '1996-08-21',
    'Health Insurance Portability and Accountability Act — US federal law protecting health information privacy and security.',
    TRUE
) ON CONFLICT (name) DO UPDATE SET code = EXCLUDED.code;

INSERT INTO jurisdiction_rules (jurisdiction_id, article_ref, clause_types, requirement_text, mandatory)
VALUES
    ('44444444-4444-4444-4444-444444444444', '45 CFR 164.502', ARRAY['data_protection', 'confidentiality'], 'Covered entities may only use or disclose PHI as permitted or required by the Privacy Rule.', TRUE),
    ('44444444-4444-4444-4444-444444444444', '45 CFR 164.308', ARRAY['data_protection'], 'Administrative safeguards: risk analysis, risk management, workforce training, access controls.', TRUE),
    ('44444444-4444-4444-4444-444444444444', '45 CFR 164.312', ARRAY['data_protection'], 'Technical safeguards: unique user identification, emergency access, automatic logoff, encryption.', TRUE),
    ('44444444-4444-4444-4444-444444444444', '45 CFR 164.314', ARRAY['subcontracting', 'data_protection'], 'Business Associate Agreements (BAAs) required for all vendors who handle PHI.', TRUE),
    ('44444444-4444-4444-4444-444444444444', '45 CFR 164.400', ARRAY['data_protection'], 'Breach notification required to HHS and affected individuals within 60 days of discovery.', TRUE)
ON CONFLICT DO NOTHING;

-- DORA
INSERT INTO jurisdictions (id, name, code, region, version, effective_date, description, is_active)
VALUES (
    '55555555-5555-5555-5555-555555555555',
    'DORA',
    'DORA-EU-2022',
    'EU',
    '2022/2554',
    '2025-01-17',
    'Digital Operational Resilience Act — EU regulation on ICT risk management and digital resilience for financial entities.',
    TRUE
) ON CONFLICT (name) DO UPDATE SET code = EXCLUDED.code;

INSERT INTO jurisdiction_rules (jurisdiction_id, article_ref, clause_types, requirement_text, mandatory)
VALUES
    ('55555555-5555-5555-5555-555555555555', 'Art. 6', ARRAY['data_protection', 'warranties'], 'Financial entities must have a sound, comprehensive, and well-documented ICT risk management framework.', TRUE),
    ('55555555-5555-5555-5555-555555555555', 'Art. 17', ARRAY['termination', 'warranties'], 'ICT-related incident management process: classify, report, and manage ICT incidents.', TRUE),
    ('55555555-5555-5555-5555-555555555555', 'Art. 28', ARRAY['subcontracting'], 'Financial entities shall only use ICT third-party service providers who adhere to appropriate security standards; contract provisions must include audit rights, data security, business continuity, and exit strategies.', TRUE),
    ('55555555-5555-5555-5555-555555555555', 'Art. 30', ARRAY['subcontracting', 'audit_rights'], 'Contracts with ICT third-party providers must include: service levels, data location, audit and inspection rights, termination rights, and sub-contracting restrictions.', TRUE),
    ('55555555-5555-5555-5555-555555555555', 'Art. 25', ARRAY['warranties'], 'Digital operational resilience testing programme required, including TLPT for significant entities.', TRUE)
ON CONFLICT DO NOTHING;

-- ============================================================
-- FUNCTIONS & TRIGGERS
-- ============================================================

-- Auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

DO $$ BEGIN
    CREATE TRIGGER update_organizations_updated_at
        BEFORE UPDATE ON organizations
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TRIGGER update_users_updated_at
        BEFORE UPDATE ON users
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TRIGGER update_contracts_updated_at
        BEFORE UPDATE ON contracts
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TRIGGER update_remediation_tasks_updated_at
        BEFORE UPDATE ON remediation_tasks
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
