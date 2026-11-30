import sys
sys.path.insert(0, r"c:\Users\spyte\Desktop\ChatBot_POC")

import os
import json
import chromadb
from pathlib import Path
from backend.services.indexing import get_embedding_model
from backend.config import settings

ROOT = Path(r"c:\Users\spyte\Desktop\ChatBot_POC")
SUBJECTS_ROOT = ROOT / "subjects"
PERSIST_PATH = str(settings.vectorstore_path)

def chunk_text(text: str, max_words: int = 120, overlap: int = 20) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i:i + max_words])
        if chunk.strip():
            chunks.append(chunk)
        i += (max_words - overlap)
    return chunks

def index_subject(subject_id: str, collection_name: str, client: chromadb.PersistentClient, model):
    print(f"\n=================== INDEXING SUBJECT: {subject_id} -> {collection_name} ===================")
    manifest_path = SUBJECTS_ROOT / subject_id / "metadata" / "chapter_manifest.json"
    if not manifest_path.exists():
        print(f"Manifest not found for {subject_id}")
        return
    
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    collection = client.get_or_create_collection(name=collection_name, metadata={"hnsw:space": "cosine"})
    
    existing_count = collection.count()
    if existing_count > 0:
        print(f"Collection '{collection_name}' already contains {existing_count} chunks. Validating...")
        res = collection.peek(limit=1)
        print("Sample metadata:", res["metadatas"][0] if res["metadatas"] else "None")
        return existing_count
    
    all_ids = []
    all_texts = []
    all_metas = []
    
    norm_text_dir = SUBJECTS_ROOT / subject_id / "extracted_text" / "normalized"
    
    for ch in manifest["chapters"]:
        ch_num = ch["chapter_number"]
        ch_id = ch["chapter_id"]
        title = ch["title"]
        src_doc = ch["source_pdf"]
        pdf_s = ch["source_pdf_page_start_1based"]
        p_s = ch["printed_book_page_start"]
        c_type = ch.get("content_type", "lesson")
        
        text_file = norm_text_dir / f"chapter_{ch_num:02d}.txt"
        if not text_file.exists():
            continue
            
        full_text = text_file.read_text(encoding="utf-8")
        # Split by page marker
        page_blocks = re_split_pages(full_text, pdf_s, p_s)
        
        chunk_idx = 0
        for pdf_p, book_p, p_text in page_blocks:
            chunks = chunk_text(p_text)
            for c in chunks:
                chunk_id = f"{subject_id.upper()[:4]}_CH{ch_num:02d}_P{pdf_p:02d}_C{chunk_idx:02d}"
                all_ids.append(chunk_id)
                all_texts.append(f"passage: {c}")
                all_metas.append({
                    "subject_id": subject_id,
                    "chapter_id": ch_id,
                    "chapter_number": ch_num,
                    "chapter_title": title,
                    "content_type": c_type,
                    "source_document": src_doc,
                    "pdf_page": pdf_p,
                    "book_page": book_p,
                    "chunk_id": chunk_id,
                    "chunk_index": chunk_idx
                })
                chunk_idx += 1
                
    print(f"Generated {len(all_ids)} chunks for {subject_id}. Generating embeddings in batches...")
    
    # Batch embedding to respect RAM
    BATCH_SIZE = 64
    for b in range(0, len(all_ids), BATCH_SIZE):
        b_ids = all_ids[b:b+BATCH_SIZE]
        b_texts = all_texts[b:b+BATCH_SIZE]
        b_metas = all_metas[b:b+BATCH_SIZE]
        
        vectors = model.encode(b_texts, normalize_embeddings=True).tolist()
        
        # Clean passages without 'passage: ' prefix for document storage
        raw_docs = [t[9:] for t in b_texts]
        collection.add(
            ids=b_ids,
            documents=raw_docs,
            metadatas=b_metas,
            embeddings=vectors
        )
        print(f"  Indexed batch {b//BATCH_SIZE + 1} / {(len(all_ids) + BATCH_SIZE - 1)//BATCH_SIZE} ({len(b_ids)} items)")
        
    final_count = collection.count()
    print(f"✓ Finished indexing {subject_id}: {final_count} chunks in '{collection_name}'")
    return final_count

def re_split_pages(full_text, default_pdf_s, default_p_s):
    """Parses PAGE markers if present, or returns text as single page."""
    import re
    blocks = []
    parts = re.split(r"--- PAGE (\d+) \(Printed (-?\d+)\) ---", full_text)
    if len(parts) > 1:
        # parts[0] is preamble before first marker
        for i in range(1, len(parts), 3):
            pdf_p = int(parts[i])
            book_p = int(parts[i+1])
            p_text = parts[i+2].strip()
            if p_text:
                blocks.append((pdf_p, book_p, p_text))
    else:
        blocks.append((default_pdf_s, default_p_s, full_text))
    return blocks

if __name__ == "__main__":
    client = chromadb.PersistentClient(path=PERSIST_PATH)
    model = get_embedding_model()
    
    subjects_to_index = [
        ("geography", "geography_master"),
        ("science_1", "science1_master"),
        ("science_2", "science2_master"),
        ("hindi", "hindi_master"),
        ("marathi", "marathi_master")
    ]
    
    results = {}
    for s_id, col_name in subjects_to_index:
        cnt = index_subject(s_id, col_name, client, model)
        results[s_id] = cnt
        
    print("\n=================== ALL SSC SUBJECTS INDEXED ===================")
    for s_id, cnt in results.items():
        print(f"  {s_id}: {cnt} chunks")
