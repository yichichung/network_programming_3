echo "Starting Game Store System Servers..."
echo "======================================"
echo ""

# Check and kill processes using our ports
echo "Checking for existing servers on ports 8000, 8001, 8002..."
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "Port 8000 is in use. Killing existing process..."
    lsof -ti:8000 | xargs kill -9 2>/dev/null || true
    sleep 1
fi

if lsof -Pi :8001 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "Port 8001 is in use. Killing existing process..."
    lsof -ti:8001 | xargs kill -9 2>/dev/null || true
    sleep 1
fi

if lsof -Pi :8002 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "Port 8002 is in use. Killing existing process..."
    lsof -ti:8002 | xargs kill -9 2>/dev/null || true
    sleep 1
fi

echo "All ports cleared."
echo ""

# Populate pre-installed games BEFORE starting servers
echo "Populating pre-installed games..."
cd "$(dirname "$0")/.." || exit
python3 scripts/populate_preinstalled_games.py > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✓ Pre-installed games ready (puzzle, guess_num)"
else
    echo "⚠ Warning: Failed to populate games (may already exist)"
fi
echo ""

cd "$(dirname "$0")/../server" || exit
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 not found"
    exit 1
fi

# Start Data Server FIRST (localhost only for security)
echo "Starting Data Server on port 8000 (localhost only)..."
python3 data_server.py --host 127.0.0.1 --port 8000 &
DATA_PID=$!
echo "Data Server PID: $DATA_PID"

# Give it time to initialize database
sleep 2

echo "Starting Developer Server on port 8001..."
python3 developer_server.py --host 0.0.0.0 --port 8001 &
DEV_PID=$!
echo "Developer Server PID: $DEV_PID"

# Give it a moment to start
sleep 1

echo "Starting Lobby Server on port 8002..."
python3 lobby_server.py --host 0.0.0.0 --port 8002 &
LOBBY_PID=$!
echo "Lobby Server PID: $LOBBY_PID"

# Give servers a moment to initialize
sleep 1

echo ""
echo "======================================"
echo "All servers started!"
echo "======================================"
echo ""
echo "Data Server:      localhost:8000 (PID: $DATA_PID) [localhost only]"
echo "Developer Server: localhost:8001 (PID: $DEV_PID)"
echo "Lobby Server:     localhost:8002 (PID: $LOBBY_PID)"
echo ""
echo "To stop servers:"
echo "  kill $DATA_PID $DEV_PID $LOBBY_PID"
echo ""
echo "Or use: pkill -f 'python3.*_server.py'"
echo ""

# Save PIDs to file
echo "$DATA_PID" > /tmp/game_store_data.pid
echo "$DEV_PID" > /tmp/game_store_dev.pid
echo "$LOBBY_PID" > /tmp/game_store_lobby.pid

# Wait for user interrupt
echo "Press Ctrl+C to stop all servers..."
wait