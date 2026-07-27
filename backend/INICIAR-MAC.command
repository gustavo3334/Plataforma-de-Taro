#!/bin/bash
set -e
cd "$(dirname "$0")"
if command -v docker >/dev/null 2>&1; then
  docker compose up --build
else
  ./scripts/start-mac-linux.sh
fi
