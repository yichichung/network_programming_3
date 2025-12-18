#!/bin/bash
# Quick start script for local clients connecting to remote server

SERVER_HOST="140.113.17.11"
SERVER_PORT="8002"

echo "=========================================="
echo "  Game Store Client Launcher"
echo "=========================================="
echo ""
echo "Server: $SERVER_HOST:$SERVER_PORT"
echo ""
echo "Select client type:"
echo "  1) Developer Client"
echo "  2) Player Client"
echo ""
read -p "Choice (1-2): " choice

case $choice in
    1)
        echo "Starting Developer Client..."
        cd developer
        python3 developer_client.py --host $SERVER_HOST --port $SERVER_PORT
        ;;
    2)
        echo "Starting Player Client..."
        cd player
        python3 lobby_client.py --host $SERVER_HOST --port $SERVER_PORT
        ;;
    *)
        echo "Invalid choice"
        exit 1
        ;;
esac
