#!/usr/bin/env python3
"""
Fix database by enabling WAL mode and optimizing for concurrent access
"""

import sys
import os
import sqlite3

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def fix_database():
    """Enable WAL mode and optimize database"""
    db_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'server', 'database', 'gamestore.db'
    )

    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        print("Database will be created automatically when servers start.")
        return 0

    print(f"Fixing database at {db_path}...")

    try:
        # Connect with higher timeout
        conn = sqlite3.connect(db_path, timeout=30.0)
        cursor = conn.cursor()

        # Enable WAL mode for better concurrent access
        print("  Enabling WAL mode...")
        cursor.execute("PRAGMA journal_mode=WAL")
        result = cursor.fetchone()
        print(f"  ✓ Journal mode: {result[0]}")

        # Optimize other settings
        print("  Optimizing settings...")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=10000")
        cursor.execute("PRAGMA temp_store=MEMORY")

        # Close connection
        conn.commit()
        conn.close()

        print("  ✓ Database optimized for concurrent access")
        print()
        print("You can now run the servers without database lock issues!")
        return 0

    except sqlite3.OperationalError as e:
        print(f"  ✗ Error: {e}")
        print()
        print("If database is locked, stop all servers first:")
        print("  ./scripts/stop_all_servers.sh")
        print()
        return 1

if __name__ == "__main__":
    sys.exit(fix_database())
