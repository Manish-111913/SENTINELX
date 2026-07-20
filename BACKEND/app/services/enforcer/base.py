"""Enforcer interface (BACKEND.md §1) — pluggable so production swaps in an
iptables/cloud connector without touching xpe.py (Roadmap §7 local->prod)."""
from __future__ import annotations

from typing import Protocol

from sqlalchemy.orm import Session

from app.models import Action


class Enforcer(Protocol):
    def apply(self, db: Session, action: Action) -> None: ...
    def rollback(self, db: Session, action: Action) -> None: ...
