"""Phase B — voice attorney review ↔ ContractClause + Jurisdiction rules.

Per the PDF spec for project_02 (ClauseGuard AI):
    "Cross-references attorney voice review against the extracted clause set
     + jurisdiction rules. Flags clauses the voice raises that weren't
     extracted, missing standard clauses, jurisdiction conflicts, ambiguity
     calls, and produces a contract-review brief."
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Set


# Lay-term → ClauseType canonical key map (must match values from app.models.clause.ClauseType)
_CLAUSE_LAY_PATTERNS: Dict[str, List[str]] = {
    "limitation_of_liability": [
        r"\blimitation\s+of\s+liability\b",
        r"\bliability\s+cap\b",
        r"\b(LoL|liability\s+limit)\b",
    ],
    "indemnification": [
        r"\bindemnif\w+\b",
        r"\bhold\s+harmless\b",
    ],
    "confidentiality": [
        r"\bconfidentiality\b",
        r"\bnon[-\s]?disclosure\b",
        r"\bNDA\b",
    ],
    "data_protection": [
        r"\bdata\s+protection\b",
        r"\bGDPR\b",
        r"\bcross[-\s]?border\s+(transfer|data)\b",
        r"\bpersonal\s+data\b",
    ],
    "intellectual_property": [
        r"\bintellectual\s+property\b",
        r"\bIP\s+(rights|ownership)\b",
        r"\bcopyright\s+assignment\b",
    ],
    "termination": [
        r"\btermination\b",
        r"\bnotice\s+to\s+terminate\b",
        r"\btermination\s+for\s+convenience\b",
    ],
    "governing_law": [
        r"\bgoverning\s+law\b",
        r"\bchoice\s+of\s+law\b",
    ],
    "dispute_resolution": [
        r"\b(arbitration|mediation|litigation)\b",
        r"\bdispute\s+resolution\b",
        r"\bvenue\b",
        r"\bjurisdiction\s+clause\b",
    ],
    "force_majeure": [
        r"\bforce\s+majeure\b",
        r"\bact\s+of\s+god\b",
        r"\bexcused\s+performance\b",
    ],
    "payment_terms": [
        r"\bpayment\s+terms\b",
        r"\bnet\s+\d+\b",
        r"\b(invoice|billing)\s+(schedule|terms)\b",
    ],
    "warranties": [
        r"\bwarrant(y|ies)\b",
        r"\b(disclaimer|disclaim)\s+of\s+warrant\w+\b",
    ],
    "audit_rights": [
        r"\baudit\s+rights\b",
        r"\bright\s+to\s+audit\b",
    ],
    "subcontracting": [
        r"\bsubcontract\w+\b",
        r"\bassignment\s+clause\b",
    ],
}

# "Standard" clauses we expect on every contract by contract type (per PDF spec).
_STANDARD_CLAUSES_BY_TYPE: Dict[str, Set[str]] = {
    "nda":          {"confidentiality", "termination", "governing_law"},
    "msa":          {"limitation_of_liability", "indemnification", "confidentiality",
                     "termination", "governing_law", "dispute_resolution", "force_majeure",
                     "payment_terms"},
    "sla":          {"limitation_of_liability", "termination", "warranties", "payment_terms"},
    "dpa":          {"data_protection", "audit_rights", "termination"},
    "employment":   {"confidentiality", "termination", "intellectual_property"},
    "vendor":       {"limitation_of_liability", "indemnification", "warranties",
                     "payment_terms", "governing_law"},
    "partnership":  {"intellectual_property", "termination", "dispute_resolution",
                     "governing_law"},
    "license":      {"intellectual_property", "termination", "warranties", "governing_law"},
    "other":        {"governing_law", "termination"},
}

_AMBIGUITY_PATTERNS = [
    r"\bambig(uous|uity)\b",
    r"\b(unclear|vague|undefined|silent\s+on)\b",
    r"\b(open\s+to\s+interpretation)\b",
]

_AMOUNT_RE = re.compile(
    r"\$\s*(\d{1,3}(?:[,\s]\d{3})*(?:\.\d+)?)\s*(?:(k|m|million|thousand))?",
    re.IGNORECASE,
)

_DECISION_PATTERNS: Dict[str, List[str]] = {
    "do_not_sign": [
        r"\b(do\s+not\s+sign|don'?t\s+sign|reject\s+this\s+contract)\b",
        r"\brecommend\s+(against\s+signing|rejection)\b",
    ],
    "request_revisions": [
        r"\b(request\s+revisions|needs\s+(revisions|changes)|revise\s+before)\b",
        r"\brecommend\s+not\s+signing\s+without\b",
    ],
    "sign_as_is": [
        r"\b(sign\s+as\s+is|approved\s+to\s+sign|clear\s+to\s+execute)\b",
    ],
}


def _find(text: str, patterns: List[str]) -> List[str]:
    if not text:
        return []
    out: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            start = max(0, m.start() - 20)
            end = min(len(text), m.end() + 60)
            span = text[start:end].strip()
            if span and span not in out:
                out.append(span)
    return out[:3]


def detect_voice_clauses(transcript: str) -> Dict[str, List[str]]:
    return {k: ev for k, p in _CLAUSE_LAY_PATTERNS.items() if (ev := _find(transcript, p))}


def detect_ambiguity_calls(transcript: str) -> List[str]:
    return _find(transcript, _AMBIGUITY_PATTERNS)


def _clean_money(raw: str, suffix: Optional[str]) -> Optional[float]:
    try:
        v = float(raw.replace(",", "").replace(" ", ""))
    except ValueError:
        return None
    if suffix:
        s = suffix.lower()
        if s in ("k", "thousand"):
            v *= 1_000
        elif s in ("m", "million"):
            v *= 1_000_000
    return v


def extract_voice_amounts(transcript: str) -> List[float]:
    out: list[float] = []
    if not transcript:
        return out
    for m in _AMOUNT_RE.finditer(transcript):
        v = _clean_money(m.group(1), m.group(2))
        if v is not None and v >= 1000:
            out.append(v)
    return out


def detect_decision(transcript: str) -> str:
    if not transcript:
        return "unspecified"
    for k in ("do_not_sign", "request_revisions", "sign_as_is"):
        if any(re.search(p, transcript, flags=re.IGNORECASE) for p in _DECISION_PATTERNS[k]):
            return k
    return "unspecified"


def detect_undisclosed_clauses(
    voice_clauses: Dict[str, List[str]],
    extracted_clauses: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Voice raises a clause topic that wasn't extracted on the contract."""
    if not voice_clauses:
        return []
    extracted_types = {(c.get("clause_type") or "").lower() for c in extracted_clauses}
    out: list[dict] = []
    for vtype, ev in voice_clauses.items():
        if vtype in extracted_types:
            continue
        out.append({
            "voice_clause_type": vtype,
            "evidence": ev[:2],
            "note": (
                f"Voice raises {vtype.replace('_',' ')!r} clause but no extracted "
                "ContractClause covers it. Re-run extraction + classify."
            ),
        })
    return out


