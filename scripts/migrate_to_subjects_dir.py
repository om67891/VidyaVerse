import os
import shutil
import json
import hashlib
from pathlib import Path

ROOT = Path(r"c:\Users\spyte\Desktop\ChatBot_POC")
SUBJECTS_ROOT = ROOT / "subjects"

def get_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

def ensure_dirs(subj_path):
    for d in ["source", "chapters", "extracted_text", "metadata", "personas", "embeddings"]:
        (subj_path / d).mkdir(parents=True, exist_ok=True)

print("Starting safe migration to subjects/...")

# 1. HISTORY
hist_path = SUBJECTS_ROOT / "history"
ensure_dirs(hist_path)
if (ROOT / "History" / "History.pdf").exists():
    shutil.copy2(ROOT / "History" / "History.pdf", hist_path / "source" / "History.pdf")
if (ROOT / "History" / "chapters").exists():
    for f in (ROOT / "History" / "chapters").glob("*.pdf"):
        shutil.copy2(f, hist_path / "chapters" / f.name)
if (ROOT / "History" / "metadata" / "chapter_manifest.json").exists():
    shutil.copy2(ROOT / "History" / "metadata" / "chapter_manifest.json", hist_path / "metadata" / "chapter_manifest.json")

# 2. MATHEMATICS
math_path = SUBJECTS_ROOT / "mathematics"
ensure_dirs(math_path)
if (ROOT / "Maths" / "Mathematics.pdf").exists():
    shutil.copy2(ROOT / "Maths" / "Mathematics.pdf", math_path / "source" / "Mathematics.pdf")
if (ROOT / "Maths" / "chapters").exists():
    for f in (ROOT / "Maths" / "chapters").glob("*.pdf"):
        shutil.copy2(f, math_path / "chapters" / f.name)
if (ROOT / "Maths" / "metadata" / "chapter_manifest.json").exists():
    shutil.copy2(ROOT / "Maths" / "metadata" / "chapter_manifest.json", math_path / "metadata" / "chapter_manifest.json")

# 3. ENVIRONMENTAL STUDIES
evs_path = SUBJECTS_ROOT / "environmental_studies"
ensure_dirs(evs_path)
if (ROOT / "Environmental Studies" / "EVS_Complete.pdf").exists():
    shutil.copy2(ROOT / "Environmental Studies" / "EVS_Complete.pdf", evs_path / "source" / "EVS_Complete.pdf")
if (ROOT / "Environmental Studies" / "chapters").exists():
    for f in (ROOT / "Environmental Studies" / "chapters").glob("*.pdf"):
        shutil.copy2(f, evs_path / "chapters" / f.name)
if (ROOT / "Environmental Studies" / "metadata" / "chapter_manifest.json").exists():
    shutil.copy2(ROOT / "Environmental Studies" / "metadata" / "chapter_manifest.json", evs_path / "metadata" / "chapter_manifest.json")

# 4. SSC SUBJECTS (Source PDFs)
ssc_map = {
    "Geography.pdf": ("geography", "Geography.pdf"),
    "Science-1.pdf": ("science_1", "Science-1.pdf"),
    "Science-2.pdf": ("science_2", "Science-2.pdf"),
    "Hindi.pdf": ("hindi", "Hindi.pdf"),
    "Marathi.pdf": ("marathi", "Marathi.pdf"),
}
for ssc_file, (s_dir, dst_name) in ssc_map.items():
    s_path = SUBJECTS_ROOT / s_dir
    ensure_dirs(s_path)
    src_f = ROOT / "SSC Subjects" / ssc_file
    if src_f.exists():
        shutil.copy2(src_f, s_path / "source" / dst_name)

# 5. PERSONAS MIGRATION
personas_src = ROOT / "personas"
if (personas_src / "history").exists():
    for p_dir in (personas_src / "history").iterdir():
        if p_dir.is_dir():
            dst = hist_path / "personas" / p_dir.name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(p_dir, dst)
if (personas_src / "mathematics").exists():
    for p_dir in (personas_src / "mathematics").iterdir():
        if p_dir.is_dir():
            dst = math_path / "personas" / p_dir.name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(p_dir, dst)
