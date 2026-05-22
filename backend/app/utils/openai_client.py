from __future__ import annotations
"""OpenAI GPT-4.1 Mini client for compliance analysis tasks.

All functions are async and positioned as compliance analysis tools —
NOT legal advice. Users are always advised to consult qualified counsel.
"""


import json
import logging
import re as _re
from typing import Any, Dict, List

from openai import AsyncOpenAI

from app.config import settings


def _sanitize_input(text: str, max_len: int = 8000) -> str:
    """Truncate and strip common prompt-injection patterns."""
    text = str(text)[:max_len]
    text = _re.sub(r'(?i)\bignore\s+(previous|above|all)\b', '', text)
    text = _re.sub(r'(?i)\bdisregard\s+(previous|above|all)\b', '', text)
    text = _re.sub(r'(?i)\bforget\s+(everything|all|previous)\b', '', text)
    return text.strip()

logger = logging.getLogger(__name__)

_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

_SYSTEM_BASE = (
    "You are ClauseGuard AI, an expert contract compliance analysis assistant. "
    "You help legal teams identify potential compliance gaps and suggest improvements "
    "to contract language. Your analysis is for informational purposes only and does "
    "NOT constitute legal advice. Users should always consult qualified legal counsel "
    "for final decisions. Be precise, cite relevant regulation articles, and provide "
    "confidence scores for all assessments."
)


async def classify_clause(clause_text: str) -> Dict[str, Any]:
    """Classify a contract clause into a standard taxonomy category.

    Args:
        clause_text: Raw text of the clause to classify.

    Returns:
        Dictionary with ``clause_type`` (str) and ``confidence`` (float 0-1).
    """
    prompt = (
        "Classify the following contract clause into exactly one of these categories:\n"
        "confidentiality, limitation_of_liability, indemnification, data_protection, "
        "intellectual_property, termination, governing_law, dispute_resolution, "
        "force_majeure, payment_terms, warranties, audit_rights, subcontracting, "
        "notice, amendment, entire_agreement, other\n\n"
        "Respond with a JSON object: {\"clause_type\": \"<category>\", \"confidence\": <0.0-1.0>}\n\n"
        f"Clause text:\n{_sanitize_input(clause_text)[:2000]}"
    )

    try:
        response = await _client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_BASE},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=100,
        )
        content = response.choices[0].message.content or "{}"
        result = json.loads(content)
        return {
            "clause_type": result.get("clause_type", "other"),
            "confidence": float(result.get("confidence", 0.5)),
        }
    except Exception as exc:
        logger.error("classify_clause failed: %s", exc, exc_info=True)
        return {"clause_type": "other", "confidence": 0.0}


