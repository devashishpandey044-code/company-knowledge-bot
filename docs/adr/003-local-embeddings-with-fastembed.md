# ADR-003: Generate embeddings locally with fastembed (BGE small)

**Status:** Accepted · **Date:** 2026-12-11

## Context
Every chunk needs an embedding for semantic search. Options considered:
a paid embedding API, sentence-transformers (PyTorch), or fastembed (ONNX Runtime).

## Decision
Use fastembed with `BAAI/bge-small-en-v1.5` (384 dimensions), stored in pgvector
with an HNSW index using cosine distance.

## Reasons
- No PyTorch: a much smaller install, so CI and setup stay fast
- Free and private: documents never leave our servers, no API key or per-call cost
- Strong retrieval quality for its size; 384 dimensions keep storage and search cheap
- Hidden behind an `Embedder` interface, so tests use a fake and the model can be swapped

## Consequences
- The model downloads once (~70 MB) and uses CPU when embedding
- Changing the model means re-embedding all chunks (and a migration if the size changes)
- English-focused; multilingual support would need a different model
