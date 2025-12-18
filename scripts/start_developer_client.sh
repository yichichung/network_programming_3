#!/bin/bash
# Start Developer Client

cd "$(dirname "$0")/../developer" || exit

echo "Starting Developer Client..."
echo "============================"
echo ""
echo "Server: ${1:-localhost}:${2:-8001}"
echo ""

python3 developer_client.py --host "${1:-localhost}" --port "${2:-8001}"
