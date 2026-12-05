#!/bin/sh
# Start Snaplogo Quote Studio. Usage: ./start.sh   (then open http://localhost:8787)
cd "$(dirname "$0")"
exec python3 backend/server.py
