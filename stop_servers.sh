#!/bin/bash

# Stop script for Game Store System
# This script stops all running servers

echo "================================================"
echo "  Game Store System - Stopping Servers"
echo "================================================"
echo ""

cd "$(dirname "$0")"

# Check if PID file exists
if [ -f "server/.server_pids" ]; then
    echo "Reading server PIDs from file..."
    while read pid; do
        if ps -p $pid > /dev/null 2>&1; then
            echo "Killing process $pid..."
            kill $pid 2>/dev/null || true
        fi
    done < server/.server_pids
    rm server/.server_pids
    echo "✓ Servers stopped from PID file"
    echo ""
fi

# Also kill by port (fallback)
echo "Checking for any remaining servers by port..."
for port in 8000 8002; do
    pid=$(lsof -ti :$port 2>/dev/null || true)
    if [ -n "$pid" ]; then
        echo "Killing process on port $port (PID: $pid)..."
        kill -9 $pid 2>/dev/null || true
    fi
done

echo ""
echo "✓ All servers stopped"
