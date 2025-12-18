#!/usr/bin/env python3
"""
Clean all test data for fresh testing
- Removes database (wipes all accounts, games, rooms, reviews)
- Removes all uploaded games in server/uploaded_games/
- Removes all player downloads in player/downloads/
- Preserves developer source games in developer/games/
"""

import os
import shutil
import sys

def main():
    # Get the script's directory (hw3 root)
    hw3_root = os.path.dirname(os.path.abspath(__file__))

    print("=" * 60)
    print("Game Store System - Test Data Cleanup")
    print("=" * 60)
    print()

    # Paths to clean
    database_path = os.path.join(hw3_root, "database", "gamestore.db")
    uploaded_games_dir = os.path.join(hw3_root, "server", "uploaded_games")
    player_downloads_dir = os.path.join(hw3_root, "player", "downloads")
    developer_games_dir = os.path.join(hw3_root, "developer", "games")

    print("This will clean:")
    print(f"  - Database: {database_path}")
    print(f"    (All developer accounts, player accounts, games, rooms, reviews)")
    print(f"  - Uploaded games: {uploaded_games_dir}")
    print(f"  - Player downloads: {player_downloads_dir}")
    print()
    print("This will PRESERVE:")
    print(f"  - Developer source games: {developer_games_dir}")
    print()
    print("⚠️  WARNING: This will delete ALL registered accounts!")
    print("   You will need to re-register developers and players.")
    print()

    confirm = input("Continue? (y/n): ").strip().lower()
    if confirm != 'y':
        print("Cancelled.")
        return

    print()
    print("Cleaning test data...")
    print()

    # 1. Remove database (this wipes all accounts, games, rooms, reviews)
    if os.path.exists(database_path):
        try:
            os.remove(database_path)
            print(f"✓ Removed database: {database_path}")
            print(f"  → All developer accounts deleted")
            print(f"  → All player accounts deleted")
            print(f"  → All games, rooms, and reviews deleted")
        except Exception as e:
            print(f"✗ Failed to remove database: {e}")
    else:
        print(f"  Database not found (already clean): {database_path}")

    # 2. Clean uploaded games
    if os.path.exists(uploaded_games_dir):
        try:
            # Remove all contents but keep the directory
            for item in os.listdir(uploaded_games_dir):
                item_path = os.path.join(uploaded_games_dir, item)
                if os.path.isdir(item_path):
                    shutil.rmtree(item_path)
                    print(f"✓ Removed uploaded game: {item}")
                else:
                    os.remove(item_path)
                    print(f"✓ Removed file: {item}")
            print(f"✓ Cleaned uploaded games directory")
        except Exception as e:
            print(f"✗ Failed to clean uploaded games: {e}")
    else:
        print(f"  Uploaded games directory not found: {uploaded_games_dir}")

    # 3. Clean player downloads
    if os.path.exists(player_downloads_dir):
        try:
            # Remove all contents but keep the directory
            for item in os.listdir(player_downloads_dir):
                item_path = os.path.join(player_downloads_dir, item)
                if os.path.isdir(item_path):
                    shutil.rmtree(item_path)
                    print(f"✓ Removed player download: {item}")
                else:
                    os.remove(item_path)
                    print(f"✓ Removed file: {item}")
            print(f"✓ Cleaned player downloads directory")
        except Exception as e:
            print(f"✗ Failed to clean player downloads: {e}")
    else:
        print(f"  Player downloads directory not found: {player_downloads_dir}")

    # 4. Verify developer games are preserved
    if os.path.exists(developer_games_dir):
        games = [d for d in os.listdir(developer_games_dir)
                if os.path.isdir(os.path.join(developer_games_dir, d))]
        print()
        print(f"✓ Developer source games preserved ({len(games)} games):")
        for game in games:
            print(f"  - {game}")
    else:
        print()
        print(f"⚠ Warning: Developer games directory not found: {developer_games_dir}")

    print()
    print("=" * 60)
    print("Cleanup complete!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("  1. Start servers: ./start_servers.sh")
    print("  2. Register new developer account")
    print("  3. Upload games from developer/games/")
    print()

if __name__ == "__main__":
    main()
