---
name: subject-pdf-chapterization
description: >-
  Systematic workflow for inspecting textbook tables of contents, calculating physical PDF page offsets,
  validating chapter boundaries, checking multilingual text extraction fidelity (especially Marathi and Hindi Devanagari),
  and generating verifiable chapter manifests.
---

# Subject PDF Chapterization Skill

This skill provides a standardized, repeatable procedure for segmenting complete school textbooks into chapter-specific educational resources.

## 1. When to Use
- When ingesting a new multi-chapter textbook PDF (e.g. Maharashtra SSC Board textbooks).
- When validating whether physical PDF page ranges match printed book page numbers.
- When inspecting text extraction quality and Devanagari Unicode encoding.
- When generating `metadata/chapter_manifest.json` for a subject.

## 2. Procedure

### Step 1: Physical Page Count & Metadata Inspection
Use PyMuPDF (`fitz` / `pymupdf`) to obtain physical page count and PDF metadata without loading the entire document into RAM:
```python
import pymupdf
doc = pymupdf.open("path/to/textbook.pdf")
print("Total pages:", len(doc))
```

### Step 2: Table of Contents (TOC) Discovery
Scan pages 1 to 15 to locate the official Table of Contents (अनुक्रमणिका / Contents / Index):
- Record physical PDF page number of the TOC.
- Extract every chapter number, printed title, author/type, and starting/ending printed page number.

### Step 3: Page Offset Calculation
Calculate the offset between physical PDF page numbers (1-based) and printed book page numbers:
$$\text{Physical PDF Page} = \text{Printed Book Page} + \text{Offset}$$
- Verify the offset on Chapter 1, a middle chapter, and the final chapter.
- Note any front matter (preface, national anthem, constitutional preamble) or end matter (glossary, grammar notes).

### Step 4: Multilingual & Visual Content Inspection
- **Devanagari Normalization Check:** Inspect extracted text for duplicate vowel signs (e.g., `ाा` -> `ा`), misplaced anusvaras (`मंे` -> `में`), or split conjuncts (`सम्राटट` -> `सम्राट`).
- **Visuals Inventory:** Check for diagrams, maps, tables, chemical formulas, and mathematical notation.

### Step 5: Chapter Manifest Verification
Assemble the verified chapter manifest following the VidyaVerse manifest schema:
- `subject_id`, `display_name`, `standard`
- `chapters`: list with `chapter_id`, `chapter_number`, `title`, `source_pdf_page_start_1based`, `source_pdf_page_end_1based`, `printed_book_page_start`, `printed_book_page_end`.
