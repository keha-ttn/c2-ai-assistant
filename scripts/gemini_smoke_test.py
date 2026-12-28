#!/usr/bin/env python3
"""Verify GEMINI_API_KEY can reach the Gemini API (run from repository root).

    cd backend && uv run python ../scripts/gemini_smoke_test.py

Reads GEMINI_API_KEY from the environment first, then from backend/.env
(same as the FastAPI app — a plain .env file is not loaded into the shell).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _load_dotenv_fallback() -> None:
    """Populate os.environ from backend/.env when vars are not already set."""
    backend_root = Path(__file__).resolve().parents[1] / "backend"
    env_path = backend_root / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def main() -> int:
    _load_dotenv_fallback()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(
            "GEMINI_API_KEY is not set. Add it to backend/.env "
            "(see backend/.env.example).",
            file=sys.stderr,
        )
        return 1
    if not api_key.startswith(("AIza", "AQ.")):
        print(
            "Warning: unexpected key format. Create an API key at "
            "https://aistudio.google.com/apikey if verification fails.",
            file=sys.stderr,
        )
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    try:
        from google import genai
    except ImportError:
        print("Install deps: cd backend && uv sync", file=sys.stderr)
        return 1

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents="Reply with exactly: OK",
        )
    except Exception as exc:  # noqa: BLE001 — surface API errors to the user
        print(f"Gemini API call failed: {exc}", file=sys.stderr)
        return 1

    text = (response.text or "").strip()
    print(f"Model: {model}")
    print(f"Response: {text[:200]}")
    return 0 if text else 1


if __name__ == "__main__":
    raise SystemExit(main())