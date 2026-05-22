"""Phase A + B + C tests for ClauseGuard — voice contract review + audit + brief PDF."""
from __future__ import annotations

import hashlib
import os
import uuid

import pytest


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _mock_whisper_and_fraud_gpt():
    os.environ["MOCK_WHISPER"] = "true"
    os.environ["MOCK_FRAUD_GPT"] = "true"
    yield
    os.environ.pop("MOCK_WHISPER", None)
    os.environ.pop("MOCK_FRAUD_GPT", None)


# ---- unit tests --------------------------------------------------------


async def test_voice_clauses_jurisdiction_liability_decision():
    from app.services.contract_voice_analyzer import (
        detect_voice_clauses,
        detect_ambiguity_calls,
        extract_voice_amounts,
        detect_decision,
        detect_undisclosed_clauses,
        detect_missing_standard_clauses,
        detect_jurisdiction_conflicts,
        detect_liability_cap_concern,
        ContractVoiceAnalyzer,
    )

    transcript = (
        "Reviewing the MSA with Acme. Limitation of liability cap is $50,000 — below our standard. "
        "Indemnification is one-sided. Governing law is New York but the dispute resolution clause "
        "names Delaware as exclusive venue — that's a conflict. There's no force majeure clause. "
        "Data protection clause is ambiguous on cross-border transfers. "
        "Recommend not signing without revisions to LoL and indemnification."
    )

    v_clauses = detect_voice_clauses(transcript)
    assert "limitation_of_liability" in v_clauses
    assert "indemnification" in v_clauses
    assert "governing_law" in v_clauses
    assert "dispute_resolution" in v_clauses
    assert "data_protection" in v_clauses
    assert "force_majeure" in v_clauses

    ambig = detect_ambiguity_calls(transcript)
    assert ambig and "ambiguous" in ambig[0].lower()

    amounts = extract_voice_amounts(transcript)
    assert 50000.0 in amounts

    decision = detect_decision(transcript)
    # "Recommend not signing without revisions" matches request_revisions pattern
    assert decision == "request_revisions"

    # Extracted clauses missing LoL, indemnification, force_majeure → all undisclosed
    extracted = [
        {"clause_type": "governing_law", "clause_text": "NY law applies."},
        {"clause_type": "termination", "clause_text": "30 days notice."},
    ]
    undisclosed = detect_undisclosed_clauses(v_clauses, extracted)
    types = {u["voice_clause_type"] for u in undisclosed}
    assert "limitation_of_liability" in types
    assert "indemnification" in types

    # MSA needs LoL + indemnification + confidentiality + termination + governing_law +
    # dispute_resolution + force_majeure + payment_terms — only 2 are extracted → 6 missing.
    missing = detect_missing_standard_clauses(extracted, "msa")
    assert len(missing) >= 5

    jurisdiction = detect_jurisdiction_conflicts(v_clauses, transcript)
    assert jurisdiction is not None
    assert "New York" in jurisdiction["states_mentioned"] or "Delaware" in jurisdiction["states_mentioned"]

    liability = detect_liability_cap_concern(v_clauses, amounts, standard_floor_usd=250000.0)
    assert liability is not None and 50000.0 in liability["voice_amounts"]

    analyzer = ContractVoiceAnalyzer()
    result = await analyzer.analyze(
        transcript,
        contract={"id": "c1", "title": "Acme MSA", "contract_type": "msa", "status": "uploaded"},
        extracted_clauses=extracted,
        jurisdiction_rules=[],
    )
    severities = {tp["severity"] for tp in result["talking_points"]}
    assert "critical" in severities or "high" in severities


async def test_clean_contract_returns_summary():
    from app.services.contract_voice_analyzer import ContractVoiceAnalyzer
    analyzer = ContractVoiceAnalyzer()
    result = await analyzer.analyze(
        "Standard NDA reviewed. All clauses in order. Clear to execute.",
        contract={"id": "c1", "title": "NDA", "contract_type": "nda", "status": "ocr_complete"},
        extracted_clauses=[
            {"clause_type": "confidentiality", "clause_text": "x"},
            {"clause_type": "termination", "clause_text": "x"},
            {"clause_type": "governing_law", "clause_text": "x"},
        ],
        jurisdiction_rules=[],
    )
    assert result["decision"] == "sign_as_is"
    topics = {tp["topic"] for tp in result["talking_points"]}
    assert "decision_sign_as_is" in topics


