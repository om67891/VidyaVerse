"""Extract clean Unicode Devanagari text for Standard IV Marathi PDF via EasyOCR and cache per page."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")

import easyocr
import numpy as np
import pymupdf


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    pdf_path = root / "data" / "textbooks" / "standard-4" / "marathi.pdf"
    cache_dir = root / "data" / "textbooks" / "standard-4" / "ocr_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / "marathi_pages.json"

    pages_data: dict[str, str] = {}
    if cache_file.exists():
        try:
            pages_data = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pages_data = {}

    reader = easyocr.Reader(["mr", "en"], gpu=False, verbose=False)
    doc = pymupdf.open(pdf_path)
    total = len(doc)

    # Pages 10..90 (1-based) contain TOC + all 23 lessons
    for idx in range(9, min(90, total)):
        key = str(idx + 1)
        if key in pages_data and len(pages_data[key].strip()) > 30:
            continue
        pix = doc[idx].get_pixmap(dpi=130)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            img = img[:, :, :3]
        lines = reader.readtext(img, detail=0, paragraph=True)
        pages_data[key] = "\n".join(str(x).strip() for x in lines if str(x).strip())
        if (idx + 1) % 5 == 0 or idx == min(90, total) - 1:
            cache_file.write_text(json.dumps(pages_data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[Marathi OCR] Cached up to PDF page {idx + 1}/{total}", flush=True)

    cache_file.write_text(json.dumps(pages_data, ensure_ascii=False, indent=2), encoding="utf-8")
    doc.close()
    print(f"[Marathi OCR] Complete: {len(pages_data)} pages cached.", flush=True)


if __name__ == "__main__":
    main()