if (personas_src / "evs").exists():
    for p_dir in (personas_src / "evs").iterdir():
        if p_dir.is_dir():
            dst = evs_path / "personas" / p_dir.name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(p_dir, dst)

# 6. SUBJECT CONFIGS
configs = {
    "history": {
        "subject_id": "history",
        "display_name": "History (Shivachhatrapati)",
        "standard": 4,
        "board": "Maharashtra State Board",
        "medium": "English",
        "source_document": "History.pdf",
        "default_general_tutor": "jijamata",
        "collection_name": "history_master",
        "total_chapters": 18
    },
    "mathematics": {
        "subject_id": "mathematics",
        "display_name": "Mathematics Part II (Geometry)",
        "standard": 10,
        "board": "Maharashtra State Board",
        "medium": "English",
        "source_document": "Mathematics.pdf",
        "default_general_tutor": "math_tutor",
        "collection_name": "mathematics_master",
        "total_chapters": 7
    },
    "environmental_studies": {
        "subject_id": "environmental_studies",
        "display_name": "Environmental Studies Part 2 (How We Came to Be)",
        "standard": 5,
        "board": "Maharashtra State Board",
        "medium": "English",
        "source_document": "EVS_Complete.pdf",
        "default_general_tutor": "evs_tutor",
        "collection_name": "class5_evs_chapters",
        "total_chapters": 10
    },
    "geography": {
        "subject_id": "geography",
        "display_name": "Geography",
        "standard": 10,
        "board": "Maharashtra State Board",
        "medium": "English",
        "source_document": "Geography.pdf",
        "default_general_tutor": "geography_guide",
        "collection_name": "geography_master",
        "total_chapters": 9
    },
    "science_1": {
        "subject_id": "science_1",
        "display_name": "Science and Technology Part 1",
        "standard": 10,
        "board": "Maharashtra State Board",
        "medium": "English",
        "source_document": "Science-1.pdf",
        "default_general_tutor": "science1_tutor",
        "collection_name": "science1_master",
        "total_chapters": 10
    },
    "science_2": {
        "subject_id": "science_2",
        "display_name": "Science and Technology Part 2",
        "standard": 10,
        "board": "Maharashtra State Board",
        "medium": "English",
        "source_document": "Science-2.pdf",
        "default_general_tutor": "science2_tutor",
        "collection_name": "science2_master",
        "total_chapters": 10
    },
    "hindi": {
        "subject_id": "hindi",
        "display_name": "Hindi Lokbharti",
        "standard": 10,
        "board": "Maharashtra State Board",
        "medium": "Hindi",
        "source_document": "Hindi.pdf",
        "default_general_tutor": "hindi_tutor",
        "collection_name": "hindi_master",
        "total_chapters": 22
    },
    "marathi": {
        "subject_id": "marathi",
        "display_name": "Marathi Kumarbharati",
        "standard": 10,
        "board": "Maharashtra State Board",
        "medium": "Marathi",
        "source_document": "Marathi.pdf",
        "default_general_tutor": "marathi_tutor",
        "collection_name": "marathi_master",
        "total_chapters": 24
    }
}

for s_id, cfg in configs.items():
    cfg_file = SUBJECTS_ROOT / s_id / "metadata" / "subject_config.json"
    cfg_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    
    # Also write index manifest placeholder
    idx_manifest = {
        "subject_id": s_id,
        "collection_name": cfg["collection_name"],
        "status": "ready" if s_id in ["history", "mathematics", "environmental_studies"] else "pending",
        "vector_store_type": "ChromaDB",
        "embedding_model": "intfloat/multilingual-e5-small"
    }
    (SUBJECTS_ROOT / s_id / "embeddings" / "index_manifest.json").write_text(
        json.dumps(idx_manifest, indent=2), encoding="utf-8"
    )

print("Migration to subjects/ completed successfully!")
for s in configs:
    s_dir = SUBJECTS_ROOT / s
    ch_count = len(list((s_dir / "chapters").glob("*.pdf")))
    src_exists = (s_dir / "source").exists() and len(list((s_dir / "source").glob("*.pdf"))) > 0
    print(f"  [{s}] Source: {src_exists} | Chapters: {ch_count} | Config: True")
