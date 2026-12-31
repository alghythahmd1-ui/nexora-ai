"""Vercel entry point: exposes the FastAPI app as a serverless function.

Vercel's Python runtime detects ASGI apps in `api/` automatically; `vercel.json`
routes every path here so the backend's own routes (/health, /api/agent/run)
answer as they do locally.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.main import app  # noqa: E402,F401  (re-exported for the runtime)

__all__ = ["app"]
