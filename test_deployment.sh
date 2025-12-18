#!/bin/bash
# Test script to verify deployment readiness

echo "======================================"
echo "Deployment Readiness Check"
echo "======================================"
echo ""

# Check if servers are configured correctly
echo "1. Checking server configuration..."

# Check lobby_server.py binding
if grep -q "host='0.0.0.0'" server/lobby_server.py; then
    echo "   ✓ Lobby server configured to accept external connections (0.0.0.0)"
else
    echo "   ✗ Warning: Lobby server may not accept external connections"
fi

# Check data_server.py binding
if grep -q "host='127.0.0.1'" server/data_server.py || grep -q 'localhost' server/data_server.py; then
    echo "   ✓ Data server configured for localhost only (secure)"
else
    echo "   ⚠ Warning: Check data server binding"
fi

echo ""
echo "2. Checking client configuration..."

# Check if clients support --host argument
if grep -q "parser.add_argument('--host'" developer/developer_client.py; then
    echo "   ✓ Developer client supports --host argument"
else
    echo "   ✗ Developer client missing --host argument support"
fi

if grep -q "parser.add_argument('--host'" player/lobby_client.py; then
    echo "   ✓ Lobby client supports --host argument"
else
    echo "   ✗ Lobby client missing --host argument support"
fi

echo ""
echo "3. Checking game server configuration..."

# Check if game servers bind to 0.0.0.0
game_servers_ok=true
for game_server in developer/games/*/game_server.py; do
    if [ -f "$game_server" ]; then
        game_name=$(basename $(dirname "$game_server"))
        if grep -q "bind(('0.0.0.0'" "$game_server"; then
            echo "   ✓ $game_name: Configured for external connections"
        else
            echo "   ⚠ $game_name: May not accept external connections"
            game_servers_ok=false
        fi
    fi
done

echo ""
echo "4. Checking startup scripts..."

if [ -f "start_servers.sh" ] && [ -x "start_servers.sh" ]; then
    echo "   ✓ start_servers.sh exists and is executable"
else
    echo "   ✗ start_servers.sh missing or not executable"
fi

if [ -f "stop_servers.sh" ] && [ -x "stop_servers.sh" ]; then
    echo "   ✓ stop_servers.sh exists and is executable"
else
    echo "   ✗ stop_servers.sh missing or not executable"
fi

echo ""
echo "5. Checking documentation..."

if [ -f "README.md" ]; then
    echo "   ✓ README.md exists"
    if grep -q "NYCU\|140.113.17" README.md; then
        echo "   ✓ README contains NYCU deployment info"
    fi
else
    echo "   ✗ README.md missing"
fi

if [ -f "DEPLOYMENT_GUIDE.md" ]; then
    echo "   ✓ DEPLOYMENT_GUIDE.md exists"
else
    echo "   ⚠ DEPLOYMENT_GUIDE.md not found"
fi

echo ""
echo "6. Checking directory structure..."

required_dirs=("server" "developer" "player" "common" "database")
for dir in "${required_dirs[@]}"; do
    if [ -d "$dir" ]; then
        echo "   ✓ $dir/ exists"
    else
        echo "   ✗ $dir/ missing"
    fi
done

echo ""
echo "======================================"
echo "Summary"
echo "======================================"
echo ""
echo "Your system is configured for:"
echo "  • Local testing (localhost)"
echo "  • Remote deployment (NYCU servers)"
echo "  • Multi-machine testing"
echo ""
echo "Next steps for NYCU deployment:"
echo "  1. Upload code to NYCU server: scp -r hw3/ user@linux1.cs.nycu.edu.tw:~/"
echo "  2. SSH to server: ssh user@linux1.cs.nycu.edu.tw"
echo "  3. Start servers: cd hw3 && ./start_servers.sh"
echo "  4. Test connection: python3 lobby_client.py --host 140.113.17.11 --port 8002"
echo ""
echo "See DEPLOYMENT_GUIDE.md for detailed instructions."
echo ""
