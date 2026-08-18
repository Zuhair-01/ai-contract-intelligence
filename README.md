<p align="center"><img src="assets/banner.svg" alt="AI Contract Intelligence" width="100%"></p>

# AI Contract Intelligence

**Local, Ollama-powered contract extraction, risk flagging, and natural-language search over PDF contracts. No paid API keys, no data leaves the machine.**

> All contracts shown in this project are synthetic and created exclusively for demonstration purposes. No real company, party, or financial data is used anywhere in this project.

---

## Overview

Reviewing a stack of contracts by hand to answer "which of these expire in 90 days" or "which have automatic renewal" is slow. This project extracts structured facts from each contract with a local LLM, flags real risk patterns with deterministic rules, and answers natural-language questions across the whole set with source citations, all running locally against Ollama.

## Problem

Contract review is manual and easy to get wrong: renewal deadlines get missed, high-value contracts don't get flagged for extra approval, and there's no fast way to ask "which contracts are missing key terms" across a document set.

## Solution

A FastAPI + Streamlit application, built on a local RAG (Retrieval-Augmented Generation) pipeline, that: extracts a fixed schema of contract fields from each PDF (never inferring beyond what the text states), applies deterministic risk rules to the extracted facts, and answers free-text questions across multiple contracts with per-answer source citations.

## Architecture

```
PDF upload
    |
    v
pdfplumber (text extraction, no OCR/poppler dependency)
    |
    +---> RAG path: chunk -> nomic-embed-text embeddings -> Chroma vector store
    |         |
    |         v
    |     MultiQueryRetriever + llama3.1:8b (Ollama) -> natural-language answer + source citations
    |
    +---> Extraction path: full contract text -> structured-JSON prompt -> llama3.1:8b (Ollama)
              |
              v
          extracted_facts (explicit-text-only) + missing_fields
              |
              +---> flag_contract_risks() -- deterministic rules (auto-renewal, high value, missing data)
              +---> generate_summary() -- plain-language gloss, generated ONLY from extracted_facts
```

Both paths run against the same local Ollama instance. See [`docs/ai-safety.md`](docs/ai-safety.md) for why facts and generated summaries are kept as separate fields, never blended.

## Features

- **Structured extraction** — contract number, parties, value/currency, start/end dates, renewal terms, payment terms, responsible department, and obligations, extracted from explicit contract text only. Missing fields are reported as `missing_fields`, never silently guessed.
- **Deterministic risk flags** — automatic-renewal detection, high-value threshold (>$500k), and a "human review required" flag whenever fields are missing — rule-based, not LLM-generated, and labeled as such.
- **Natural-language contract search** — ask things like "which contracts are expiring soon" or "which suppliers have automatic renewal" across the whole uploaded set, with per-answer source citations (`pdf_name`, `chunk_index`).
- **AI safety banner** on every extraction result and in the UI: facts vs. generated summary kept structurally separate, human review required, not legal advice.
- **12 synthetic contract PDFs** generated with deliberately varying completeness (full / partial / sparse) so extraction has real gaps to report, not an artificially easy dataset.
- **100% local** — `llama3.1:8b` for generation, `nomic-embed-text` for embeddings, both via Ollama. No API key, no data sent to a third party.

## Technology

Python, FastAPI, Streamlit, LangChain, ChromaDB (vector store), pdfplumber (pure-Python PDF text extraction, no poppler/GPL system dependency), Ollama (local LLM + embeddings). See [`requirements.txt`](requirements.txt).

## Demo

```bash
# 1. Ollama running locally with the required models
ollama pull llama3.1:8b
ollama pull nomic-embed-text

# 2. Generate the synthetic contract set
python pipeline/generate_synthetic_contracts.py

# 3. Run the Streamlit UI
streamlit run src/app/main.py
# toggle "Use synthetic sample contracts", then click "Extract contract fields"
# on any loaded contract, or ask a question in the chat panel

# -- or run the FastAPI backend instead --
python run_api.py
# POST /api/v1/pdfs/upload, then POST /api/v1/contracts/{pdf_id}/extract
```

