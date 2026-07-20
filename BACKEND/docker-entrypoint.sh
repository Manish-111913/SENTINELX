#!/bin/sh
# BACKEND.md §9 local-run order: migrate -> seed -> serve. Training is a
# separate, explicit step (`docker compose exec backend python train.py ...`)
# since it needs a real dataset that can't be baked into the image.
set -e

alembic upgrade head
python -m app.seed

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
