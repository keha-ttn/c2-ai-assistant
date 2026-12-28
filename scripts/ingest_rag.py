#!/usr/bin/env python3
"""Ingest the C2 RAG knowledge pack into Chroma (idempotent).

    cd backend && uv run python ../scripts/ingest_rag.py
    cd backend && uv run python ../scripts/ingest_rag.py --force
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest support assistant knowledge pack")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Clear and re-embed all chunks",
    )
    args = parser.parse_args()

    from app.rag.ingest import ingest_knowledge_base

    count = ingest_knowledge_base(force=args.force)
    print(f"Ingest complete: {count} chunks in vector store.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())