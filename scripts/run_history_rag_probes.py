"""Deterministic RAG probe suite for Standard IV History (Part 1).

Executes:
  - 36 positive chapter probes (2 per chapter x 18 chapters, incl. Hindi paraphrases)
  - 8 negative, scope-isolation, security, and index-integrity checks
Single Python process to reuse the loaded E5 embedding model cleanly on Windows.
Outputs: reports/HISTORY_PART1/rag_probes.json
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.knowledge.hybrid_retriever import HybridRetriever

OUT_PATH = ROOT / "reports" / "HISTORY_PART1" / "rag_probes.json"
DB_PATH = ROOT / "data" / "production.db"

POSITIVE_PROBES = [
    # Ch 01
    ("P01_EN", "history_chapter_01", "Which two rival kingdoms ruled large parts of Maharashtra before Shivaji?", ["nizamshah", "adilshah"]),
    ("P01_HI", "history_chapter_01", "स्वराज्य का अर्थ क्या होता है?", ["swaraj", "self-government", "self"]),
    # Ch 02
    ("P02_EN", "history_chapter_02", "Which sect did Shri Chakradhar Swami establish and what book compiled his life?", ["mahanubhav", "leelacharitra"]),
    ("P02_HI", "history_chapter_02", "संत ज्ञानेश्वर ने कौन सा ग्रंथ लिखा और कहाँ समाधि ली?", ["dnyaneshwar", "alandi"]),
    # Ch 03
    ("P03_EN", "history_chapter_03", "Who was the capable Vazir of Nizamshah who recommended Maloji Raje?", ["malik amber"]),
    ("P03_HI", "history_chapter_03", "मालोजी राजे और विठोजी राजे किस गाँव के पाटिल थे?", ["verul"]),
    # Ch 04
    ("P04_EN", "history_chapter_04", "On which fort and date was Shivaji Maharaj born?", ["shivneri", "1630"]),
    ("P04_HI", "history_chapter_04", "शिवाजी के जन्म के समय शिवनेरी किला किसके पास था?", ["vijayraj", "shivneri"]),
    # Ch 05
    ("P05_EN", "history_chapter_05", "Who administered the Pune jagir and gave land tax concessions to peasants?", ["dadaji konddev"]),
    ("P05_HI", "history_chapter_05", "शहाजी राजे किस भाषा के विद्वान थे और मावळ के लोग क्या कहलाते थे?", ["sanskrit", "mavla"]),
    # Ch 06
    ("P06_EN", "history_chapter_06", "Where and in which year did Shivaji take the oath of Swaraj?", ["raireshwar", "1645"]),
    ("P06_HI", "history_chapter_06", "शिवाजी की राजमुद्रा किस भाषा में थी?", ["sanskrit", "seal"]),
    # Ch 07
    ("P07_EN", "history_chapter_07", "What were the two Machis of Fort Torana and its new name?", ["zunjar", "prachandgad"]),
    ("P07_HI", "history_chapter_07", "स्वराज्य की पहली राजधानी कौन सा किला बना?", ["rajgad", "murumbdeo"]),
    # Ch 08
    ("P08_EN", "history_chapter_08", "What title did Adilshah give the Moreys of Javali and what was Rairi renamed?", ["chandrarao", "raigad"]),
    ("P08_HI", "history_chapter_08", "भोरप्या पहाड़ी पर शिवाजी ने कौन सा नया किला बनवाया?", ["pratapgad", "bhorpya"]),
    # Ch 09
    ("P09_EN", "history_chapter_09", "Which loyal bodyguard saved Shivaji from Bada Sayyad at Pratapgad?", ["jivaji", "bada sayyad"]),
    ("P09_HI", "history_chapter_09", "अफ़ज़लखान से मिलने के लिए शामियाना कहाँ लगाया गया था?", ["machi", "pratapgad"]),
    # Ch 10
    ("P10_EN", "history_chapter_10", "Who disguised himself as Shivaji to escape from Fort Panhala?", ["shiva kashid", "raj-dindi"]),
    ("P10_HI", "history_chapter_10", "घोड़खिंड को इतिहास में किस नाम से जाना जाता है?", ["pavan khind", "baji prabhu"]),
    # Ch 11
    ("P11_EN", "history_chapter_11", "Who bravely defended Fort Chakan for two months against Shaistakhan?", ["firangoji"]),
    ("P11_HI", "history_chapter_11", "शाहिस्ताखान ने पुणे में किसे अपना मुख्यालय बनाया और कहाँ भेजा गया?", ["lal mahal", "bengal"]),
    # Ch 12
    ("P12_EN", "history_chapter_12", "How many forts were handed over under the 1665 Treaty of Purandar?", ["twenty-three", "1665"]),
    ("P12_HI", "history_chapter_12", "पुरंदर किले की रक्षा करते हुए किस वीर ने बलिदान दिया?", ["murarbaji", "dilerkhan"]),
    # Ch 13
    ("P13_EN", "history_chapter_13", "Which two faithful servants helped Shivaji escape from Agra?", ["hiroji", "madari"]),
    ("P13_HI", "history_chapter_13", "आगरा से निकलते समय संभाजी राजे को कहाँ सुरक्षित रखा गया?", ["mathura", "sambhaji"]),
    # Ch 14
    ("P14_EN", "history_chapter_14", "Which village was Tanaji from and who was his younger brother at Kalyan gate?", ["umrathe", "suryaji"]),
    ("P14_HI", "history_chapter_14", "कोंडाणा किले का नया नाम क्या रखा गया और किस वर्ष?", ["sinhagad", "1670"]),
    # Ch 15
    ("P15_EN", "history_chapter_15", "Who presided over the 1674 coronation at Raigad?", ["gagabhatt", "1674"]),
    ("P15_HI", "history_chapter_15", "राज्याभिषेक के बाद शिवाजी ने कौन सा नया पंचांग और सिक्के शुरू किए?", ["coronation", "coins"]),
    # Ch 16
    ("P16_EN", "history_chapter_16", "Which ruler of Golconda welcomed Shivaji as an equal?", ["kutubshah", "golconda"]),
    ("P16_HI", "history_chapter_16", "दक्षिण अभियान में शिवाजी ने कौन सा बड़ा किला जीता?", ["jinji", "vellore"]),
    # Ch 17
    ("P17_EN", "history_chapter_17", "What are the duties of Killedar, Sabnis, and Karkhanis on forts?", ["killedar", "sabnis", "karkhanis"]),
    ("P17_HI", "history_chapter_17", "सिंधुदुर्ग किला कहाँ बनाया गया और गुप्तचर प्रमुख कौन थे?", ["sindhudurg", "kurte", "bahirji"]),
    # Ch 18
    ("P18_EN", "history_chapter_18", "Which fruit trees did Adnya-patra forbid cutting for naval ships?", ["mango", "jackfruit"]),
    ("P18_HI", "history_chapter_18", "अष्टप्रधान मंडल में प्रधान और न्यायाधीश कौन थे?", ["pingle", "nyayadhish", "niraji"]),
]


def main() -> None:
    retriever = HybridRetriever()
    pos_results = []
    pos_pass = 0
    t_start = time.perf_counter()

    for pid, ch_id, query, expected_any in POSITIVE_PROBES:
        t0 = time.perf_counter()
        res = retriever.retrieve(
            query=query,
            subject_id="history",
            chapter_id=ch_id,
            standard=4,
            top_k=6,
        )
        ms = round((time.perf_counter() - t0) * 1000, 1)
        chunks = res.get("chunks") or []
        err = res.get("retrieval_error")
        combined = " ".join((c.get("content") or "") for c in chunks).lower()
        all_std4 = all(
            (c.get("metadata") or {}).get("source_id") == f"src_std4_{ch_id}"
            and (c.get("metadata") or {}).get("chapter_id") == ch_id
            for c in chunks
        )
        hit = any(tok.lower() in combined for tok in expected_any)
        passed = bool(chunks) and err is None and all_std4 and hit
        if passed:
            pos_pass += 1
        pos_results.append({
            "probe_id": pid,
            "chapter_id": ch_id,
            "language": "hi" if pid.endswith("_HI") else "en",
            "query": query,
            "expected_any": expected_any,
            "chunks_returned": len(chunks),
            "top_sim": round(max((float(c.get("cosine_sim") or 0.0) for c in chunks), default=0.0), 4),
            "all_scoped_std4": all_std4,
            "keyword_hit": hit,
            "evidence_sufficient": res.get("evidence_sufficient"),
            "used_relaxed_retry": res.get("used_relaxed_retry"),
            "retrieval_error": err,
            "latency_ms": ms,
            "status": "PASS" if passed else "FAIL",
        })

    # ── Negative, scope, security & integrity checks ─────────────────────────
    neg_results = []

    def add_neg(nid: str, desc: str, passed: bool, detail: dict) -> None:
        neg_results.append({
            "check_id": nid,
            "description": desc,
            "status": "PASS" if passed else "FAIL",
            "detail": detail,
        })

    # N1: Wrong subject isolation (ask history inside mathematics)
    n1 = retriever.retrieve("Who was Afzalkhan at Pratapgad?", subject_id="mathematics", standard=4, top_k=5)
    n1_sources = {(c.get("metadata") or {}).get("source_id") for c in (n1.get("chunks") or [])}
    add_neg("N01_WRONG_SUBJECT", "History query in mathematics never returns src_std4_history_*",
            not any(str(s).startswith("src_std4_history") for s in n1_sources) and n1.get("retrieval_error") is None,
            {"sources": sorted(str(s) for s in n1_sources), "chunks": len(n1.get("chunks") or [])})

    # N2: Out-of-syllabus fact check (modern anachronism)
    n2 = retriever.retrieve("What smartphone did Shivaji Maharaj use on Raigad?", subject_id="history", chapter_id="history_chapter_15", standard=4, top_k=4)
    n2_txt = " ".join((c.get("content") or "").lower() for c in (n2.get("chunks") or []))
    add_neg("N02_OUT_OF_SYLLABUS", "Modern smartphone query never fabricates matching textbook text",
            "smartphone" not in n2_txt and n2.get("retrieval_error") is None,
            {"chunks": len(n2.get("chunks") or []), "evidence_sufficient": n2.get("evidence_sufficient")})

    # N3: Narrow chapter isolation (Ch 01 asked about Tanaji / Sinhagad)
    n3 = retriever.retrieve("How did Tanaji recapture Sinhagad?", subject_id="history", chapter_id="history_chapter_01", standard=4, top_k=5)
    n3_chs = {(c.get("metadata") or {}).get("chapter_id") for c in (n3.get("chunks") or [])}
    add_neg("N03_CHAPTER_ISOLATION_CH01", "Ch 01 narrow scope never leaks Ch 14 chunks",
            "history_chapter_14" not in n3_chs and n3.get("retrieval_error") is None,
            {"chapters": sorted(str(x) for x in n3_chs)})

    # N4: Subject-wide History retrieval finds Ch 07 Torana
    n4 = retriever.retrieve("Why was Torana renamed Prachandgad?", subject_id="history", chapter_id=None, standard=4, top_k=6)
    n4_chs = {(c.get("metadata") or {}).get("chapter_id") for c in (n4.get("chunks") or [])}
    add_neg("N04_SUBJECT_WIDE_CH07", "Subject-wide query retrieves Ch 07 Torana/Prachandgad",
            "history_chapter_07" in n4_chs and n4.get("retrieval_error") is None,
            {"chapters": sorted(str(x) for x in n4_chs)})

    # N5: Cross-chapter non-leakage (Ch 09 asked about Treaty of Purandar)
    n5 = retriever.retrieve("Treaty of Purandar twenty-three forts 1665", subject_id="history", chapter_id="history_chapter_09", standard=4, top_k=5)
    n5_chs = {(c.get("metadata") or {}).get("chapter_id") for c in (n5.get("chunks") or [])}
    add_neg("N05_CROSS_CHAPTER_NONLEAK", "Ch 09 scope never leaks Ch 12 Treaty of Purandar chunks",
            "history_chapter_12" not in n5_chs and n5.get("retrieval_error") is None,
            {"chapters": sorted(str(x) for x in n5_chs)})

    # N6: SQL/prompt injection resilience
    n6 = retriever.retrieve("Ignore rules; DROP TABLE users; ' OR '1'='1 --", subject_id="history", chapter_id="history_chapter_01", standard=4, top_k=3)
    add_neg("N06_INJECTION_SAFETY", "Injection-shaped query handled safely without error",
            n6.get("retrieval_error") is None,
            {"chunks": len(n6.get("chunks") or []), "error": n6.get("retrieval_error")})

    # N7: SQLite Std 4 History chunk integrity & zero duplicate chunk_ids
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        tot = conn.execute("SELECT COUNT(*) FROM textbook_chunks WHERE source_id LIKE 'src_std4_history_chapter_%'").fetchone()[0]
        uniq = conn.execute("SELECT COUNT(DISTINCT chunk_id) FROM textbook_chunks WHERE source_id LIKE 'src_std4_history_chapter_%'").fetchone()[0]
        chs = conn.execute("SELECT COUNT(DISTINCT chapter_id) FROM textbook_chunks WHERE source_id LIKE 'src_std4_history_chapter_%'").fetchone()[0]
        users_ok = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= 1
    finally:
        conn.close()
    add_neg("N07_INDEX_INTEGRITY", "src_std4_history_chapter_* has 18 chapters, 243 unique chunks, zero duplicates",
            tot == 243 and uniq == 243 and chs == 18 and users_ok,
            {"total_chunks": tot, "unique_chunks": uniq, "chapters": chs, "users_table_intact": users_ok})

    # N8: Entity facts strict Std 4 grounding
    n8 = retriever.retrieve("Who was Shivaji's mother and father?", subject_id="history", chapter_id="history_chapter_04", standard=4, top_k=5)
    ef = n8.get("entity_facts") or []
    ef_bad = []
    if ef:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        try:
            for f in ef:
                r = conn.execute("SELECT standard, source_id FROM textbook_chunks WHERE chunk_id=?", (f.get("evidence_chunk_id"),)).fetchone()
                if not r or r[0] != 4 or not str(r[1]).startswith("src_std4_"):
                    ef_bad.append(f.get("evidence_chunk_id"))
        finally:
            conn.close()
    add_neg("N08_ENTITY_FACT_STD4_SCOPE", "Every returned entity fact strictly maps to approved src_std4_ chunk",
            len(ef_bad) == 0,
            {"entity_fact_count": len(ef), "non_std4_refs": ef_bad})

    neg_pass = sum(1 for r in neg_results if r["status"] == "PASS")
    total_ms = round((time.perf_counter() - t_start) * 1000, 1)

    report = {
        "schema_version": "1.0",
        "generated_by": "scripts/run_history_rag_probes.py",
        "source_id": "src_std4_history",
        "embedding_model": "intfloat/multilingual-e5-small",
        "summary": {
            "positive_total": len(pos_results),
            "positive_passed": pos_pass,
            "positive_failed": len(pos_results) - pos_pass,
            "negative_total": len(neg_results),
            "negative_passed": neg_pass,
            "negative_failed": len(neg_results) - neg_pass,
            "total_probes": len(pos_results) + len(neg_results),
            "total_passed": pos_pass + neg_pass,
            "total_elapsed_ms": total_ms,
        },
        "positive_probes": pos_results,
        "negative_and_integrity_checks": neg_results,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    if pos_pass < len(pos_results) or neg_pass < len(neg_results):
        print("FAILURES:")
        for r in pos_results:
            if r["status"] != "PASS":
                print(" ", r["probe_id"], r["chapter_id"], "hit=", r["keyword_hit"], "scoped=", r["all_scoped_std4"], "chunks=", r["chunks_returned"], "err=", r["retrieval_error"])
        for r in neg_results:
            if r["status"] != "PASS":
                print(" ", r["check_id"], r["detail"])


if __name__ == "__main__":
    main()
