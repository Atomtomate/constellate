#!/bin/bash
# usage: run.sh <db> <port>
cd /tmp/t/lean/api; export PYTHONPATH=$PWD/src PATH=/home/user/constellate/api/.venv/bin:$PATH
export CONSTELLATE_DATABASE_URL=sqlite:///$1 CONSTELLATE_OWNER_ID=00000000-0000-7000-8000-000000000001 CONSTELLATE_COOKIE_SECURE=false
export CONSTELLATE_PASSWORD_HASH="$(python -c "from constellate.services import auth;print(auth.hash_password('pw'))")"
python - <<'P'
from constellate.db import engine
from constellate.models import Base
Base.metadata.create_all(engine)
P
exec uvicorn constellate.main:app --port $2 --log-level warning
