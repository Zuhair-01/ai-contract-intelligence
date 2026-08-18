# AI Safety

## Facts vs. generated summary — kept structurally separate

`src/core/contract_extraction.py` returns two distinct outputs, and the API
response (`extracted_facts` / `ai_generated_summary`) keeps them as separate
fields rather than blending them into one block of prose:

- **`extracted_facts`** — pulled from an explicit-text-only extraction prompt
  ("Extract ONLY information that is explicitly stated... never invent a
  value"). Any field not found in the source text is `null`, not guessed,
  and listed in `missing_fields`.
- **`ai_generated_summary`** — a plain-language gloss generated strictly from
  the already-extracted facts, never from the raw document text directly.
  This bounds what the summary can say to what extraction already verified.

## No legal certainty claimed

Every extraction response carries a fixed notice:

> AI-generated analysis. Facts are extracted from explicit text in the source
> document; the summary is model-generated. Verify against the original
> document before making business or legal decisions. This is not legal
> advice.

## Source attribution

The underlying RAG query endpoint (`/api/v1/query`, inherited from the base
project) already returns `sources` with `pdf_name` and `chunk_index` for
every answer — so a natural-language search result points back to which
document (and where in it) the answer came from, not just a bare answer.

## Human review required, explicitly

`missing_fields` and rule-based `risk_flags` (`flag_contract_risks` in
`contract_extraction.py`) are surfaced separately from the LLM summary
specifically so a reviewer can see, at a glance, what the extraction
*couldn't* find, not just what it found. A contract with 4+ missing fields
should read as "needs a human to open the PDF," not "the AI has read this
contract."

## Local-only, no data leaves the machine

All extraction and search runs against a local Ollama instance
(`llama3.1:8b` for chat, `nomic-embed-text` for embeddings). No contract
text is sent to a third-party API. This matters for a document category
(contracts) that in a real deployment would often contain confidential
commercial terms.

## Known limitation

The extraction prompt asks the model to return strict JSON; a small
fraction of local-model responses can still be malformed. `contract_extraction.py`
handles this by falling back to an all-null, all-`missing_fields` result
rather than crashing or fabricating a plausible-looking but wrong answer —
an honest "extraction failed" is safer than a confident wrong one.
