#!/usr/bin/env python3
"""
Entrypoint shim for ModelScope Studio / Hugging Face Spaces / PaaS platforms
that expect a root `app.py` listening on 0.0.0.0:7860.
"""

from __future__ import annotations

import os

os.environ.setdefault("HOST", "0.0.0.0")
os.environ.setdefault("PORT", "7860")
os.environ.setdefault("ALLOW_IFRAME", "1")

from backend.server import main


if __name__ == "__main__":
    main()
