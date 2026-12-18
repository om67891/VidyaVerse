"""
VidyaVerse SQLite & VectorStore Backup / Restore Rehearsal Tool.
Usage:
  python scripts/backup_restore.py --backup
  python scripts/backup_restore.py --restore data/backups/<snapshot_dir>
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "vidyaverse.db"
VS_PATH = ROOT / "vectorstore" / "class5_chatbot"
BACKUPS_ROOT = ROOT / "data" / "backups"


def create_backup(label: str | None = None) -> Path:
    stamp = label or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = BACKUPS_ROOT / f"backup_{stamp}"
    dest.mkdir(parents=True, exist_ok=True)

    if DB_PATH.exists():
        # Safe online SQLite backup using sqlite3.Connection.backup()
        src = sqlite3.connect(str(DB_PATH))
        dst = sqlite3.connect(str(dest / "vidyaverse.db"))
        src.backup(dst)
        dst.close()
        src.close()

    if VS_PATH.exists():
        vs_dest = dest / "vectorstore_class5_chatbot"
        if vs_dest.exists():
            shutil.rmtree(vs_dest)
        shutil.copytree(VS_PATH, vs_dest)

    return dest


def restore_backup(snapshot_dir: Path) -> None:
    if not snapshot_dir.exists():
        raise FileNotFoundError(f"Backup directory not found: {snapshot_dir}")
    db_src = snapshot_dir / "vidyaverse.db"
    if db_src.exists():
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(db_src, DB_PATH)
    vs_src = snapshot_dir / "vectorstore_class5_chatbot"
    if vs_src.exists():
        if VS_PATH.exists():
            shutil.rmtree(VS_PATH)
        shutil.copytree(vs_src, VS_PATH)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backup", action="store_true")
    parser.add_argument("--restore", type=str, default=None)
    parser.add_argument("--label", type=str, default=None)
    args = parser.parse_args()

    if args.backup:
        out = create_backup(args.label)
        print(f"Backup completed: {out}")
    elif args.restore:
        restore_backup(Path(args.restore))
        print(f"Restore completed from: {args.restore}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