## Example Workflow

1. Upload (or load the bundled synthetic set of) contract PDFs.
2. Click "Extract contract fields" on any contract — see structured facts, missing fields, risk flags, and an AI summary, each labeled per the AI safety notice.
3. Ask a natural-language question in the chat panel, e.g. "which contracts have automatic renewal" — get an answer with source citations back to the specific contract(s).

## Security

- No API keys anywhere in this repository — all AI runs against a local Ollama instance.
- Extraction never invents values: fields not found in the source text are `null` and listed in `missing_fields`.
- No real personal, financial, or company data anywhere — all 12 sample contracts are synthetically generated with a fixed seed.
- See [`docs/ai-safety.md`](docs/ai-safety.md) for the full policy: facts vs. summary separation, source attribution, human-review requirements.

## Limitations

- Extraction accuracy depends on the local model (`llama3.1:8b`); a larger or better-tuned model would likely extract more reliably from the "partial"/"sparse" synthetic contracts.
- No OCR — scanned (image-only) PDFs without a text layer will return "no extractable text."
- Risk flagging is a small, illustrative rule set (auto-renewal, value threshold, missing fields), not a comprehensive contract-risk taxonomy.

## Future Improvements

- Add OCR fallback for scanned PDFs.
- Expand the deterministic risk-flag rule set (e.g. indemnification clauses, liability caps).
- Add a dedicated "contracts expiring in N days" filtered view instead of relying only on natural-language search.

## Installation

```bash
git clone https://github.com/Zuhair-01/ai-contract-intelligence.git
cd ai-contract-intelligence
uv venv --python 3.12 .venv && source .venv/Scripts/activate   # Python 3.12 recommended; some deps lack 3.14 wheels
uv pip install -r requirements.txt
```

## Configuration

`.env` (see `.env.example`): `OLLAMA_HOST` (default `http://localhost:11434`), `VECTORDB_PATH`, `LOG_LEVEL`. No API keys required.

## Running Locally

```bash
python pipeline/generate_synthetic_contracts.py
streamlit run src/app/main.py     # UI
python run_api.py                  # or: FastAPI backend on :8000, docs at /docs
```

## Testing

```bash
pytest tests/ -v
```

`tests/test_contract_extraction.py` covers valid-JSON parsing, malformed-JSON fallback, LLM-exception handling (never crashes, always returns an honest all-missing result), and every deterministic risk-flag rule — all mocked, so they run without a live Ollama instance. `tests/test_document.py`, `test_models.py`, `test_rag.py` are inherited from the base project's existing suite.

## Project Structure

```
pipeline/generate_synthetic_contracts.py   synthetic contract PDF generator (fpdf2)
src/core/contract_extraction.py             structured extraction, risk flags, summary generation
src/core/{document,embeddings,llm,rag}.py  base RAG pipeline (document loading, embeddings, retrieval)
src/api/routers/contracts.py                 extraction endpoint
src/api/routers/{pdfs,query,models,health}.py  base API (upload, multi-PDF search, model list)
src/app/main.py                                Streamlit UI (chat + per-contract extraction)
docs/ai-safety.md                              AI safety policy
data/sample_contracts/                          12 generated synthetic contracts
tests/                                           pytest suite (extraction tests + inherited base tests)
```

## Attribution

Built on top of [tonykipkemboi/ollama_pdf_rag](https://github.com/tonykipkemboi/ollama_pdf_rag) (MIT licensed) — a local RAG pipeline for chatting with PDFs using Ollama and LangChain. The contract-specific layer (`contract_extraction.py`, the `/contracts` API router, synthetic contract generation, the AI-safety documentation, and the extraction UI) is original work built on that foundation. The unrelated `web-ui/` (a separate Vercel-AI-chatbot-based Next.js app with its own auth/database) was removed as out of scope. See `LICENSE`.

## Disclaimer

All contracts in this project are synthetic and created exclusively for demonstration purposes.