def detect_missing_standard_clauses(
    extracted_clauses: List[Dict[str, Any]],
    contract_type: Optional[str],
) -> List[Dict[str, Any]]:
    if not contract_type:
        return []
    standard = _STANDARD_CLAUSES_BY_TYPE.get(contract_type.lower(), set())
    if not standard:
        return []
    extracted_types = {(c.get("clause_type") or "").lower() for c in extracted_clauses}
    missing = sorted(standard - extracted_types)
    if not missing:
        return []
    return [{
        "missing_clause_type": m,
        "contract_type": contract_type,
        "note": (
            f"Standard {m.replace('_',' ')!r} clause is expected for "
            f"{contract_type.upper()} contracts but was not extracted. "
            "Either the clause is absent (red flag) or extraction missed it."
        ),
    } for m in missing]


def detect_jurisdiction_conflicts(
    voice_clauses: Dict[str, List[str]], transcript: str,
) -> Optional[Dict[str, Any]]:
    """Voice mentions both governing_law and dispute_resolution + words like 'conflict' or
    multiple US states — likely conflicting venue clauses."""
    if "governing_law" not in voice_clauses and "dispute_resolution" not in voice_clauses:
        return None
    if not transcript:
        return None
    has_conflict = bool(re.search(r"\b(conflict|inconsistent|contradict)\b", transcript, flags=re.IGNORECASE))
    # Detect two distinct US-state mentions
    states = re.findall(
        r"\b(California|New York|Texas|Florida|Delaware|Massachusetts|Illinois|Washington|Oregon|Nevada|Virginia|"
        r"North Carolina|South Carolina|Pennsylvania|New Jersey|Connecticut|Maryland|Colorado|Arizona|Georgia)\b",
        transcript,
    )
    distinct_states = sorted(set(s.title() for s in states))
    if has_conflict or len(distinct_states) >= 2:
        return {
            "type": "jurisdiction_conflict",
            "states_mentioned": distinct_states,
            "severity": "high",
            "note": (
                f"Voice flags conflicting venue/governing-law clauses (states: {distinct_states or 'unspecified'}). "
                "Resolve before signing — competing jurisdictions invalidate enforcement strategy."
            ),
        }
    return None


