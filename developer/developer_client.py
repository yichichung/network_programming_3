"""
Developer Client - Interface for game developers

This client allows developers to:
- Register and login
- Upload new games (D1)
- Update existing games (D2)
- Remove games (D3)
- Manage their game portfolio
"""

import socket
import sys
import os
import json
import getpass
import shutil
import zipfile
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import Protocol, ProtocolError, Action, StatusCode, create_request


class DeveloperClient:
    """Client for game developers"""

    def __init__(self, server_host='localhost', server_port=8002):  # Changed to port 8002 (Lobby Server)
        self.server_host = server_host
        self.server_port = server_port
        self.socket = None
        self.session_token = None
        self.user_id = None
        self.username = None

    def connect(self):
        """Connect to developer server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.server_host, self.server_port))
            print(f"✓ Connected to server at {self.server_host}:{self.server_port}\n")
            return True
        except Exception as e:
            print(f"✗ Failed to connect to server: {e}")
            return False

    def disconnect(self):
        """Disconnect from server"""
        if self.socket:
            self.socket.close()
            self.socket = None

    def send_request(self, message):
        """
        Send request and handle protocol errors gracefully

        Returns:
            Response message or None on error
        """
        try:
            Protocol.send_message(self.socket, message)
            response = Protocol.receive_message(self.socket)
            return response
        except ProtocolError as e:
            print(f"\n✗ Communication error: {e}")
            print("Connection may be lost. Please try reconnecting.")
            return None
        except Exception as e:
            print(f"\n✗ Unexpected error: {e}")
            return None

    def clear_screen(self):
        """Clear the terminal screen"""
        os.system('clear' if os.name == 'posix' else 'cls')

    def show_main_menu(self):
        """Show main menu"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 15 + "DEVELOPER CLIENT")
        print("=" * 50)
        print()
        print("1. Register")
        print("2. Login")
        print("3. Exit")
        print()
        choice = input("Select option (1-3): ").strip()
        return choice

    def show_developer_menu(self):
        """Show developer menu (after login)"""
        self.clear_screen()
        print("=" * 50)
        print(f" Developer: {self.username}")
        print("=" * 50)
        print()
        print("1. My Games")
        print("2. Upload New Game")
        print("3. Update Game")
        print("4. Remove Game")
        print("5. Logout")
        print()
        choice = input("Select option (1-5): ").strip()
        return choice

    # ==================== Authentication ====================

    def register(self):
        """Register a new developer account"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 18 + "REGISTER")
        print("=" * 50)
        print()

        username = input("Username: ").strip()
        if not username:
            print("✗ Username cannot be empty")
            input("Press Enter to continue...")
            return

        password = getpass.getpass("Password: ")
        if not password:
            print("✗ Password cannot be empty")
            input("Press Enter to continue...")
            return

        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("✗ Passwords do not match")
            input("Press Enter to continue...")
            return

        # Send registration request (specify user_type as developer)
        msg = create_request(Action.REGISTER, {
            "username": username,
            "password": password,
            "user_type": "developer"
        })

        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        print()
        if response.status_code == StatusCode.CREATED:
            print(f"✓ {response.data['message']}")
            print("You can now login with your credentials")
        else:
            print(f"✗ Registration failed: {response.error_msg}")

        input("\nPress Enter to continue...")

    def login(self):
        """Login as developer"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 20 + "LOGIN")
        print("=" * 50)
        print()

        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")

        # Send login request (specify user_type as developer)
        msg = create_request(Action.LOGIN, {
            "username": username,
            "password": password,
            "user_type": "developer"
        })

        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        print()
        if response.status_code == StatusCode.SUCCESS:
            self.session_token = response.data['session_token']
            self.user_id = response.data['user_id']
            self.username = response.data['username']
            print(f"✓ Login successful! Welcome, {self.username}")
            input("\nPress Enter to continue...")
            return True
        else:
            print(f"✗ Login failed: {response.error_msg}")
            input("\nPress Enter to continue...")
            return False

    def logout(self):
        """Logout"""
        if not self.session_token:
            return

        msg = create_request(Action.LOGOUT, {}, session_token=self.session_token)
        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        self.session_token = None
        self.user_id = None
        self.username = None

        print("\n✓ Logged out successfully")
        input("Press Enter to continue...")

    # ==================== Game Management ====================

    def list_my_games(self):
        """List all games by this developer"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 18 + "MY GAMES")
        print("=" * 50)
        print()

        # Request game list
        msg = create_request(Action.LIST_MY_GAMES, {}, session_token=self.session_token)
        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        if response.status_code != StatusCode.SUCCESS:
            print(f"✗ Failed to get games: {response.error_msg}")
            input("\nPress Enter to continue...")
            return

        games = response.data['games']

        if not games:
            print("You haven't uploaded any games yet.")
        else:
            print(f"Total games: {len(games)}\n")
            for i, game in enumerate(games, 1):
                status = "✓ Active" if game['is_active'] else "✗ Removed"
                print(f"{i}. {game['name']} (v{game['latest_version']}) - {status}")
                print(f"   Type: {game['game_type']} | Players: {game['min_players']}-{game['max_players']}")
                print(f"   Description: {game['description']}")
                print()

        input("Press Enter to continue...")

    def upload_game(self):
        """Upload a new game (D1)"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 15 + "UPLOAD NEW GAME")
        print("=" * 50)
        print()

        # List available games in games/ directory
        games_dir = "games"
        games_dir_abs = os.path.abspath(games_dir)

        print(f"[DEBUG] Looking for games in: {games_dir_abs}")
        print(f"[DEBUG] Current working directory: {os.getcwd()}")

        if not os.path.exists(games_dir):
            os.makedirs(games_dir)
            print("No games found in games/ directory")
            print("Create a game using create_game_template.py first")
            input("\nPress Enter to continue...")
            return

        game_folders = [d for d in os.listdir(games_dir)
                       if os.path.isdir(os.path.join(games_dir, d)) and not d.startswith('.')]

        print(f"[DEBUG] Found folders: {game_folders}")

        if not game_folders:
            print("No games found in games/ directory")
            print("Create a game using create_game_template.py first")
            input("\nPress Enter to continue...")
            return

        print("Available games:")
        for i, folder in enumerate(game_folders, 1):
            print(f"{i}. {folder}")

        print()
        choice = input(f"Select game to upload (1-{len(game_folders)}, or 0 to cancel): ").strip()

        if choice == '0':
            return

        try:
            idx = int(choice) - 1
            if idx < 0 or idx >= len(game_folders):
                print("✗ Invalid choice")
                input("\nPress Enter to continue...")
                return
        except ValueError:
            print("✗ Invalid input")
            input("\nPress Enter to continue...")
            return

        game_folder = game_folders[idx]
        game_path = os.path.join(games_dir, game_folder)

        # Load game_config.json
        config_path = os.path.join(game_path, 'game_config.json')
        if not os.path.exists(config_path):
            print(f"✗ game_config.json not found in {game_folder}")
            input("\nPress Enter to continue...")
            return

        with open(config_path, 'r') as f:
            game_config = json.load(f)

        # Override developer field with current logged-in username
        game_config['developer'] = self.username

        # Show game info
        print(f"\nGame: {game_config.get('name', 'Unknown')}")
        print(f"Version: {game_config.get('version', 'Unknown')}")
        print(f"Type: {game_config.get('game_type', 'Unknown')}")
        print(f"Players: {game_config.get('min_players', 0)}-{game_config.get('max_players', 0)}")
        print(f"Developer: {game_config.get('developer', 'Unknown')}")

        confirm = input("\nUpload this game? (y/n): ").strip().lower()
        if confirm != 'y':
            return

        # Send upload request
        msg = create_request(Action.UPLOAD_GAME, {
            "game_config": game_config
        }, session_token=self.session_token)

        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        print()
        if response.status_code == StatusCode.SUCCESS:
            print(f"✓ {response.data['message']}")
            upload_path = response.data['upload_path']

            # Now send the actual game files
            print("\nUploading game files...")
            self.send_game_files(game_path, upload_path)

        else:
            print(f"✗ Upload failed: {response.error_msg}")

        input("\nPress Enter to continue...")

    def send_game_files(self, local_path, remote_path):
        """Send game files to server"""
        try:
            import glob
            import tempfile
            import zipfile

            # Create a temporary zip file with all game files
            with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
                zip_path = tmp.name

            # Zip all files from the game directory
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                files = glob.glob(os.path.join(local_path, '*'))
                file_count = 0

                for file_path in files:
                    if os.path.isfile(file_path):
                        filename = os.path.basename(file_path)
                        # Skip game_config.json as it's already created by server
                        if filename == 'game_config.json':
                            continue

                        zipf.write(file_path, filename)
                        file_count += 1
                        print(f"  ✓ Packed: {filename}")

            # Send the zip file to server
            print(f"\nSending {file_count} file(s) to server...")
            from common.protocol import Protocol
            Protocol.send_file(self.socket, zip_path)

            # Clean up
            os.remove(zip_path)

            print(f"✓ Successfully uploaded {file_count} file(s)")

        except Exception as e:
            print(f"\n✗ Error uploading files: {e}")

    def update_game(self):
        """Update an existing game (D2)"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 16 + "UPDATE GAME")
        print("=" * 50)
        print()

        # Get list of games first
        msg = create_request(Action.LIST_MY_GAMES, {}, session_token=self.session_token)
        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        if response.status_code != StatusCode.SUCCESS:
            print(f"✗ Failed to get games: {response.error_msg}")
            input("\nPress Enter to continue...")
            return

        games = response.data['games']

        if not games:
            print("You haven't uploaded any games yet.")
            input("\nPress Enter to continue...")
            return

        # Show games
        print("Your games:")
        for i, game in enumerate(games, 1):
            print(f"{i}. {game['name']} (v{game['latest_version']})")

        print()
        choice = input(f"Select game to update (1-{len(games)}, or 0 to cancel): ").strip()

        if choice == '0':
            return

        try:
            idx = int(choice) - 1
            if idx < 0 or idx >= len(games):
                print("✗ Invalid choice")
                input("\nPress Enter to continue...")
                return
        except ValueError:
            print("✗ Invalid input")
            input("\nPress Enter to continue...")
            return

        game = games[idx]
        game_id = game['id']

        print(f"\nCurrent version: {game['latest_version']}")
        new_version = input("Enter new version: ").strip()

        if not new_version:
            print("✗ Version cannot be empty")
            input("\nPress Enter to continue...")
            return

        changelog = input("Enter changelog (optional): ").strip()

        # Find the local game folder to upload from
        games_dir = "games"
        game_folders = [d for d in os.listdir(games_dir)
                       if os.path.isdir(os.path.join(games_dir, d))]

        # Try to find matching game folder by name
        game_path = None
        for folder in game_folders:
            config_path = os.path.join(games_dir, folder, 'game_config.json')
            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    if config.get('name') == game['name']:
                        game_path = os.path.join(games_dir, folder)
                        # Update config with new version
                        config['version'] = new_version
                        # Override developer field with current logged-in username
                        config['developer'] = self.username
                        game_config = config
                        break

        if not game_path:
            print(f"✗ Could not find local game folder for '{game['name']}'")
            print("Make sure the game exists in developer/games/ directory")
            input("\nPress Enter to continue...")
            return

        # Send update request
        msg = create_request(Action.UPDATE_GAME, {
            "game_id": game_id,
            "version": new_version,
            "game_config": game_config,
            "changelog": changelog
        }, session_token=self.session_token)

        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        print()
        if response.status_code == StatusCode.SUCCESS:
            print(f"✓ {response.data['message']}")
            upload_path = response.data['upload_path']

            # Now send the actual game files
            print("\nUploading game files...")
            self.send_game_files(game_path, upload_path)
        else:
            print(f"✗ Update failed: {response.error_msg}")

        input("\nPress Enter to continue...")

    def remove_game(self):
        """Remove a game (D3)"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 16 + "REMOVE GAME")
        print("=" * 50)
        print()

        # Get list of games first
        msg = create_request(Action.LIST_MY_GAMES, {}, session_token=self.session_token)
        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        if response.status_code != StatusCode.SUCCESS:
            print(f"✗ Failed to get games: {response.error_msg}")
            input("\nPress Enter to continue...")
            return

        games = response.data['games']
        active_games = [g for g in games if g['is_active']]

        if not active_games:
            print("You have no active games.")
            input("\nPress Enter to continue...")
            return

        # Show active games
        print("Your active games:")
        for i, game in enumerate(active_games, 1):
            print(f"{i}. {game['name']} (v{game['latest_version']})")

        print()
        choice = input(f"Select game to remove (1-{len(active_games)}, or 0 to cancel): ").strip()

        if choice == '0':
            return

        try:
            idx = int(choice) - 1
            if idx < 0 or idx >= len(active_games):
                print("✗ Invalid choice")
                input("\nPress Enter to continue...")
                return
        except ValueError:
            print("✗ Invalid input")
            input("\nPress Enter to continue...")
            return

        game = active_games[idx]
        game_id = game['id']

        print(f"\n⚠ WARNING: This will remove '{game['name']}' from the store.")
        print("Players will no longer be able to download or create new rooms.")
        confirm = input("\nAre you sure? (yes/no): ").strip().lower()

        if confirm != 'yes':
            print("Cancelled.")
            input("\nPress Enter to continue...")
            return

        # Send remove request
        msg = create_request(Action.REMOVE_GAME, {
            "game_id": game_id
        }, session_token=self.session_token)

        Protocol.send_message(self.socket, msg)
        response = Protocol.receive_message(self.socket)

        print()
        if response.status_code == StatusCode.SUCCESS:
            print(f"✓ {response.data['message']}")
        else:
            print(f"✗ Remove failed: {response.error_msg}")

        input("\nPress Enter to continue...")

    # ==================== Main Loop ====================

    def run(self):
        """Main client loop"""
        if not self.connect():
            return

        try:
            while True:
                if not self.session_token:
                    # Not logged in - show main menu
                    choice = self.show_main_menu()

                    if choice == '1':
                        self.register()
                    elif choice == '2':
                        if self.login():
                            pass  # Continue to developer menu
                    elif choice == '3':
                        print("\nGoodbye!")
                        break
                    else:
                        print("Invalid option!")
                        input("Press Enter to continue...")

                else:
                    # Logged in - show developer menu
                    choice = self.show_developer_menu()

                    if choice == '1':
                        self.list_my_games()
                    elif choice == '2':
                        self.upload_game()
                    elif choice == '3':
                        self.update_game()
                    elif choice == '4':
                        self.remove_game()
                    elif choice == '5':
                        self.logout()
                    else:
                        print("Invalid option!")
                        input("Press Enter to continue...")

        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
        finally:
            if self.session_token:
                self.logout()
            self.disconnect()


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description='Developer Client for Game Store')
    parser.add_argument('--host', default='localhost', help='Server host')
    parser.add_argument('--port', type=int, default=8002, help='Lobby Server port (developers now connect to lobby)')

    args = parser.parse_args()

    client = DeveloperClient(args.host, args.port)
    client.run()


if __name__ == "__main__":
    main()