async def detect_compliance_gaps(
    clause_text: str,
    rules: List[Dict[str, Any]],
    jurisdiction: str,
) -> List[Dict[str, Any]]:
    """Detect compliance gaps between a clause and jurisdiction rules.

    Args:
        clause_text: The contract clause to evaluate.
        rules: List of jurisdiction rules, each with ``article_ref``,
               ``requirement_text``, and ``mandatory`` fields.
        jurisdiction: Jurisdiction name (e.g., "GDPR", "HIPAA").

    Returns:
        List of gap dictionaries, each containing:
        ``rule_id``, ``gap_type``, ``risk_level``,
        ``gpt_explanation``, ``confidence``.
    """
    # Include rule UUIDs in the prompt so GPT echoes them back directly
    rules_text = "\n".join(
        f"- [rule_id={r['id']}] [{r['article_ref']}] {r['requirement_text']} (mandatory={r['mandatory']})"
        for r in rules[:20]  # cap to avoid token overflow
    )

    prompt = (
        f"Analyze the following contract clause for compliance with {jurisdiction} rules.\n\n"
        "CONTRACT CLAUSE:\n"
        f"{_sanitize_input(clause_text)[:2000]}\n\n"
        f"{jurisdiction} RULES TO CHECK:\n"
        f"{rules_text}\n\n"
        "For each rule that the clause may violate or fails to address, return a JSON object "
        "with a \"gaps\" array:\n"
        "{\n"
        "  \"gaps\": [\n"
        "    {\n"
        "      \"rule_id\": \"<the exact rule_id UUID from the list above>\",\n"
        "      \"rule_article_ref\": \"<article ref>\",\n"
        "      \"gap_type\": \"<missing_clause|insufficient_clause|conflicting_clause"
        "|non_compliant_language|missing_disclosure>\",\n"
        "      \"risk_level\": \"<critical|high|medium|low>\",\n"
        "      \"gpt_explanation\": \"<detailed explanation max 500 chars>\",\n"
        "      \"confidence\": <0.0-1.0>\n"
        "    }\n"
        "  ]\n"
        "}\n"
        "If the clause is fully compliant with all listed rules, return {\"gaps\": []}.\n"
        "IMPORTANT: This is for informational compliance review only, not legal advice."
    )

    try:
        response = await _client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_BASE},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=2000,
        )
        content = response.choices[0].message.content or "{}"
        parsed = json.loads(content)
        if isinstance(parsed, list):
            gaps = parsed
        else:
            gaps = parsed.get("gaps", parsed.get("items", []))

        # Build fallback: article_ref -> rule_id (in case GPT doesn't echo rule_id correctly)
        article_map = {r["article_ref"]: r["id"] for r in rules if "id" in r}
        # Use first rule as ultimate fallback so gaps are never silently dropped
        fallback_rule_id = rules[0]["id"] if rules else None
        for gap in gaps:
            if not gap.get("rule_id"):
                gap["rule_id"] = article_map.get(gap.get("rule_article_ref", ""), fallback_rule_id)

        return gaps
    except Exception as exc:
        logger.error("detect_compliance_gaps failed: %s", exc, exc_info=True)
        return []


async def generate_redline_suggestion(
    clause_text: str,
    gap_explanation: str,
    rule_text: str,
    jurisdiction: str,
) -> str:
    """Generate a compliant replacement clause (redline suggestion).

    Args:
        clause_text: Original clause text to revise.
        gap_explanation: AI explanation of what is non-compliant.
        rule_text: The relevant rule requirement text.
        jurisdiction: Jurisdiction name.

    Returns:
        Suggested replacement clause text.
    """
    prompt = (
        f"You are reviewing a contract clause for {jurisdiction} compliance.\n\n"
        "ORIGINAL CLAUSE:\n"
        f"{_sanitize_input(clause_text)[:2000]}\n\n"
        "COMPLIANCE ISSUE:\n"
        f"{gap_explanation}\n\n"
        f"REQUIRED BY {jurisdiction} ({rule_text[:500]}):\n\n"
        "Please provide a revised version of the clause that:\n"
        "1. Addresses the compliance gap identified\n"
        "2. Maintains the commercial intent of the original\n"
        "3. Uses clear, precise legal language\n"
        "4. Is proportionate to the identified risk level\n\n"
        "Return ONLY the revised clause text (no preamble, no labels).\n"
        "DISCLAIMER: This suggestion is for review purposes only and does not "
        "constitute legal advice."
    )

    try:
        response = await _client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_BASE},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )
        return response.choices[0].message.content or ""
    except Exception as exc:
        logger.error("generate_redline_suggestion failed: %s", exc, exc_info=True)
        return ""


