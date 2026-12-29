#!/usr/bin/env bash
set -eu
umask 077
cd "$(dirname "$0")/.."
if [ ! -e .env ]; then python setup_keys.py; fi
port=8201
if curl -fsS "http://127.0.0.1:$port/health" >/dev/null 2>&1; then exit 0; fi
export MODEL="" DATABASE_URL="sqlite:///v2.db" DEMO_SEED=1
nohup python -m uvicorn main:app --host 127.0.0.1 --port "$port" >"/tmp/toolpoison-lab.log" 2>&1 </dev/null &
pid=$!
for n in {1..45}; do
  if curl -fsS "http://127.0.0.1:$port/health" >/dev/null 2>&1; then
    echo "Open private port $port and use a role token from .env"
    exit 0
  fi
  kill -0 "$pid" 2>/dev/null || break
  sleep 2
done
echo "Check /tmp/toolpoison-lab.log for startup errors" >&2
exit 1
