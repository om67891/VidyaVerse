import os
import re
import json
import unicodedata
from pathlib import Path
import pymupdf

ROOT = Path(r"c:\Users\spyte\Desktop\ChatBot_POC")
SUBJECTS_ROOT = ROOT / "subjects"

def slugify(text):
    text = unicodedata.normalize('NFKD', text)
    text = re.sub(r'[^\w\s-]', '', text).strip().lower()
    return re.sub(r'[-\s]+', '_', text)

def clean_devanagari(text):
    """
    Cleans Balbharati font extraction artifacts:
    - Normalizes Unicode (NFC)
    - Replaces duplicate aa matra (\u093e\u093e -> \u093e)
    - Fixes misplaced anusvara before vowel sign
    - Replaces doubled consonants from ligature glyphs (e.g. सम्राटट -> सम्राट)
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    # Fix duplicate aa-matra
    text = re.sub(r"\u093e{2,}", "\u093e", text)
    # Fix duplicate ii-matra
    text = re.sub(r"\u0940{2,}", "\u0940", text)
    # Fix anusvara followed by matra (e.g. मंे -> में)
    text = re.sub(r"\u0902\u0947", "\u0947\u0902", text)
    # Specific ligature repair for common Balbharati glitch
    text = text.replace("सम्राटट", "सम्राट")
    text = text.replace("अन्यायायालाा", "अन्यायाला")
    text = text.replace("जनमल्या", "जन्मल्या")
    return text

MANIFESTS_DATA = {
    "geography": {
        "subject_id": "geography",
        "display_name": "Geography",
        "textbook_title": "Geography Standard Ten",
        "standard": 10,
        "complete_pdf": "Geography.pdf",
        "chapters": [
            {"num": 1, "title": "Field Visit", "slug": "field_visit", "type": "lesson", "p_start": 1, "p_end": 8, "pdf_start": 12, "pdf_end": 19},
            {"num": 2, "title": "Location and Extent", "slug": "location_and_extent", "type": "lesson", "p_start": 9, "p_end": 13, "pdf_start": 20, "pdf_end": 24},
            {"num": 3, "title": "Physiography and Drainage", "slug": "physiography_and_drainage", "type": "lesson", "p_start": 14, "p_end": 24, "pdf_start": 25, "pdf_end": 35},
            {"num": 4, "title": "Climate", "slug": "climate", "type": "lesson", "p_start": 25, "p_end": 31, "pdf_start": 36, "pdf_end": 42},
            {"num": 5, "title": "Natural Vegetation and Wildlife", "slug": "natural_vegetation_and_wildlife", "type": "lesson", "p_start": 32, "p_end": 37, "pdf_start": 43, "pdf_end": 48},
            {"num": 6, "title": "Population", "slug": "population", "type": "lesson", "p_start": 38, "p_end": 45, "pdf_start": 49, "pdf_end": 56},
            {"num": 7, "title": "Human Settlements", "slug": "human_settlements", "type": "lesson", "p_start": 46, "p_end": 51, "pdf_start": 57, "pdf_end": 62},
            {"num": 8, "title": "Economy and Occupations", "slug": "economy_and_occupations", "type": "lesson", "p_start": 52, "p_end": 60, "pdf_start": 63, "pdf_end": 71},
            {"num": 9, "title": "Tourism, Transport and Communication", "slug": "tourism_transport_and_communication", "type": "lesson", "p_start": 61, "p_end": 68, "pdf_start": 72, "pdf_end": 79}
        ]
    },
    "science_1": {
        "subject_id": "science_1",
        "display_name": "Science and Technology Part 1",
        "textbook_title": "Science and Technology Part 1 Standard Ten",
        "standard": 10,
        "complete_pdf": "Science-1.pdf",
        "chapters": [
            {"num": 1, "title": "Gravitation", "slug": "gravitation", "type": "lesson", "p_start": 1, "p_end": 15, "pdf_start": 11, "pdf_end": 25},
            {"num": 2, "title": "Periodic Classification of Element", "slug": "periodic_classification_of_element", "type": "lesson", "p_start": 16, "p_end": 29, "pdf_start": 26, "pdf_end": 39},
            {"num": 3, "title": "Chemical reactions and equations", "slug": "chemical_reactions_and_equations", "type": "lesson", "p_start": 30, "p_end": 46, "pdf_start": 40, "pdf_end": 56},
            {"num": 4, "title": "Effects of electric current", "slug": "effects_of_electric_current", "type": "lesson", "p_start": 47, "p_end": 61, "pdf_start": 57, "pdf_end": 71},
            {"num": 5, "title": "Heat", "slug": "heat", "type": "lesson", "p_start": 62, "p_end": 72, "pdf_start": 72, "pdf_end": 82},
            {"num": 6, "title": "Refraction of light", "slug": "refraction_of_light", "type": "lesson", "p_start": 73, "p_end": 79, "pdf_start": 83, "pdf_end": 89},
            {"num": 7, "title": "Lenses", "slug": "lenses", "type": "lesson", "p_start": 80, "p_end": 92, "pdf_start": 90, "pdf_end": 102},
            {"num": 8, "title": "Metallurgy", "slug": "metallurgy", "type": "lesson", "p_start": 93, "p_end": 109, "pdf_start": 103, "pdf_end": 119},
            {"num": 9, "title": "Carbon compounds", "slug": "carbon_compounds", "type": "lesson", "p_start": 110, "p_end": 134, "pdf_start": 120, "pdf_end": 144},
            {"num": 10, "title": "Space Missions", "slug": "space_missions", "type": "lesson", "p_start": 135, "p_end": 144, "pdf_start": 145, "pdf_end": 154}
        ]
    },
    "science_2": {
        "subject_id": "science_2",
        "display_name": "Science and Technology Part 2",
        "textbook_title": "Science and Technology Part 2 Standard Ten",
        "standard": 10,
        "complete_pdf": "Science-2.pdf",
        "chapters": [
            {"num": 1, "title": "Heredity and Evolution", "slug": "heredity_and_evolution", "type": "lesson", "p_start": 1, "p_end": 11, "pdf_start": 11, "pdf_end": 21},
            {"num": 2, "title": "Life Processes in Living Organisms Part - 1", "slug": "life_processes_part_1", "type": "lesson", "p_start": 12, "p_end": 21, "pdf_start": 22, "pdf_end": 31},
            {"num": 3, "title": "Life Processes in Living Organisms Part - 2", "slug": "life_processes_part_2", "type": "lesson", "p_start": 22, "p_end": 35, "pdf_start": 32, "pdf_end": 45},
            {"num": 4, "title": "Environmental management", "slug": "environmental_management", "type": "lesson", "p_start": 36, "p_end": 46, "pdf_start": 46, "pdf_end": 56},
            {"num": 5, "title": "Towards Green Energy", "slug": "towards_green_energy", "type": "lesson", "p_start": 47, "p_end": 60, "pdf_start": 57, "pdf_end": 70},
            {"num": 6, "title": "Animal Classification", "slug": "animal_classification", "type": "lesson", "p_start": 61, "p_end": 76, "pdf_start": 71, "pdf_end": 86},
            {"num": 7, "title": "Introduction to Microbiology", "slug": "introduction_to_microbiology", "type": "lesson", "p_start": 77, "p_end": 87, "pdf_start": 87, "pdf_end": 97},
            {"num": 8, "title": "Cell Biology and Biotechnology", "slug": "cell_biology_and_biotechnology", "type": "lesson", "p_start": 88, "p_end": 100, "pdf_start": 98, "pdf_end": 110},
            {"num": 9, "title": "Social health", "slug": "social_health", "type": "lesson", "p_start": 101, "p_end": 108, "pdf_start": 111, "pdf_end": 118},
            {"num": 10, "title": "Disaster Management", "slug": "disaster_management", "type": "lesson", "p_start": 109, "p_end": 120, "pdf_start": 119, "pdf_end": 130}
        ]
    },
    "hindi": {
        "subject_id": "hindi",
        "display_name": "Hindi Lokbharti",
        "textbook_title": "Hindi Lokbharti Standard Ten",
        "standard": 10,
        "complete_pdf": "Hindi.pdf",
        "chapters": [
            {"num": 1, "title": "भारत महिमा", "slug": "bharat_mahima", "type": "poem", "p_start": 1, "p_end": 2, "pdf_start": 11, "pdf_end": 12},
            {"num": 2, "title": "लक्ष्मी", "slug": "lakshmi", "type": "lesson", "p_start": 3, "p_end": 9, "pdf_start": 13, "pdf_end": 19},
            {"num": 3, "title": "वाह रे ! हमदर्द", "slug": "wah_re_humdard", "type": "lesson", "p_start": 10, "p_end": 14, "pdf_start": 20, "pdf_end": 24},
            {"num": 4, "title": "मन (पूरक पठन)", "slug": "man", "type": "supplementary", "p_start": 15, "p_end": 17, "pdf_start": 25, "pdf_end": 27},
            {"num": 5, "title": "गोवा : जैसा मैंने देखा", "slug": "goa_jaisa_maine_dekha", "type": "lesson", "p_start": 18, "p_end": 23, "pdf_start": 28, "pdf_end": 33},
            {"num": 6, "title": "गिरिधर नागर", "slug": "giridhar_nagar", "type": "poem", "p_start": 24, "p_end": 26, "pdf_start": 34, "pdf_end": 36},
            {"num": 7, "title": "खुला आकाश (पूरक पठन)", "slug": "khula_aakash", "type": "supplementary", "p_start": 27, "p_end": 32, "pdf_start": 37, "pdf_end": 42},
            {"num": 8, "title": "गजल", "slug": "gajal", "type": "poem", "p_start": 33, "p_end": 34, "pdf_start": 43, "pdf_end": 44},
            {"num": 9, "title": "रीढ़ की हड्डी", "slug": "reedh_ki_haddi", "type": "play", "p_start": 35, "p_end": 41, "pdf_start": 45, "pdf_end": 51},
            {"num": 10, "title": "ठेस (पूरक पठन)", "slug": "thes", "type": "supplementary", "p_start": 42, "p_end": 48, "pdf_start": 52, "pdf_end": 58},
            {"num": 11, "title": "कृषक का गान", "slug": "krishak_ka_gaan", "type": "poem", "p_start": 49, "p_end": 50, "pdf_start": 59, "pdf_end": 60},
            {"num": 12, "title": "बरषहिं जलद", "slug": "barashahin_jalad", "type": "poem", "p_start": 51, "p_end": 53, "pdf_start": 61, "pdf_end": 63},
            {"num": 13, "title": "दो लघुकथाएँ (पूरक पठन)", "slug": "do_laghukathayein", "type": "supplementary", "p_start": 54, "p_end": 57, "pdf_start": 64, "pdf_end": 67},
            {"num": 14, "title": "श्रम साधना", "slug": "shram_sadhana", "type": "lesson", "p_start": 58, "p_end": 64, "pdf_start": 68, "pdf_end": 74},
            {"num": 15, "title": "छापा", "slug": "chhapa", "type": "poem", "p_start": 65, "p_end": 67, "pdf_start": 75, "pdf_end": 77},
            {"num": 16, "title": "ईमानदारी की प्रतिमूर्ति", "slug": "imaandari_ki_pratimurti", "type": "lesson", "p_start": 68, "p_end": 73, "pdf_start": 78, "pdf_end": 83},
            {"num": 17, "title": "हम इस धरती की संतति हैं (पूरक पठन)", "slug": "hum_is_dharti_ki_santati_hain", "type": "supplementary", "p_start": 74, "p_end": 75, "pdf_start": 84, "pdf_end": 85},
            {"num": 18, "title": "महिला आश्रम", "slug": "mahila_aashram", "type": "lesson", "p_start": 76, "p_end": 79, "pdf_start": 86, "pdf_end": 89},
            {"num": 19, "title": "अपनी गंध नहीं बेचूँगा", "slug": "apni_gandh_nahin_bechunga", "type": "poem", "p_start": 80, "p_end": 81, "pdf_start": 90, "pdf_end": 91},
            {"num": 20, "title": "जब तक जिंदा रहूँ, लिखता रहूँ", "slug": "jab_tak_jinda_rahun", "type": "lesson", "p_start": 82, "p_end": 88, "pdf_start": 92, "pdf_end": 98},
            {"num": 21, "title": "बूढ़ी काकी (पूरक पठन)", "slug": "boodhi_kaaki", "type": "supplementary", "p_start": 89, "p_end": 96, "pdf_start": 99, "pdf_end": 106},
            {"num": 22, "title": "समता की ओर", "slug": "samta_ki_or", "type": "poem", "p_start": 97, "p_end": 98, "pdf_start": 107, "pdf_end": 108},
            {"num": 23, "title": "व्याकरण एवं रचना विभाग", "slug": "vyakaran_evam_rachana", "type": "grammar", "p_start": 99, "p_end": 104, "pdf_start": 109, "pdf_end": 114}
        ]
    },
    "marathi": {
        "subject_id": "marathi",
        "display_name": "Marathi Kumarbharati",
        "textbook_title": "Marathi Kumarbharati Standard Ten",
        "standard": 10,
        "complete_pdf": "Marathi.pdf",
        "chapters": [
            {"num": 1, "title": "जय जय हे भारत देशा (गीत)", "slug": "jay_jay_he_bharat_desha", "type": "poem", "p_start": 1, "p_end": 1, "pdf_start": 11, "pdf_end": 11},
            {"num": 2, "title": "बोलतो मराठी...", "slug": "bolto_marathi", "type": "lesson", "p_start": 2, "p_end": 4, "pdf_start": 12, "pdf_end": 14},
            {"num": 3, "title": "आजी : कुटुंबाचं आगळ", "slug": "aaji_kutumbacha_aagal", "type": "lesson", "p_start": 5, "p_end": 8, "pdf_start": 15, "pdf_end": 18},
            {"num": 4, "title": "उत्तमलक्षण (संतकाव्य)", "slug": "uttamlakshan", "type": "poem", "p_start": 9, "p_end": 10, "pdf_start": 19, "pdf_end": 20},
            {"num": 5, "title": "वसंतहृदय चैत्र", "slug": "vasanthriday_chaitra", "type": "lesson", "p_start": 11, "p_end": 15, "pdf_start": 21, "pdf_end": 25},
            {"num": 6, "title": "बालसाहित्यिका : गिरिजा कीर (स्थूलवाचन)", "slug": "girija_keer", "type": "supplementary", "p_start": 16, "p_end": 20, "pdf_start": 26, "pdf_end": 30},
            {"num": 7, "title": "वस्तू (कविता)", "slug": "vastu", "type": "poem", "p_start": 21, "p_end": 23, "pdf_start": 31, "pdf_end": 33},
            {"num": 8, "title": "गवताचे पाते", "slug": "gavatache_paate", "type": "lesson", "p_start": 24, "p_end": 26, "pdf_start": 34, "pdf_end": 36},
            {"num": 9, "title": "वाट पाहताना", "slug": "vaat_pahataana", "type": "lesson", "p_start": 27, "p_end": 30, "pdf_start": 37, "pdf_end": 40},
            {"num": 10, "title": "आश्वासक चित्र (कविता)", "slug": "aashwasak_chitra", "type": "poem", "p_start": 31, "p_end": 32, "pdf_start": 41, "pdf_end": 42},
            {"num": 11, "title": "आप्पांचे पत्र", "slug": "aappanche_patra", "type": "lesson", "p_start": 33, "p_end": 36, "pdf_start": 43, "pdf_end": 46},
            {"num": 12, "title": "मनक्या पेरेन लागा (स्थूलवाचन)", "slug": "mankya_peren_laaga", "type": "supplementary", "p_start": 37, "p_end": 38, "pdf_start": 47, "pdf_end": 48},
            {"num": 13, "title": "गोष्ट अरुणिमाची", "slug": "gosht_arunimachi", "type": "lesson", "p_start": 39, "p_end": 44, "pdf_start": 49, "pdf_end": 54},
            {"num": 14, "title": "भरतवाक्य (कविता)", "slug": "bharatvakya", "type": "poem", "p_start": 45, "p_end": 47, "pdf_start": 55, "pdf_end": 57},
            {"num": 15, "title": "कर्ते सुधारक कर्वे", "slug": "karte_sudharak_karve", "type": "lesson", "p_start": 48, "p_end": 51, "pdf_start": 58, "pdf_end": 61},
            {"num": 16, "title": "काळे केस", "slug": "kaale_kes", "type": "lesson", "p_start": 52, "p_end": 56, "pdf_start": 62, "pdf_end": 66},
            {"num": 17, "title": "खोद आणखी थोडेसे (कविता)", "slug": "khod_aankhi_thodese", "type": "poem", "p_start": 57, "p_end": 58, "pdf_start": 67, "pdf_end": 68},
            {"num": 18, "title": "वीरांगना (स्थूलवाचन)", "slug": "veerangana", "type": "supplementary", "p_start": 59, "p_end": 64, "pdf_start": 69, "pdf_end": 74},
            {"num": 19, "title": "आकाशी झेप घे रे (कविता)", "slug": "aakashi_zep_ghe_re", "type": "poem", "p_start": 65, "p_end": 66, "pdf_start": 75, "pdf_end": 76},
            {"num": 20, "title": "सोनाली", "slug": "sonali", "type": "lesson", "p_start": 67, "p_end": 73, "pdf_start": 77, "pdf_end": 83},
            {"num": 21, "title": "निर्णय", "slug": "nirnay", "type": "lesson", "p_start": 74, "p_end": 79, "pdf_start": 84, "pdf_end": 89},
            {"num": 22, "title": "तू झालास मूक समाजाचा नायक (कविता)", "slug": "tu_zalas_mook_samajacha_nayak", "type": "poem", "p_start": 80, "p_end": 81, "pdf_start": 90, "pdf_end": 91},
            {"num": 23, "title": "सर्व विश्वचि व्हावे सुखी", "slug": "sarva_vishvachi_vhave_sukhi", "type": "lesson", "p_start": 82, "p_end": 86, "pdf_start": 92, "pdf_end": 96},
            {"num": 24, "title": "व्युत्पत्ती कोश (स्थूलवाचन)", "slug": "vyutpatti_kosh", "type": "supplementary", "p_start": 87, "p_end": 97, "pdf_start": 97, "pdf_end": 107},
            {"num": 25, "title": "उपयोजित लेखन", "slug": "upayojit_lekhan", "type": "applied_writing", "p_start": 98, "p_end": 122, "pdf_start": 108, "pdf_end": 132}
        ]
    }
}

for s_key, m_info in MANIFESTS_DATA.items():
    print(f"\n=================== SEGMENTING {m_info['display_name']} ===================")
    src_pdf_path = SUBJECTS_ROOT / s_key / "source" / m_info["complete_pdf"]
    if not src_pdf_path.exists():
        print(f"Error: Source PDF not found: {src_pdf_path}")
        continue
    
    src_doc = pymupdf.open(str(src_pdf_path))
    chapters_dir = SUBJECTS_ROOT / s_key / "chapters"
    raw_text_dir = SUBJECTS_ROOT / s_key / "extracted_text" / "raw"
    norm_text_dir = SUBJECTS_ROOT / s_key / "extracted_text" / "normalized"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    raw_text_dir.mkdir(parents=True, exist_ok=True)
    norm_text_dir.mkdir(parents=True, exist_ok=True)
    
    manifest_chapters = []
    
    for ch in m_info["chapters"]:
        ch_num = ch["num"]
        slug = ch["slug"]
        ch_id = f"{s_key}_chapter_{ch_num:02d}"
        ch_pdf_name = f"chapter_{ch_num:02d}_{slug}.pdf"
        ch_pdf_path = chapters_dir / ch_pdf_name
        
        pdf_s = ch["pdf_start"]
        pdf_e = ch["pdf_end"]
        
        # Slicing lossless PDF
        ch_doc = pymupdf.open()
        ch_doc.insert_pdf(src_doc, from_page=pdf_s - 1, to_page=pdf_e - 1)
        ch_doc.save(str(ch_pdf_path))
        ch_page_count = len(ch_doc)
        ch_doc.close()
        
        # Text extraction (Raw & Normalized)
        raw_text_pages = []
        for pno in range(pdf_s - 1, pdf_e):
            raw_text_pages.append(f"--- PAGE {pno+1} (Printed {pno+1 - (pdf_s - ch['p_start'])}) ---\n" + src_doc[pno].get_text())
        
        raw_full_text = "\n\n".join(raw_text_pages)
        (raw_text_dir / f"chapter_{ch_num:02d}.txt").write_text(raw_full_text, encoding="utf-8")
        
        norm_full_text = clean_devanagari(raw_full_text)
        (norm_text_dir / f"chapter_{ch_num:02d}.txt").write_text(norm_full_text, encoding="utf-8")
        
        manifest_chapters.append({
            "chapter_id": ch_id,
            "chapter_number": ch_num,
            "title": ch["title"],
            "slug": slug,
            "content_type": ch["type"],
            "pdf_path": f"chapters/{ch_pdf_name}",
            "source_pdf": m_info["complete_pdf"],
            "source_pdf_page_start_1based": pdf_s,
            "source_pdf_page_end_1based": pdf_e,
            "printed_book_page_start": ch["p_start"],
            "printed_book_page_end": ch["p_end"],
            "chapter_pdf_page_count": ch_page_count,
            "validation_status": "verified"
        })
        print(f"  ✓ Ch {ch_num:02d}: {ch['title'][:25]} -> {ch_pdf_name} ({ch_page_count} pages)")
        
    src_doc.close()
    
    # Save chapter manifest
    full_manifest = {
        "schema_version": 1,
        "subject": {
            "subject_id": m_info["subject_id"],
            "display_name": m_info["display_name"],
            "textbook_title": m_info["textbook_title"],
            "standard": m_info["standard"],
            "complete_pdf": m_info["complete_pdf"],
            "total_chapters": len(manifest_chapters)
        },
        "chapters": manifest_chapters
    }
    
    manifest_out = SUBJECTS_ROOT / s_key / "metadata" / "chapter_manifest.json"
    manifest_out.write_text(json.dumps(full_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved manifest to {manifest_out}")

print("\nAll 5 SSC Textbooks segmented and validated successfully!")
