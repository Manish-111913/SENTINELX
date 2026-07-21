"""FastAPI app entrypoint. Startup, routers. See BACKEND.md §1, §9."""
import os

# Must be set before the FIRST `import tensorflow` anywhere in the process —
# see train.py's matching comment. This app never imports tensorflow directly,
# but rag.py's sentence-transformers dependency pulls in tf_keras transitively
# at startup (ensure_index()), and detection.py loads a model trained by
# train.py under real Keras 3; without this they'd redirect to different,
# incompatible Keras implementations.
os.environ.setdefault("TF_USE_LEGACY_KERAS", "0")

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import SessionLocal
from app.routers import actions as actions_router
from app.routers import admin as admin_router
from app.routers import alerts as alerts_router
from app.routers import audit as audit_router
from app.routers import auth as auth_router
from app.routers import experiments as experiments_router
from app.routers import incidents as incidents_router
from app.routers import narratives as narratives_router
from app.routers import stream as stream_router
from app.routers import threat_techniques as threat_techniques_router
from app.routers import v2_adversarial as v2_adversarial_router
from app.routers import v2_multiagent as v2_multiagent_router
from app.routers import v2_recourse as v2_recourse_router
from app.routers import v2_dataset as v2_dataset_router
from app.routers import v2_rl as v2_rl_router
from app.routers import v2_study as v2_study_router
from app.services import rag, xpe
from app.services.detection import artifacts_ready
from app.services.ws_manager import manager as ws_manager

logger = logging.getLogger("sentinelx")
settings = get_settings()


async def _ttl_expiry_loop() -> None:
    """IPS.md §7 background sweep: periodically auto-rolls-back applied
    actions whose TTL has lapsed. Runs the sync DB work off the event loop
    (asyncio.to_thread) since SQLAlchemy's Session here is sync."""
    while True:
        await asyncio.sleep(settings.TTL_CHECK_INTERVAL_SECONDS)
        db = SessionLocal()
        try:
            await asyncio.to_thread(xpe.expire_ttl_actions, db)
        except Exception:
            logger.warning("TTL expiry sweep failed", exc_info=True)
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Bind the running event loop so events.emit() (called from sync pipeline
    # code running in FastAPI's threadpool) can safely schedule a WS broadcast
    # back onto it (app/services/ws_manager.py).
    ws_manager.bind_loop(asyncio.get_running_loop())

    # AI_ENV_SETUP.md §10 wants a fail-fast check; we log instead of crashing so
    # the rest of the platform (auth, health) stays usable before train.py has
    # ever been run. Endpoints that actually need the models raise a clear error
    # at the point of use (services.detection.ArtifactsNotReady).
    if not artifacts_ready():
        logger.warning(
            "Detection artifacts not found in app/ml/artifacts/. Run train.py before "
            "using /experiments/replay or the alert pipeline."
        )
    try:
        # THREAT_INTEL.md §3 / AI_ENV_SETUP.md §5: one-time index build if empty.
        # Soft-fails like the artifacts check above — e.g. no internet on first
        # ever run to download the sentence-transformer — rather than taking
        # down auth/health with it; retrieve() retries this lazily anyway.
        rag.ensure_index()
    except Exception:
        logger.warning("RAG index build failed at startup; will retry on first retrieve().", exc_info=True)

    ttl_task = asyncio.create_task(_ttl_expiry_loop())
    try:
        yield
    finally:
        ttl_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await ttl_task


app = FastAPI(title="SENTINELX", version="0.1.0", lifespan=lifespan)

# The React frontend (Docker nginx on :3000, or `npm run dev` on whatever
# port Vite picks) always fetches the backend directly from the browser at
# http://localhost:8000 (see FRONTEND/src/api.ts) — a different origin, so
# without this every request is blocked by the browser's CORS check before
# it ever reaches a route. Auth is Bearer-token-in-header, not cookies, so a
# permissive origin list carries none of the usual wildcard+credentials risk.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(alerts_router.router)
app.include_router(experiments_router.router)
app.include_router(actions_router.router)
app.include_router(admin_router.router)
app.include_router(admin_router.policies_router)
app.include_router(narratives_router.router)
app.include_router(incidents_router.router)
app.include_router(stream_router.router)
app.include_router(audit_router.router)
app.include_router(threat_techniques_router.router)
app.include_router(v2_adversarial_router.router)
app.include_router(v2_multiagent_router.router)
app.include_router(v2_recourse_router.router)
app.include_router(v2_study_router.router)
app.include_router(v2_rl_router.router)
app.include_router(v2_dataset_router.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/version")
def version() -> dict:
    return {
        "app_version": app.version,
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.OLLAMA_MODEL if settings.LLM_PROVIDER == "ollama" else None,
        "enforcer": settings.ENFORCER,
        "database": settings.DATABASE_URL.split(":")[0],
    }


@app.get("/public/summary")
def public_summary() -> dict:
    """Unauthenticated, safe aggregate counts only (no alert/action detail)
    for the pre-login landing page. Not in BACKEND.md's original route list —
    added because the landing page needs *some* real numbers, not fabricated
    marketing stats, and every other endpoint requires a JWT the landing page
    doesn't have yet."""
    from app.models import Action, Alert, Narrative

    db = SessionLocal()
    try:
        total_detections = db.query(Alert).count()
        narrative_efms = [n.efm for n in db.query(Narrative.efm).filter(Narrative.efm.isnot(None)).all()]
        avg_efm = sum(narrative_efms) / len(narrative_efms) if narrative_efms else 0.0
        actions_taken = db.query(Action).filter(Action.status.in_(["applied", "rolled_back"])).count()
        return {
            "total_detections": total_detections,
            "avg_efm": avg_efm,
            "actions_taken": actions_taken,
        }
    finally:
        db.close()
