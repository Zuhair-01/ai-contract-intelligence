"""Structured contract field extraction over the local LLM.

This module distinguishes clearly between two categories of output the AI
safety banner (see docs/ai-safety.md) requires callers to keep separate:
  - EXTRACTED FACTS: fields pulled from explicit text in the contract, with
    the source page attached where the document loader provides it.
  - GENERATED SUMMARY: a plain-language gloss of the extracted facts. Never
    presented as legal certainty; always paired with a human-review notice.
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional

from .llm import LLMManager

logger = logging.getLogger(__name__)

EXTRACTION_PROMPT = """You are a contract data extraction assistant. Extract ONLY information that is explicitly stated in the contract text below. Do not infer, guess, or fill in missing information.

If a field is not present in the text, use null for that field. Never invent a value.

Return ONLY valid JSON matching this exact schema, no other text:
{{
  "contract_number": string or null,
  "parties": {{"company": string or null, "supplier": string or null}},
  "contract_value": {{"amount": number or null, "currency": string or null}},
  "start_date": string or null,
  "end_date": string or null,
  "renewal_terms": string or null,
  "payment_terms": string or null,
  "responsible_department": string or null,
  "obligations": [string, ...],
  "missing_fields": [string, ...]
}}

"missing_fields" must list every schema field above that you could not find explicit text for.

Contract text:
{contract_text}

JSON:"""

SUMMARY_PROMPT = """Based ONLY on the following extracted contract facts (already verified against the source document), write a 2-3 sentence plain-language summary for a business reader. Do not add any facts not present in the data. Do not state legal conclusions.

Extracted facts:
{facts_json}

Summary:"""

REQUIRED_FIELDS = [
    "contract_number", "parties", "contract_value", "start_date", "end_date",
    "renewal_terms", "payment_terms", "responsible_department", "obligations"
]


class ContractExtractor:
    """Extracts structured fields from contract text using a local LLM."""

    def __init__(self, llm_manager: LLMManager):
        self.llm_manager = llm_manager

    def extract_fields(self, contract_text: str, source_pdf_name: str) -> Dict[str, Any]:
        """Extract structured facts from raw contract text.

        Returns a dict with `facts` (the extracted schema), `missing_fields`,
        and `source` metadata. Never raises on a malformed model response —
        falls back to an all-null/all-missing result so the caller can show
        an honest "extraction failed, human review required" state instead
        of crashing.
        """
        prompt = EXTRACTION_PROMPT.format(contract_text=contract_text[:12000])
        try:
            raw = self.llm_manager.llm.invoke(prompt)
            raw_text = raw.content if hasattr(raw, "content") else str(raw)
            facts = self._parse_json_response(raw_text)
        except Exception as e:
            logger.error(f"Contract extraction failed for {source_pdf_name}: {e}")
            facts = self._empty_result()

        facts["_source_pdf"] = source_pdf_name
        facts["_extraction_method"] = "local-llm-extracted"
        if "missing_fields" not in facts or not isinstance(facts["missing_fields"], list):
            facts["missing_fields"] = self._infer_missing(facts)
        return facts

    def generate_summary(self, facts: Dict[str, Any]) -> str:
        """Generate a plain-language summary strictly from already-extracted facts."""
        safe_facts = {k: v for k, v in facts.items() if not k.startswith("_")}
        prompt = SUMMARY_PROMPT.format(facts_json=json.dumps(safe_facts, indent=2))
        try:
            raw = self.llm_manager.llm.invoke(prompt)
            return raw.content if hasattr(raw, "content") else str(raw)
        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            return "Summary generation failed. Review the extracted facts directly."

    def _parse_json_response(self, raw_text: str) -> Dict[str, Any]:
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if not match:
            logger.warning("No JSON object found in model response, returning empty result")
            return self._empty_result()
        try:
            parsed = json.loads(match.group(0))
            for field in REQUIRED_FIELDS:
                parsed.setdefault(field, None)
            return parsed
        except json.JSONDecodeError as e:
            logger.warning(f"Model returned malformed JSON: {e}")
            return self._empty_result()

    def _empty_result(self) -> Dict[str, Any]:
        result = {field: None for field in REQUIRED_FIELDS}
        result["obligations"] = []
        result["missing_fields"] = REQUIRED_FIELDS.copy()
        return result

    def _infer_missing(self, facts: Dict[str, Any]) -> List[str]:
        return [f for f in REQUIRED_FIELDS if not facts.get(f)]


def flag_contract_risks(facts: Dict[str, Any]) -> List[str]:
    """Deterministic (non-LLM) risk flags from extracted facts only.

    Kept separate from the LLM summary intentionally: these are rule-based
    checks on fields the extractor already found, not model-generated
    judgments, so they carry a different confidence level.
    """
    flags = []
    renewal_text = str(facts.get("renewal_terms") or "").lower()
    if re.search(r"automatic(ally)?\s+renew", renewal_text):
        flags.append("Automatic renewal clause detected - verify opt-out deadline.")
    value = (facts.get("contract_value") or {}).get("amount")
    if isinstance(value, (int, float)) and value > 500_000:
        flags.append(f"High-value contract ({value:,.0f}) - may require additional approval.")
    if facts.get("missing_fields"):
        flags.append(
            f"{len(facts['missing_fields'])} field(s) could not be extracted from the "
            f"document text: {', '.join(facts['missing_fields'])}. Human review required."
        )
    return flags
