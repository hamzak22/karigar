"""Writes docs/openapi.json, the API description the design document refers to.

uv run python scripts/export_openapi.py      # needs no database; run it after an API change
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

# The app reads its settings when imported; these are never used to connect or sign anything.
os.environ["DATABASE_URL"] = "postgresql://unused@localhost/unused"
os.environ["JWT_SECRET"] = "unused-" * 6
from app.main import app  # noqa: E402

OUT = ROOT / "docs/openapi.json"
OUT.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(OUT)