def detect_liability_cap_concern(
    voice_clauses: Dict[str, List[str]], voice_amounts: List[float],
    standard_floor_usd: float = 250_000.0,
) -> Optional[Dict[str, Any]]:
    """Voice mentions LoL clause + a dollar amount below the typical floor."""
    if "limitation_of_liability" not in voice_clauses or not voice_amounts:
        return None
    low_caps = [a for a in voice_amounts if a < standard_floor_usd]
    if not low_caps:
        return None
    return {
        "type": "liability_cap_below_floor",
        "voice_amounts": low_caps,
        "standard_floor_usd": standard_floor_usd,
        "severity": "high",
        "note": (
            f"Voice cites a Limitation-of-Liability cap of ${low_caps[0]:,.0f} which is below "
            f"the firm's standard ${standard_floor_usd:,.0f} floor. Negotiate before signing."
        ),
    }


class ContractVoiceAnalyzer:
    def __init__(self) -> None:
        self.mock_mode = (
            os.environ.get("MOCK_FRAUD_GPT", "").lower() in {"1", "true", "yes"}
            or not os.environ.get("OPENAI_API_KEY")
        )

    async def analyze(
        self,
        transcript: str,
        contract: Dict[str, Any],
        extracted_clauses: List[Dict[str, Any]],
        jurisdiction_rules: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if not (transcript or "").strip():
            return {
                "mode": "no_transcript",
                "voice_clauses": {},
                "voice_amounts": [],
                "ambiguity_calls": [],
                "undisclosed_clauses": [],
                "missing_standard_clauses": [],
                "jurisdiction_conflict": None,
                "liability_cap_concern": None,
                "decision": "unspecified",
                "talking_points": [],
            }

        v_clauses = detect_voice_clauses(transcript)
        v_amounts = extract_voice_amounts(transcript)
        ambig = detect_ambiguity_calls(transcript)
        undisclosed = detect_undisclosed_clauses(v_clauses, extracted_clauses or [])
        missing = detect_missing_standard_clauses(extracted_clauses or [], contract.get("contract_type"))
        jurisdiction = detect_jurisdiction_conflicts(v_clauses, transcript)
        liability = detect_liability_cap_concern(v_clauses, v_amounts)
        decision = detect_decision(transcript)

        talking_points: list[dict] = []
        if liability:
            talking_points.append({
                "topic": "liability_cap",
                "severity": liability.get("severity", "high"),
                "point": liability["note"],
            })
        if jurisdiction:
            talking_points.append({
                "topic": "jurisdiction_conflict",
                "severity": jurisdiction.get("severity", "high"),
                "point": jurisdiction["note"],
            })
        if missing:
            talking_points.append({
                "topic": "missing_standard_clauses",
                "severity": "high",
                "point": (
                    f"{len(missing)} standard clause(s) missing for this contract type: "
                    + ", ".join(m["missing_clause_type"] for m in missing[:5])
                ),
            })
        if undisclosed:
            talking_points.append({
                "topic": "undisclosed_clauses",
                "severity": "medium",
                "point": (
                    f"{len(undisclosed)} clause topic(s) raised in voice but not extracted: "
                    + ", ".join(u["voice_clause_type"] for u in undisclosed[:5])
                    + ". Re-run extraction or classify manually."
                ),
            })
        if ambig:
            talking_points.append({
                "topic": "ambiguity_calls",
                "severity": "medium",
                "point": (
                    f"Attorney flagged {len(ambig)} ambiguity point(s) — request clarifying "
                    "language before executing."
                ),
            })
        if decision == "do_not_sign":
            talking_points.append({
                "topic": "decision_do_not_sign",
                "severity": "critical",
                "point": "Attorney recommended DO NOT SIGN — halt execution + return to negotiation.",
            })
        elif decision == "request_revisions":
            talking_points.append({
                "topic": "decision_request_revisions",
                "severity": "high",
                "point": "Attorney recommended REQUEST REVISIONS — log requested changes + send redline to counterparty.",
            })
        elif decision == "sign_as_is":
            talking_points.append({
                "topic": "decision_sign_as_is",
                "severity": "info",
                "point": "Attorney recommended SIGN AS-IS — proceed to execution.",
            })
        if not talking_points:
            talking_points.append({
                "topic": "summary",
                "severity": "info",
                "point": "Voice review consistent with extracted clauses — no escalation indicated.",
            })

        return {
            "mode": "deterministic",
            "voice_clauses": v_clauses,
            "voice_amounts": v_amounts,
            "ambiguity_calls": ambig,
            "undisclosed_clauses": undisclosed,
            "missing_standard_clauses": missing,
            "jurisdiction_conflict": jurisdiction,
            "liability_cap_concern": liability,
            "decision": decision,
            "talking_points": talking_points,
        }
