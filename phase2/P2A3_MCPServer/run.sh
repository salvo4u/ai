#!/usr/bin/env bash
# Helper for the common commands. Uses only the standard library except for
# `serve`, which needs FastAPI + uvicorn (see requirements.txt).
set -e
cd "$(dirname "$0")"
export PYTHONPATH="$PWD"

case "${1:-demo}" in
  demo)   python3 demo.py ;;                                  # in-process, stdlib only
  stdio)  shift; python3 -m mcp_server.stdio_server "${1:-key-analyst}" ;;
  http)   python3 tests/http_smoke_test.py ;;                 # stdlib HTTP proof
  serve)  uvicorn mcp_server.app:app --host 127.0.0.1 --port 8000 ;;  # FastAPI
  *)      echo "usage: ./run.sh [demo|stdio|http|serve]" ;;
esac
