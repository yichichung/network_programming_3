#!/bin/bash
# Stop all Game Store System servers

echo "Stopping Game Store System Servers..."

# Stop by PID files if they exist (stop in reverse order)
if [ -f /tmp/game_store_lobby.pid ]; then
    LOBBY_PID=$(cat /tmp/game_store_lobby.pid)
    kill $LOBBY_PID 2>/dev/null && echo "Stopped Lobby Server (PID: $LOBBY_PID)"
    rm /tmp/game_store_lobby.pid
fi

if [ -f /tmp/game_store_dev.pid ]; then
    DEV_PID=$(cat /tmp/game_store_dev.pid)
    kill $DEV_PID 2>/dev/null && echo "Stopped Developer Server (PID: $DEV_PID)"
    rm /tmp/game_store_dev.pid
fi

if [ -f /tmp/game_store_data.pid ]; then
    DATA_PID=$(cat /tmp/game_store_data.pid)
    kill $DATA_PID 2>/dev/null && echo "Stopped Data Server (PID: $DATA_PID)"
    rm /tmp/game_store_data.pid
fi

# Fallback: kill by process name
pkill -f 'python3.*_server.py' 2>/dev/null

# Also kill by port to be extra sure
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "Cleaning up port 8000..."
    lsof -ti:8000 | xargs kill -9 2>/dev/null || true
fi

if lsof -Pi :8001 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "Cleaning up port 8001..."
    lsof -ti:8001 | xargs kill -9 2>/dev/null || true
fi

if lsof -Pi :8002 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "Cleaning up port 8002..."
    lsof -ti:8002 | xargs kill -9 2>/dev/null || true
fi

echo "All servers stopped and ports cleared."