async def test_empty_returns_no_transcript():
    from app.services.contract_voice_analyzer import ContractVoiceAnalyzer
    analyzer = ContractVoiceAnalyzer()
    result = await analyzer.analyze("", {}, [], [])
    assert result["mode"] == "no_transcript"


# ---- endpoint tests --------------------------------------------------------


async def _seed_contract(db_session, test_user, *, contract_type="msa"):
    from app.models import Contract, ContractClause
    from app.models.contract import ContractStatus, ContractType
    from app.models.clause import ClauseType

    payload = b"%PDF-1.4 fake-contract"
    contract = Contract(
        org_id=test_user.org_id,
        title=f"Test Contract {uuid.uuid4().hex[:5]}",
        vendor_name="Acme Corp",
        contract_type=ContractType(contract_type),
        status=ContractStatus.OCR_COMPLETE,
        blob_url="https://blob.test/contract.pdf",
        file_size_bytes=len(payload),
        sha256_hash=hashlib.sha256(payload).hexdigest(),
        uploaded_by=test_user.id,
    )
    db_session.add(contract)
    await db_session.flush()

    db_session.add(ContractClause(
        contract_id=contract.id, clause_type=ClauseType.GOVERNING_LAW,
        clause_text="This Agreement shall be governed by the laws of New York.",
        page_number=1,
    ))
    db_session.add(ContractClause(
        contract_id=contract.id, clause_type=ClauseType.TERMINATION,
        clause_text="Either party may terminate upon thirty (30) days written notice.",
        page_number=4,
    ))
    await db_session.commit()
    await db_session.refresh(contract)
    return contract


async def test_phase_a_upload_voice_contract_review(client, db_session, test_user):
    contract = await _seed_contract(db_session, test_user)
    res = await client.post(
        f"/api/v1/contracts/{contract.id}/voice-review",
        files={"file": ("review.wav", b"\x00fake", "audio/wav")},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["contract_id"] == str(contract.id)
    assert "limitation of liability" in body["transcript"].lower()


async def test_phase_a_rejects_bad_extension(client, db_session, test_user):
    contract = await _seed_contract(db_session, test_user)
    res = await client.post(
        f"/api/v1/contracts/{contract.id}/voice-review",
        files={"file": ("note.txt", b"hi", "text/plain")},
    )
    assert res.status_code == 415


async def test_phase_a_unknown_contract_404(client):
    res = await client.post(
        "/api/v1/contracts/00000000-0000-0000-0000-000000000000/voice-review",
        files={"file": ("review.wav", b"\x00fake", "audio/wav")},
    )
    assert res.status_code == 404


async def test_voice_contract_audit_endpoint(client, db_session, test_user):
    contract = await _seed_contract(db_session, test_user, contract_type="msa")
    up = await client.post(
        f"/api/v1/contracts/{contract.id}/voice-review",
        files={"file": ("review.wav", b"\x00fake", "audio/wav")},
    )
    assert up.status_code == 201
    res = await client.post(f"/api/v1/contracts/{contract.id}/voice-audit")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["mode"] == "deterministic"
    # MSA contract with only 2 extracted clauses → missing standard clauses
    assert body["missing_standard_clauses"]
    # Voice references New York + Delaware → jurisdiction conflict
    assert body["jurisdiction_conflict"] is not None
    # Voice $50K LoL below floor → liability cap concern
    assert body["liability_cap_concern"] is not None
    # Mock says "recommend not signing without revisions"
    assert body["decision"] == "request_revisions"


async def test_contract_review_brief_pdf_renders(client, db_session, test_user):
    contract = await _seed_contract(db_session, test_user)
    up = await client.post(
        f"/api/v1/contracts/{contract.id}/voice-review",
        files={"file": ("review.wav", b"\x00fake", "audio/wav")},
    )
    assert up.status_code == 201
    pdf = await client.get(f"/api/v1/contracts/{contract.id}/review-brief.pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content[:4] == b"%PDF"
    assert "clauseguard-brief-" in pdf.headers.get("content-disposition", "")
    assert pdf.headers.get("x-clauseguard-mode") == "deterministic"


async def test_voice_audit_unknown_contract_404(client):
    res = await client.post(
        "/api/v1/contracts/00000000-0000-0000-0000-000000000000/voice-audit",
    )
    assert res.status_code == 404
