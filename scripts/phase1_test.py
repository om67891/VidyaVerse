"""Run the selected unittest(s) with disposable copies of the installed app data."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path[:0] = [str(root),str(root/"tests")]
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", OMP_NUM_THREADS="2",
                  GROQ_API_KEY="", GROQ_MODEL="", ANONYMIZED_TELEMETRY="False")
from backend.config import settings

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    sandbox=Path(tmp)
    with sqlite3.connect(f"file:{settings.database_path.as_posix()}?mode=ro",uri=True) as src, sqlite3.connect(sandbox/"test.db") as dst:
        src.backup(dst)
    src.close()
    dst.close()
    shutil.copytree(settings.vectorstore_path,sandbox/"vectors")
    settings.database_path=sandbox/"test.db"
    settings.vectorstore_path=sandbox/"vectors"
    settings.media_dir=sandbox/"media"
    settings.upload_dir=sandbox/"uploads"
    loader=unittest.TestLoader()
    suite=loader.loadTestsFromNames(sys.argv[1:]) if sys.argv[1:] else loader.discover("tests")
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())
