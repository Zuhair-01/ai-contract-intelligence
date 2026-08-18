"""Tests for structured contract extraction. LLM calls are mocked so these
run without a live Ollama instance."""
import pytest
from unittest.mock import Mock

from src.core.contract_extraction import ContractExtractor, flag_contract_risks


class FakeLLMResponse:
    def __init__(self, content: str):
        self.content = content


@pytest.fixture
def mock_llm_manager():
    manager = Mock()
    manager.llm = Mock()
    return manager


def test_extract_fields_parses_valid_json(mock_llm_manager):
    mock_llm_manager.llm.invoke.return_value = FakeLLMResponse('''
    {
      "contract_number": "NL-2024-1000",
      "parties": {"company": "Northline Holdings Inc.", "supplier": "Prime Facilities Management"},
      "contract_value": {"amount": 250000, "currency": "USD"},
      "start_date": "2024-03-01",
      "end_date": "2027-03-01",
      "renewal_terms": "Automatically renews for successive one-year terms",
      "payment_terms": "Net 30 from invoice date",
      "responsible_department": "Procurement",
      "obligations": ["Maintain 99.5% uptime"],
      "missing_fields": []
    }
    ''')
    extractor = ContractExtractor(mock_llm_manager)
    facts = extractor.extract_fields("some contract text", source_pdf_name="test.pdf")

    assert facts["contract_number"] == "NL-2024-1000"
    assert facts["contract_value"]["amount"] == 250000
    assert facts["missing_fields"] == []
    assert facts["_source_pdf"] == "test.pdf"


def test_extract_fields_falls_back_on_malformed_json(mock_llm_manager):
    mock_llm_manager.llm.invoke.return_value = FakeLLMResponse("I cannot process this request.")
    extractor = ContractExtractor(mock_llm_manager)
    facts = extractor.extract_fields("garbled text", source_pdf_name="broken.pdf")

    assert facts["contract_number"] is None
    assert set(facts["missing_fields"]) == {
        "contract_number", "parties", "contract_value", "start_date", "end_date",
        "renewal_terms", "payment_terms", "responsible_department", "obligations"
    }


def test_extract_fields_never_raises_on_llm_exception(mock_llm_manager):
    mock_llm_manager.llm.invoke.side_effect = RuntimeError("model not found")
    extractor = ContractExtractor(mock_llm_manager)
    facts = extractor.extract_fields("text", source_pdf_name="fail.pdf")

    assert facts["contract_number"] is None
    assert facts["missing_fields"]


def test_flag_contract_risks_detects_auto_renewal():
    facts = {"renewal_terms": "Automatically renews unless cancelled", "contract_value": {"amount": 10000},
              "missing_fields": []}
    flags = flag_contract_risks(facts)
    assert any("auto" in f.lower() for f in flags)


def test_flag_contract_risks_detects_high_value():
    facts = {"renewal_terms": None, "contract_value": {"amount": 750000}, "missing_fields": []}
    flags = flag_contract_risks(facts)
    assert any("high-value" in f.lower() for f in flags)


def test_flag_contract_risks_detects_missing_fields():
    facts = {"renewal_terms": None, "contract_value": {}, "missing_fields": ["start_date", "payment_terms"]}
    flags = flag_contract_risks(facts)
    assert any("human review required" in f.lower() for f in flags)


def test_flag_contract_risks_clean_contract_has_no_flags():
    facts = {
        "renewal_terms": "Terminates on expiration, no auto-renewal",
        "contract_value": {"amount": 20000},
        "missing_fields": []
    }
    flags = flag_contract_risks(facts)
    assert flags == []
