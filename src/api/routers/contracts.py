"""Contract-specific extraction endpoints.

Separate from the generic /api/v1/query RAG endpoint: this router returns
structured facts (contract number, parties, value, dates, renewal, payment
terms, obligations) plus rule-based risk flags and an AI-generated summary,
each clearly labeled per the AI safety policy (see docs/ai-safety.md).
"""
import logging
from pathlib import Path

import pdfplumber
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..dependencies import get_db, get_pdf_service
from ..services.pdf_service import PDFService
from ..database import PDFMetadata
from ...core.llm import LLMManager
from ...core.contract_extraction import ContractExtractor, flag_contract_risks

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/contracts", tags=["contracts"])

AI_SAFETY_NOTICE = (
    "AI-generated analysis. Facts are extracted from explicit text in the source "
    "document; the summary is model-generated. Verify against the original document "
    "before making business or legal decisions. This is not legal advice."
)


def _extract_pdf_text(file_path: str) -> str:
    text_parts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n\n".join(text_parts)


@router.post("/{pdf_id}/extract")
def extract_contract(
    pdf_id: str,
    db: Session = Depends(get_db),
    pdf_service: PDFService = Depends(get_pdf_service)
):
    """Extract structured contract fields, risk flags, and an AI summary for one uploaded PDF."""
    pdf_meta: PDFMetadata = pdf_service.get_pdf(pdf_id, db)
    if not pdf_meta:
        raise HTTPException(status_code=404, detail="PDF not found")

    file_path = Path(pdf_meta.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Source PDF file no longer exists on disk")

    try:
        text = _extract_pdf_text(str(file_path))
    except Exception as e:
        logger.error(f"Failed to read PDF text for {pdf_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to read PDF: {e}")

    if not text.strip():
        raise HTTPException(
            status_code=422,
            detail="No extractable text found in this PDF (may be a scanned image without OCR)."
        )

    llm_manager = LLMManager()
    extractor = ContractExtractor(llm_manager)

    facts = extractor.extract_fields(text, source_pdf_name=pdf_meta.name)
    risk_flags = flag_contract_risks(facts)
    summary = extractor.generate_summary(facts)

    return {
        "pdf_id": pdf_id,
        "pdf_name": pdf_meta.name,
        "extracted_facts": {k: v for k, v in facts.items() if not k.startswith("_")},
        "missing_fields": facts.get("missing_fields", []),
        "risk_flags": risk_flags,
        "ai_generated_summary": summary,
        "ai_safety_notice": AI_SAFETY_NOTICE
    }
