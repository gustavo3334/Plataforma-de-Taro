#!/bin/bash
set -e
cd "$(dirname "$0")"
chmod +x scripts/start-app-mac.sh
exec ./scripts/start-app-mac.sh
