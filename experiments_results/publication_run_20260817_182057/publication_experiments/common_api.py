"""Shared helper: authenticated calls against the running SENTILEX API for
this publication run. Not application code -- a standalone experiment
utility.
"""
from __future__ import annotations

from pathlib import Path

import requests

RUN_DIR = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8000"


def token() -> str:
    return (RUN_DIR / "logs" / "admin_token.txt").read_text(encoding="utf-8").strip()


def get(path: str, **params) -> requests.Response:
    return requests.get(f"{BASE_URL}{path}", headers={"Authorization": f"Bearer {token()}"}, params=params, timeout=3600)


def post(path: str, json_body: dict | None = None) -> requests.Response:
    return requests.post(f"{BASE_URL}{path}", headers={"Authorization": f"Bearer {token()}"}, json=json_body or {}, timeout=3600)
