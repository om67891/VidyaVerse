"""
Controlled LLM Provider Comparison Utility for VidyaVerse.

Compares Ollama and Google Gemini side-by-side using:
- Identical question inputs
- Identical retrieved ChromaDB evidence
- Identical system instructions and prompt formatting
- Independent measurement of latency, token counts (if reported), and response quality
- Zero side-effects on student conversation history or production databases
- Results saved to a local JSONL file for offline qualitative analysis
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# Ensure UTF-8 output encoding on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import settings
from backend.services.catalog import get_chapter
from backend.services.llm_provider import (
    generate_with_gemini,
    generate_with_ollama,
    get_provider_status,
)
from backend.services.rag import build_chat_messages, retrieve_passages, route_intent

# Sample evaluation questions spanning chapter-grounded and general knowledge queries
BENCHMARK_QUESTIONS = [
    {
        "id": "EVAL_01",
        "chapter_id": "EVS_CH01",
        "question": "What is history and how does it help us understand the present?",
    },
    {
        "id": "EVAL_02",
        "chapter_id": "EVS_CH09",
        "question": "What are the 3 main topics taught in this chapter about settled life?",
    },
    {
        "id": "EVAL_03",
        "chapter_id": "EVS_CH01",
        "question": "Name 4 famous rivers in India.",
    },
]


def run_comparison(
    output_file: Path = PROJECT_ROOT / "eval_comparison_results.jsonl",
    include_gemini: bool = True,
) -> list[dict[str, Any]]:
    """
    Execute controlled comparison for both providers with identical retrieved passages.
    """
    records: list[dict[str, Any]] = []
    gemini_key = (settings.gemini_api_key or "").strip()

    print("\n" + "=" * 70)
    print("  VIDYAVERSE: CONTROLLED LLM PROVIDER COMPARISON")
    print("=" * 70)
    print(f"Ollama Model : {settings.ollama_model} ({settings.ollama_base_url})")
    print(f"Gemini Model : {settings.gemini_model}")
    print(f"Gemini Key   : {'[CONFIGURED]' if gemini_key else '[NOT CONFIGURED (Will skip Gemini calls)]'}")
    print(f"Output File  : {output_file}")
    print("=" * 70 + "\n")

    for item in BENCHMARK_QUESTIONS:
        qid = item["id"]
        chap_id = item["chapter_id"]
        question = item["question"]
        chap = get_chapter(chap_id)
        chap_title = chap.title if chap else chap_id

        print(f"Evaluating [{qid}] ({chap_id}): '{question}'")

        # 1. Deterministic Intent Routing & Retrieval (identical for both)
        mode, passages, _, flags = route_intent(question, [], chap_id, chap_title)
        messages = build_chat_messages(
            mode=mode,
            query=question,
            history=[],
            passages=passages,
            chapter_name=chap_title,
            flags=flags,
        )

        sources_summary = [
            {"source": p["source"], "page": p["page_number"]}
            for p in passages
        ]

        # 2. Ollama Inference
        ollama_record: dict[str, Any] = {
            "question_id": qid,
            "chapter_id": chap_id,
            "question": question,
            "provider": "ollama",
            "model_id": settings.ollama_model,
            "prompt_version": "v1_structured",
            "retrieved_sources": sources_summary,
            "latency_ms": 0,
            "error_status": None,
            "response_text": "",
        }

        t0 = time.perf_counter()
        try:
            ans_ollama = generate_with_ollama(messages, temperature=0.25, max_tokens=450)
            latency = (time.perf_counter() - t0) * 1000
            ollama_record["latency_ms"] = round(latency, 2)
            ollama_record["response_text"] = ans_ollama
            print(f"  ✓ Ollama response in {latency:.1f}ms")
        except Exception as e:
            latency = (time.perf_counter() - t0) * 1000
            ollama_record["latency_ms"] = round(latency, 2)
            ollama_record["error_status"] = str(e)
            print(f"  ✗ Ollama error ({latency:.1f}ms): {e}")

        records.append(ollama_record)

        # 3. Gemini Inference (if key available and requested)
        gemini_record: dict[str, Any] = {
            "question_id": qid,
            "chapter_id": chap_id,
            "question": question,
            "provider": "gemini",
            "model_id": settings.gemini_model,
            "prompt_version": "v1_structured",
            "retrieved_sources": sources_summary,
            "latency_ms": 0,
            "error_status": None,
            "response_text": "",
        }

        if include_gemini and gemini_key:
            t0 = time.perf_counter()
            try:
                ans_gemini = generate_with_gemini(messages, temperature=0.25, max_tokens=450)
                latency = (time.perf_counter() - t0) * 1000
                gemini_record["latency_ms"] = round(latency, 2)
                gemini_record["response_text"] = ans_gemini
                print(f"  ✓ Gemini response in {latency:.1f}ms")
            except Exception as e:
                latency = (time.perf_counter() - t0) * 1000
                gemini_record["latency_ms"] = round(latency, 2)
                gemini_record["error_status"] = str(e)
                print(f"  ✗ Gemini error ({latency:.1f}ms): {e}")
        else:
            gemini_record["error_status"] = "Skipped: GEMINI_API_KEY is not configured"
            print("  - Gemini skipped (no API key configured)")

        records.append(gemini_record)
        print("-" * 50)

    # Write records to jsonl
    with open(output_file, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\n[OK] Comparison completed. {len(records)} entries saved to {output_file}\n")
    return records


if __name__ == "__main__":
    run_comparison()

