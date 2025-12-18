#!/bin/bash
# Clean database and uploaded games for fresh start

cd "$(dirname "$0")/../server" || exit

echo "⚠ WARNING: This will delete all data!"
echo "  - All user accounts"
echo "  - All uploaded games"
echo "  - All reviews and ratings"
echo "  - All room history"
echo ""
read -p "Are you sure? (type 'yes' to confirm): " confirm

if [ "$confirm" != "yes" ]; then
    echo "Cancelled."
    exit 0
fi

echo ""
echo "Cleaning database..."

# Remove database
if [ -f "database/gamestore.db" ]; then
    rm -f database/gamestore.db
    echo "✓ Database removed"
fi

# Remove uploaded games
if [ -d "uploaded_games" ]; then
    rm -rf uploaded_games/*
    echo "✓ Uploaded games removed"
fi

echo ""
echo "✓ Clean complete!"
echo ""
echo "Next steps:"
echo "  1. Restart servers: ./scripts/start_all_servers.sh"
echo "  2. Database will be recreated automatically on first connection"
