import os
import tempfile
from pathlib import Path

import pytest

_tmp_dir = tempfile.mkdtemp(prefix="sentinelx_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test.db').as_posix()}"
os.environ["JWT_SECRET"] = "test-secret"
# v2 W3: ENABLE_COUNTERFACTUALS defaults to False (v1 behavior) in config.py,
# same as the deployed docker-compose.yml turning it on for real — tests run
# against the feature-enabled state so they exercise the real code path; the
# flag's own off-switch is covered separately by a test that overrides this.
os.environ.setdefault("ENABLE_COUNTERFACTUALS", "true")
# See train.py's matching comment: must be set before the first `import
# tensorflow` anywhere in the process, or tf_keras (pulled in transitively by
# rag.py's sentence-transformers dependency) silently redirects tf.keras to
# an incompatible Keras implementation partway through the test session.
os.environ.setdefault("TF_USE_LEGACY_KERAS", "0")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    # Must enter as a context manager so the `lifespan` handler actually runs
    # (TestClient(app) alone never fires startup/shutdown) — needed so
    # ws_manager.bind_loop() runs and WS /stream broadcasts actually work in
    # tests, not just under a real uvicorn server.
    with TestClient(app) as c:
        yield c


class NullLLMClient:
    """Instant-fail LLM stub (raises the same exception type narrate.py
    already handles as a real network failure) for tests that don't care
    about narration content — this sandbox has *something* listening on
    Ollama's port that takes ~2s to 404 per call, which adds up fast across
    replay-heavy tests that don't otherwise inject a fake client."""

    provider_name = "null"
    model_name = "null"

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        raise httpx.ConnectError("NullLLMClient: no LLM available in tests")
