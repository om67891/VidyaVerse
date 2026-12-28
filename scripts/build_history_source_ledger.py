"""Build canonical source_ledger.json and character_bible.json for Standard IV History Part 1."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT_DIR = ROOT / "content" / "history"
CONTENT_DIR.mkdir(parents=True, exist_ok=True)
(CONTENT_DIR / "chapters").mkdir(parents=True, exist_ok=True)
(CONTENT_DIR / "prompts").mkdir(parents=True, exist_ok=True)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_source_ledger() -> dict:
    inst_pdf = ROOT / "data" / "textbooks" / "standard-4" / "history.pdf"
    sup_pdf = ROOT / "History" / "History.pdf"
    manifest = json.loads((ROOT / "data" / "textbooks" / "standard-4" / "manifest.json").read_text(encoding="utf-8"))
    h_sub = next(s for s in manifest["subjects"] if s["subject_key"] == "history")
    ext_dir = ROOT / "data" / "textbooks" / "standard-4" / "extracted_chapters"

    inst_hash = sha256(inst_pdf) if inst_pdf.exists() else ""
    sup_hash = sha256(sup_pdf) if sup_pdf.exists() else ""

    ledger = {
        "schema_version": "1.0",
        "subject_id": "history",
        "standard": 4,
        "edition_id": "balbharati_std4_history_2016_rev_2021_rep",
        "title": "Shivachhatrapati (Environmental Studies - Part Two), Standard IV, English Medium",
        "publisher": "Maharashtra State Bureau of Textbook Production and Curriculum Research (Balbharati)",
        "source_id": "src_std4_history",
        "installed_pdf": {
            "path": "data/textbooks/standard-4/history.pdf",
            "sha256": inst_hash,
            "pages": 92,
            "front_matter_offset": 10,
            "mapping_rule": "physical_pdf_page_1based = printed_page + 10 (verified pp. 1..80 -> PDF pp. 11..90)",
        },
        "supplied_pdf": {
            "path": "History/History.pdf",
            "sha256": sup_hash,
            "pages": 92,
        },
        "comparison_decision": {
            "status": "equivalent_chapter_bodies",
            "summary": (
                "Page-by-page normalized text comparison across all 92 pages confirms all 18 chapter bodies "
                "(PDF pp. 11-90, printed pp. 1-80) are textually equivalent (minor punctuation/OCR diffs of "
                "0-18 tokens; major diffs limited to front matter pp. 3-6). Retaining existing src_std4_history "
                "index (243 chunks in data/production.db & data/std4_vectors) with dual-hash provenance."
            ),
            "chapter_18_supplement_note": (
                "Core Chapter 18 is printed pp. 70-77 (PDF pp. 80-87). Printed p. 78 (PDF p. 88) is the "
                "'Royal Edict' for Protection of Environment (Adnya-patra by Ramchandrapant Amatya); "
                "printed p. 79 (PDF p. 89) is Fort of Jinji visual note; printed p. 80 (PDF p. 90) is "
                "Bhavanidevi - Pratapgad visual note. Included intentionally as supplemental source pages."
            ),
        },
        "spelling_conventions": {
            "Bhonsales": "Textbook chapter title uses 'Bhonsales'; 'Bhosale' is a common variant.",
            "Kondana": "Textbook uses 'Kondana' (also 'Kondhana') and renamed 'Sinhagad'.",
            "Ghodkhind": "Historical pass renamed 'Pavan Khind' after the battle.",
            "Moghul": "Textbook title Ch 12 uses 'Moghul'; standard modern English uses 'Mughal'.",
            "Swaraj": "Textbook uses 'Swaraj' (self-rule; Marathi variant 'Swarajya').",
        },
        "evidence_entries": [],
        "chapters": [],
    }

    ev_idx = 0
    for ch in h_sub["chapters"]:
        cid = ch["chapter_id"]
        ext_path = ext_dir / f"{cid}.json"
        pages = json.loads(ext_path.read_text(encoding="utf-8"))["pages"] if ext_path.exists() else []
        ch_ev_ids = []
        years_found = set()
        for pg in pages:
            txt = (pg.get("text") or "").strip()
            if not txt:
                continue
            ev_idx += 1
            ev_id = f"EV_{cid[-2:]}_{pg['printed_page']:02d}"
            years_found.update(re.findall(r"\b1[4567]\d{2}\b", txt))
            excerpt = re.sub(r"\s+", " ", txt)[:240]
            # Extract clean lines as heading/key-fact candidates
            ledger["evidence_entries"].append({
                "evidence_id": ev_id,
                "source_id": "src_std4_history",
                "source_sha256": inst_hash,
                "supplied_sha256": sup_hash,
                "chapter_id": cid,
                "printed_page": pg["printed_page"],
                "physical_page": pg["pdf_page"],
                "excerpt_internal": excerpt,
                "char_count": len(txt),
                "is_supplement": bool(cid == "history_chapter_18" and pg["printed_page"] >= 78),
            })
            ch_ev_ids.append(ev_id)

        ledger["chapters"].append({
            "chapter_id": cid,
            "chapter_number": ch["chapter_number"],
            "title": ch["title"],
            "printed_page_start": ch["printed_book_page_start"],
            "printed_page_end": ch["printed_book_page_end"],
            "physical_page_start": ch["source_pdf_page_start_1based"],
            "physical_page_end": ch["source_pdf_page_end_1based"],
            "pdf_page_count": len(pages),
            "years_mentioned": sorted(years_found),
            "evidence_ids": ch_ev_ids,
        })

    out = CONTENT_DIR / "source_ledger.json"
    out.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out} ({len(ledger['chapters'])} chapters, {len(ledger['evidence_entries'])} page evidence entries)")
    return ledger


def build_character_bible() -> dict:
    bible = {
        "schema_version": "1.0",
        "subject_id": "history",
        "art_style": (
            "Original hand-painted 2D animated storybook illustration inspired by warm gouache and watercolor "
            "textures, natural human proportions, expressive respectful faces, detailed 17th-century Maharashtrian "
            "basalt forts and tiled-roof villages, soft painterly lighting. 16:9 widescreen, NO text/logos/watermarks, "
            "lower-left third reserved as calm low-detail caption safe area."
        ),
        "accuracy_note": (
            "All portraits are interpretive original educational reconstructions for Standard IV learners, "
            "not photographic or guaranteed exact historical likenesses."
        ),
        "characters": [
            {"id": "shivaji_infant", "name": "Shivaji (Infant, 1630)", "era": "Ch 04", "attire": "Soft cream cotton swaddle, delicate tiny gold bangle, cradled safely in Jijabai's arms."},
            {"id": "shivaji_child", "name": "Shivaji (Boy, age 7-12)", "era": "Ch 04-05", "attire": "Warm ivory cotton angarkha, small saffron-gold turban/pagadi, dhoti, bright curious eyes."},
            {"id": "shivaji_adolescent", "name": "Shivaji (Youth, age 15-17)", "era": "Ch 05-07", "attire": "Clean ivory and muted saffron angarkha, neatly folded Maratha pagadi, dignified earnest posture."},
            {"id": "shivaji_adult", "name": "Chhatrapati Shivaji Maharaj (Adult)", "era": "Ch 08-18", "attire": "Trimmed dark beard, warm ivory/cream angarkha with subtle gold border, rich crimson-and-gold Maratha pagadi, pearl necklace (in Ch 15 coronation: royal maroon and gold ceremonial attire)."},
            {"id": "jijabai_young", "name": "Jijabai (Young Mother)", "era": "Ch 03-04", "attire": "Dignified traditional nine-yard Maharashtrian cotton/silk saree in deep maroon/cream with modest gold border, bindi, calm warm expression."},
            {"id": "jijabai_mature", "name": "Rajmata Jijabai (Mature Mentor)", "era": "Ch 05-14", "attire": "Traditional deep maroon and gold nine-yard saree, gentle grey streaks beginning in hair, serene wise posture."},
            {"id": "jijabai_elder", "name": "Maasaheb Jijabai (Elder)", "era": "Ch 15-16", "attire": "Graceful ivory-and-gold or muted maroon nine-yard saree, silver-streaked hair, respected elder presence."},
            {"id": "shahaji_raje", "name": "Shahaji Raje Bhosale", "era": "Ch 03-05, 12", "attire": "Dignified Deccan sardar angarkha in muted indigo/cream, tall Maratha turban with gold trim, neat moustache/beard."},
            {"id": "maloji_bhosale", "name": "Maloji Raje Bhosale", "era": "Ch 03", "attire": "Elder respected Maratha sardar in ochre/ivory angarkha, traditional white pagadi, calm protective expression."},
            {"id": "vithoji_bhosale", "name": "Vithoji Bhosale", "era": "Ch 03", "attire": "Supportive Deccan elder in cream-and-earth dhoti/angarkha, white pagadi."},
            {"id": "umabai", "name": "Umabai (Dipabai)", "era": "Ch 03", "attire": "Traditional earth-toned nine-yard saree, warm nurturing household leader."},
            {"id": "lakhujirao_jadhav", "name": "Lakhujirao Jadhav", "era": "Ch 03", "attire": "Wealthy Maratha sardar in dark green/gold court attire, refined turban."},
            {"id": "saibai", "name": "Saibai", "era": "Ch 05", "attire": "Traditional festive red-and-gold nine-yard Maharashtrian wedding saree, modest graceful expression."},
            {"id": "sambhaji_child", "name": "Sambhaji (Son of Shivaji, Young Boy)", "era": "Ch 13", "attire": "Small cream/amber angarkha and soft Maratha pagadi, distinct younger age from adult Shivaji and NEVER confused with elder half-uncle Sambhaji Shahaji."},
            {"id": "dadaji_konddev", "name": "Dadaji Konddev", "era": "Ch 05", "attire": "Elder Brahmin administrator in clean off-white dhoti/angarkha, modest shawl, spectacles-free calm face, holding palm-leaf/paper ledger."},
            {"id": "tanaji_malusare", "name": "Tanaji Malusare", "era": "Ch 14", "attire": "Broad-shouldered loyal Maratha commander in earthen ochre/dark brown tunic, tied pagadi, determined kind expression."},
            {"id": "suryaji_malusare", "name": "Suryaji Malusare", "era": "Ch 14", "attire": "Brother of Tanaji, muted bronze/ochre tunic and pagadi, respectful steady bearing."},
            {"id": "baji_prabhu_deshpande", "name": "Baji Prabhu Deshpande", "era": "Ch 10", "attire": "Resolute veteran Maratha commander with neat grey-flecked moustache, slate-blue and ivory tunic, traditional pagadi."},
            {"id": "shiva_kashid", "name": "Shiva Kashid", "era": "Ch 10", "attire": "Courageous companion in simple rain-damp Maratha cotton dress and pagadi, noble calm bearing."},
            {"id": "murarbaji_deshpande", "name": "Murarbaji Deshpande", "era": "Ch 12", "attire": "Dignified Purandar commander in muted stone-grey and ochre tunic, steady proud posture."},
            {"id": "firangoji_narsala", "name": "Firangoji Narsala", "era": "Ch 11", "attire": "Steadfast elder fort official in cream and slate tunic, traditional turban."},
            {"id": "afzalkhan", "name": "Afzalkhan", "era": "Ch 09", "attire": "Respectful historical Adilshahi court general in dark teal-and-gold long robe (jama), tall Bijapur turban; zero caricature or demonization."},
            {"id": "shaistakhan", "name": "Shaistakhan", "era": "Ch 11", "attire": "Dignified Mughal noble in cream-and-sage court jama, royal sash and turban."},
            {"id": "mirza_raja_jaising", "name": "Mirza Raje Jaising", "era": "Ch 12", "attire": "Composed Rajput-Mughal elder commander/diplomat in ivory-and-gold court dress, Rajput turban."},
            {"id": "aurangzeb", "name": "Aurangzeb", "era": "Ch 11, 13", "attire": "Restrained Mughal emperor in formal white/ivory court robe, pearl-trimmed turban, calm stern posture."},
            {"id": "kutubshah", "name": "Kutubshah of Golconda", "era": "Ch 16", "attire": "Gracious Deccan sultan in deep burgundy-and-gold Golconda court robe, ornate turban."},
            {"id": "vyankoji_raje", "name": "Vyankoji Raje", "era": "Ch 16", "attire": "Half-brother of Shivaji in deep teal/gold southern Deccan sardar dress, Maratha turban, holding estate scrolls."},
            {"id": "gagabhatt", "name": "Gagabhatt", "era": "Ch 15", "attire": "Distinguished elder Vedic scholar from Varanasi in crisp white/ivory dhoti and angavastra shawl, holding ritual texts."},
            {"id": "chakradhar_swami", "name": "Chakradhar Swami", "era": "Ch 02", "attire": "Peaceful wandering teacher in simple muted ochre/white robe, calm compassionate smile."},
            {"id": "sant_namdeo", "name": "Sant Namdeo", "era": "Ch 02", "attire": "Warm devotional poet in clean white dhoti and kurta, gentle forehead tilak, holding wooden chiplya/cymbals."},
            {"id": "sant_dnyaneshwar", "name": "Sant Dnyaneshwar", "era": "Ch 02", "attire": "Young serene scholar-saint in simple white dhoti and shawl, seated by manuscripts."},
            {"id": "sant_eknath", "name": "Sant Eknath", "era": "Ch 02", "attire": "Compassionate saint in off-white traditional attire, gentle expression by river steps."},
            {"id": "sant_tukaram", "name": "Sant Tukaram", "era": "Ch 02", "attire": "Humble poet-saint in white dhoti, kurta and simple pagadi, carrying cymbals/manuscript."},
            {"id": "samarth_ramdas", "name": "Samarth Ramdas", "era": "Ch 02", "attire": "Ascetic teacher in muted saffron wrap, calm focused expression teaching students."},
            {"id": "akbar", "name": "Emperor Akbar", "era": "Ch 01", "attire": "Respectful historical Mughal ruler in warm sandstone-gold jama and turban meeting scholars."},
            {"id": "krishnadevaraya", "name": "King Krishnadevaraya", "era": "Ch 01", "attire": "Dignified Vijayanagara ruler in ivory-and-gold silk, refined crown/turban in southern courtyard."},
        ],
    }
    out = CONTENT_DIR / "character_bible.json"
    out.write_text(json.dumps(bible, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out} ({len(bible['characters'])} characters)")
    return bible


if __name__ == "__main__":
    build_source_ledger()
    build_character_bible()
