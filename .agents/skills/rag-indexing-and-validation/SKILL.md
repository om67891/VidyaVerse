---
name: rag-indexing-and-validation
description: >-
  Standardized procedure for inspecting ChromaDB collections, validating metadata schemas,
  enforcing idempotent non-destructive indexing, verifying citation alignment, and testing subject/chapter isolation.
---

# RAG Indexing and Validation Skill

This skill defines the operational runbook for managing vectorstore collections across multi-subject educational chatbots.

## 1. When to Use
- When auditing existing vector collections or checking chunk counts.
- When planning indexing for new subjects without corrupting or overwriting existing collections.
- When validating metadata fields (`subject_id`, `chapter_id`, `book_page`, `pdf_page`, `chunk_id`).
- When testing query retrieval isolation (ensuring no cross-subject or cross-chapter leakage).

## 2. Safety Constraints
- **NEVER** clear, reset, or delete existing collections during audits or read operations.
- Avoid spawning redundant PyTorch / SentenceTransformer processes on low-RAM machines (keep model loading inside FastAPI service).
- Always use `collection.peek()` or `collection.get(limit=N)` for inspection rather than loading the entire vector database into memory.

## 3. Metadata Standards
All indexed chunks must conform to the canonical multi-subject schema:
```json
{
  "subject_id": "history | mathematics | evs | science_1 | science_2 | geography | hindi | marathi",
  "chapter_id": "canonical_chapter_identifier (e.g. history_chapter_04)",
  "chapter_number": 4,
  "chapter_title": "Shivaji's Childhood",
  "source_document": "History.pdf",
  "pdf_page": 13,
  "book_page": 3,
  "chunk_id": "HIST_CH04_P13_C01",
  "chunk_index": 0,
  "content_type": "text | summary | formula | diagram_caption"
}
```

## 4. Retrieval Verification
Test retrieval across three critical boundaries:
1. **Chapter Scope:** Query within Chapter $X$ must retrieve chunks strictly where `chapter_id == X`.
2. **Subject Scope:** General Tutor query must retrieve chunks within the active subject without leaking foreign subjects.
3. **Absence Handling:** Uncovered topics must return 0 false citations.
