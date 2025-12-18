#!/usr/bin/env python3
"""
Populate database with test data for demonstration
"""

import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))

from server.data_server import get_db

def populate():
    """Populate database with test accounts"""
    db = get_db()

    print("Populating test data...")
    print("=" * 50)
    print()

    # Create test developers
    developers = [
        ("dev1", "password123"),
        ("dev2", "password123"),
        ("alice_dev", "password123"),
    ]

    print("Creating developer accounts:")
    for username, password in developers:
        success, msg = db.register_developer(username, password)
        if success:
            print(f"  ✓ {username}")
        else:
            print(f"  ✗ {username} - {msg}")

    print()

    # Create test players
    players = [
        ("player1", "password123"),
        ("player2", "password123"),
        ("player3", "password123"),
        ("alice", "password123"),
        ("bob", "password123"),
        ("charlie", "password123"),
    ]

    print("Creating player accounts:")
    for username, password in players:
        success, msg = db.register_player(username, password)
        if success:
            print(f"  ✓ {username}")
        else:
            print(f"  ✗ {username} - {msg}")

    print()
    print("=" * 50)
    print("✓ Test data populated successfully!")
    print()
    print("Developer accounts (username / password):")
    for username, _ in developers:
        print(f"  {username} / password123")
    print()
    print("Player accounts (username / password):")
    for username, _ in players:
        print(f"  {username} / password123")
    print()

if __name__ == "__main__":
    populate()
