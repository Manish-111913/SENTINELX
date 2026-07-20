import uuid

from app.db import Base

__all__ = ["Base", "gen_uuid"]


def gen_uuid() -> str:
    return str(uuid.uuid4())
