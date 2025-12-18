#!/bin/bash

# Startup script for Game Store System
# This script starts all servers in the correct order:
# 1. Database Server (must start first)
# 2. Lobby Server (connects to DB, handles both players AND developers)

set -e

echo "================================================"
echo "  Game Store System - Server Startup"
echo "================================================"
echo ""

# Change to server directory
cd "$(dirname "$0")/server"

# Function to check if a port is in use
check_port() {
    lsof -i :$1 >/dev/null 2>&1
}

# Kill any existing servers
echo "Checking for existing servers..."
for port in 8000 8002; do
    if check_port $port; then
        echo "⚠ Port $port is already in use. Killing existing process..."
        lsof -ti :$port | xargs kill -9 2>/dev/null || true
        sleep 1
    fi
done

echo "✓ All ports are clear"
echo ""

# Start Database Server
echo "Starting Database Server (port 8000)..."
python3 data_server.py --host 127.0.0.1 --port 8000 &
DB_PID=$!
sleep 2

# Check if DB server started successfully
if ! check_port 8000; then
    echo "✗ Failed to start Database Server"
    exit 1
fi
echo "✓ Database Server started (PID: $DB_PID)"
echo ""

# Start Lobby Server (handles both players and developers)
echo "Starting Lobby Server (port 8002)..."
python3 lobby_server.py --host 0.0.0.0 --port 8002 --db-host 127.0.0.1 --db-port 8000 &
LOBBY_PID=$!
sleep 2

# Check if Lobby server started successfully
if ! check_port 8002; then
    echo "✗ Failed to start Lobby Server"
    kill $DB_PID 2>/dev/null || true
    exit 1
fi
echo "✓ Lobby Server started (PID: $LOBBY_PID)"
echo ""

echo "================================================"
echo "  All servers are running!"
echo "================================================"
echo ""
echo "Server Status:"
echo "  - Database Server: 127.0.0.1:8000 (PID: $DB_PID)"
echo "  - Lobby Server:    0.0.0.0:8002   (PID: $LOBBY_PID)"
echo ""
echo "Architecture:"
echo "  Developer Client ──┐"
echo "                     ├──→ Lobby Server (8002) ──→ Database Server (8000)"
echo "  Player Client ─────┘"
echo ""
echo "✅ Both players AND developers connect to the SAME Lobby Server!"
echo "✅ Only the Lobby Server can access the Database (no direct client access)"
echo ""
echo "To stop all servers, run: ./stop_servers.sh"
echo "Or press Ctrl+C to stop this script (servers will continue running)"
echo ""

# Save PIDs to file for cleanup script
echo "$DB_PID" > .server_pids
echo "$LOBBY_PID" >> .server_pids

# Wait for user interrupt
echo "Press Ctrl+C to stop monitoring (servers will keep running)..."
wait
