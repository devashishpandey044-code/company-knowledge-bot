# ADR-004: Two-level evaluation with a golden dataset

**Status:** Accepted
**Date:** 2026-12-12

## Context

A RAG system can get worse silently: a change to chunking, embeddings or prompts may still
pass every unit test while the bot starts finding the wrong passages or inventing answers.
We need numbers that show quality, and a gate that stops regressions.

## Decision

We keep a small **golden dataset** (`evals/datasets/golden_v1.jsonl`) of questions about a
fictional company (`evals/sample_company/`). Each answerable question names the document and
an evidence phrase that the right chunk must contain; some questions are deliberately
unanswerable, to test honest "I don't know" replies.

1. **Retrieval evaluation (every pull request, in CI).** Real chunker + real embedding model,
   in-memory search, no LLM. Metrics: hit@1, hit@3, hit@k and MRR. CI fails if
   hit@3 < 0.85 or MRR < 0.7. It is deterministic, free and runs in seconds.
2. **Answer evaluation (run on demand).** The full pipeline with the real LLM, including the
   LangGraph rewrite/grade loop. It checks expected facts, correct citations and refusals,
   and writes a Markdown report. Not in CI: it needs an API key, costs quota and LLM output
   varies slightly between runs.

## Consequences

- Retrieval regressions are caught automatically before merging.
- Answer quality is measured with a repeatable script and a committed report.
- Fact checks use simple "must include" phrases rather than an LLM judge: cheaper and fully
  predictable, but stricter about wording. An LLM-as-judge or RAGAS can be added later.
- The dataset is small; it should grow whenever a real failure is found.