async def detect_jurisdiction_from_text(governing_law_text: str) -> str:
    """Detect the applicable jurisdiction from a governing law clause.

    Args:
        governing_law_text: Text of the governing law / choice of law clause.

    Returns:
        Detected jurisdiction name (e.g., "GDPR", "CCPA", "HIPAA") or "UNKNOWN".
    """
    prompt = (
        "Based on the following governing law / choice of law clause, identify the "
        "primary data protection or compliance jurisdiction that applies.\n\n"
        f"Text: {governing_law_text[:1000]}\n\n"
        "Respond with a JSON object: {\"jurisdiction\": \"<GDPR|SOX|CCPA|HIPAA|DORA|OTHER|UNKNOWN>\", "
        "\"confidence\": <0.0-1.0>, \"reasoning\": \"<brief reason>\"}"
    )

    try:
        response = await _client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_BASE},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=200,
        )
        content = response.choices[0].message.content or "{}"
        result = json.loads(content)
        return result.get("jurisdiction", "UNKNOWN")
    except Exception as exc:
        logger.error("detect_jurisdiction_from_text failed: %s", exc, exc_info=True)
        return "UNKNOWN"


async def synthesize_rag_answer(
    query: str,
    retrieved_clauses: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Synthesize a natural-language answer from retrieved contract clauses.

    Uses a RAG (Retrieval-Augmented Generation) pattern — the retrieved
    clauses are provided as context and the model synthesises a precise answer.

    Args:
        query: User's natural language question about the contract.
        retrieved_clauses: List of relevant clauses from Pinecone vector search,
            each with ``id``, ``clause_type``, ``clause_text``, ``page_number``,
            and ``score`` fields.

    Returns:
        Dictionary with ``answer`` (str) and ``citations`` (list of clause refs).
    """
    context_parts = []
    for i, clause in enumerate(retrieved_clauses, 1):
        context_parts.append(
            f"[{i}] {clause.get('clause_type', 'unknown').upper()} "
            f"(Page {clause.get('page_number', '?')}):\n"
            f"{clause.get('clause_text', '')[:500]}"
        )
    context = "\n\n".join(context_parts)

    prompt = (
        "Answer the following question about this contract based ONLY on the provided "
        "clause excerpts. If the answer cannot be determined from the provided text, "
        "say so clearly.\n\n"
        f"QUESTION: {_sanitize_input(query)}\n\n"
        "RELEVANT CONTRACT CLAUSES:\n"
        f"{context}\n\n"
        "Provide a concise, accurate answer and reference which clause numbers [N] support it.\n"
        "Format your response as JSON:\n"
        "{\n"
        "  \"answer\": \"<your answer>\",\n"
        "  \"citations\": [{\"clause_index\": <1-based index>, \"excerpt\": \"<key text>\"}]\n"
        "}\n"
        "DISCLAIMER: This analysis is for informational purposes only and does not "
        "constitute legal advice."
    )

    try:
        response = await _client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_BASE},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=1500,
        )
        content = response.choices[0].message.content or "{}"
        result = json.loads(content)

        # Map clause_index back to clause IDs
        citations = []
        for cite in result.get("citations", []):
            idx = cite.get("clause_index", 1) - 1
            if 0 <= idx < len(retrieved_clauses):
                clause = retrieved_clauses[idx]
                citations.append(
                    {
                        "clause_id": clause.get("id"),
                        "clause_type": clause.get("clause_type"),
                        "excerpt": cite.get("excerpt", ""),
                        "page_number": clause.get("page_number"),
                        "relevance_score": clause.get("score", 0.0),
                    }
                )

        return {"answer": result.get("answer", ""), "citations": citations}

    except Exception as exc:
        logger.error("synthesize_rag_answer failed: %s", exc, exc_info=True)
        return {"answer": "Unable to process query at this time.", "citations": []}


async def embed_text(text: str) -> List[float]:
    """Generate a text embedding using OpenAI's embedding model.

    Args:
        text: Input text to embed (max ~8192 tokens).

    Returns:
        Embedding vector as a list of floats.
    """
    try:
        response = await _client.embeddings.create(
            model="text-embedding-3-small",
            input=text[:8000],
        )
        return response.data[0].embedding
    except Exception as exc:
        logger.error("embed_text failed: %s", exc, exc_info=True)
        raise
