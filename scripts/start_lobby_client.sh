#!/bin/bash
# Start Lobby Client

cd "$(dirname "$0")/../player" || exit

echo "Starting Lobby Client..."
echo "========================"
echo ""
echo "Server: ${1:-localhost}:${2:-8002}"
echo ""

python3 lobby_client.py --host "${1:-localhost}" --port "${2:-8002}"
