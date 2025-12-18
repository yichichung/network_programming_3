#!/usr/bin/env python3
"""
Populate database with pre-installed games (puzzle and guess_num)

This script adds the puzzle and guess_num games to the database
so they appear in the game store.
"""

import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.data_server import get_db
import json


def load_game_config(game_dir):
    """Load game_config.json from a game directory"""
    config_path = os.path.join(game_dir, 'game_config.json')
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"No game_config.json in {game_dir}")

    with open(config_path, 'r') as f:
        return json.load(f)


def add_preinstalled_game(db, game_dir, developer_id=1):
    """Add a pre-installed game to the database (idempotent)"""
    # Load config
    config = load_game_config(game_dir)

    # Check if game already exists
    all_games = db.get_all_active_games()
    existing_game = None
    for game in all_games:
        if game['name'] == config['name']:
            existing_game = game
            break

    if existing_game:
        print(f"  ✓ Game '{config['name']}' already exists (ID: {existing_game['id']})")
        return True

    # Create game entry
    success, game_id, msg = db.create_game(
        name=config['name'],
        developer_id=developer_id,
        description=config['description'],
        game_type=config['game_type'],
        min_players=config['min_players'],
        max_players=config['max_players']
    )

    if not success:
        print(f"  ✗ Failed to create game: {msg}")
        return False

    print(f"  ✓ Created game '{config['name']}' (ID: {game_id})")

    # Add version
    success, msg = db.add_game_version(
        game_id=game_id,
        version=config['version'],
        file_path=game_dir,
        changelog=f"Initial version - Pre-installed game"
    )

    if not success:
        print(f"  ✗ Failed to add version: {msg}")
        return False

    print(f"  ✓ Added version {config['version']}")
    return True


def main():
    """Main entry point"""
    print("=" * 60)
    print("POPULATING PRE-INSTALLED GAMES")
    print("=" * 60)

    # Get database
    db = get_db()

    try:
        # Create System developer if doesn't exist
        print("\n1. Creating 'System' developer account...")
        success, msg = db.register_developer("system", "system_internal_only")
        if success:
            print(f"  ✓ System developer created")
        else:
            if "already exists" in msg:
                print(f"  ✓ System developer already exists")
            else:
                print(f"  ✗ Failed: {msg}")
                return 1

        # Login to get developer ID
        success, dev_id, token = db.login_developer("system", "system_internal_only")
        if not success:
            print(f"  ✗ Failed to login as system developer")
            return 1

        print(f"  ✓ System developer ID: {dev_id}")

        # Get base directory
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        uploaded_games_dir = os.path.join(base_dir, 'server', 'uploaded_games')

        # Add puzzle game
        print("\n2. Adding puzzle game (2-Player Competitive Tetris)...")
        puzzle_dir = os.path.join(uploaded_games_dir, 'puzzle')
        if os.path.exists(puzzle_dir):
            add_preinstalled_game(db, puzzle_dir, dev_id)
        else:
            print(f"  ✗ Puzzle directory not found: {puzzle_dir}")

        # Add guess_num game
        print("\n3. Adding guess_num game (Number Guessing Battle)...")
        guess_num_dir = os.path.join(uploaded_games_dir, 'guess_num')
        if os.path.exists(guess_num_dir):
            add_preinstalled_game(db, guess_num_dir, dev_id)
        else:
            print(f"  ✗ Guess_num directory not found: {guess_num_dir}")

        # Verify games were added
        print("\n4. Verifying games in database...")
        games = db.get_all_active_games()
        print(f"  ✓ Total active games: {len(games)}")
        for game in games:
            print(f"    - {game['name']} (v{game['version']}) by {game['developer']}")

        print("\n" + "=" * 60)
        print("✓ PRE-INSTALLED GAMES POPULATED SUCCESSFULLY!")
        print("=" * 60)
        print("\nYou can now browse the game store and see:")
        print("  • 2-Player Competitive Tetris (puzzle)")
        print("  • Number Guessing Battle (guess_num)")
        print()

    finally:
        # Explicitly close all database connections to release locks
        import gc
        gc.collect()  # Force garbage collection to close any lingering connections

    return 0


if __name__ == "__main__":
    sys.exit(main())
