"""Check the private master against installed books. No network, indexing or approvals."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.services.standard4.reader import MASTER, PUBLIC, AUDIO, validate, questions, media, revision
from backend.config import settings


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def words(text):
    return set(re.findall("[a-z]{4,}", text.lower()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=MASTER)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    raw = args.source.read_bytes()
    books = validate(json.loads(raw))
    require(not MASTER.exists() or json.loads(MASTER.read_bytes()) == json.loads(raw),
            "Master differs. Preserve this version and review changes before replacement.")
    manifest = json.loads(settings.std4_manifest_path.read_bytes())
    base = settings.std4_textbooks_dir
    sources = {}
    for book in manifest["subjects"]:
        pdf = base / (book["subject_key"] + ".pdf")
        require(digest(pdf) == book["checksum"], pdf)
        with pymupdf.open(pdf) as doc:
            for c in book["chapters"]:
                key = c["chapter_id"]
                start, end = (c[f"source_pdf_page_{k}_1based"] for k in ("start", "end"))
                require(key not in sources and 1 <= start <= end <= len(doc), key)
                with pymupdf.open(base / "chapters" / (key + ".pdf")) as split:
                    require(len(split) == end - start + 1, key)
                    for i, page in enumerate(split):
                        require(page.read_contents() == doc[start - 1 + i].read_contents(), key)
                sources[key] = (book["checksum"], c)
    require(len(sources) == 108 and len(manifest["subjects"]) == 5, "Incomplete syllabus")
    scenes, missing, visuals, checks = [], [], set(), 0
    for key, chapter in books.items():
        checksum, meta = sources[key]
        pages = json.loads((base / "extracted_chapters" / (key + ".json")).read_bytes())["pages"]
        checks += len(chapter["checkpoints"])
        quiz = questions(chapter)
        require(len(quiz) == 10 and len({q["prompt"] for q in quiz}) == 10, key)
        for q in quiz:
            require(len(set(q["options"])) == 4 and
                    q["options"][q["correct_index"]] in q["explanation"].lower(), q["question_id"])
        for scene in chapter["scenes"]:
            sid = scene["id"]
            tokens = words(scene["narration"])
            page = max(pages, key=lambda p: len(tokens & words(p["text"])))
            row = dict(scene=sid, revision=revision(chapter), source_sha256=checksum,
                       candidate_pdf_page=page["pdf_page"], candidate_printed_page=page["printed_page"],
                       matching_words=sorted(tokens & words(page["text"])), review="pending",
                       image_origin="handoff" if sid == "history_chapter_01_s01" else "AI draft",
                       voice="Microsoft Zira Desktop", image_brief=scene["image_brief"])
            for suffix in (".webp", "-thumb.webp"):
                path = PUBLIC / (sid + suffix)
                if not path.exists():
                    missing.append(path.name)
                    continue
                with Image.open(path) as im:
                    im.load()
                    require(im.format == "WEBP", path)
                if suffix == ".webp":
                    h = digest(path)
                    require(h not in visuals, path)
                    visuals.add(h)
                    row["image_sha256"] = h
            audio = media(scene)
            if audio["audio"]:
                row.update(audio_sha256=digest(AUDIO / (sid + ".wav")), duration_ms=audio["ends"][-1])
            else:
                missing.append(sid + ".wav or timings")
            scenes.append(row)
    require(len(scenes) == 144 and checks == 36, "Incomplete baseline")
    if not args.dry_run:
        if not MASTER.exists():
            MASTER.parent.mkdir(exist_ok=True, parents=True)
            with MASTER.open("xb") as dest:
                dest.write(raw)
        report = ROOT / "data/production-review.json"
        report.with_suffix(".tmp").write_text(json.dumps(dict(scenes=scenes, missing=missing),
                                                          ensure_ascii=False, indent=2), encoding="utf8")
        report.with_suffix(".tmp").replace(report)
    print(f"{len(sources)} splits, {len(books)} lessons, {len(scenes)} scenes, {checks} checks, "
          f"{len(visuals)} images, {sum('duration_ms' in s for s in scenes)} timed audio, "
          f"{len(missing)} missing assets. Editorial review pending.")
    return int(bool(missing))


if __name__ == "__main__":
    sys.exit(main())
