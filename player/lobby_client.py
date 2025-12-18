"""
Lobby Client - Interface for players

This client allows players to:
- Register and login
- Browse games (P1)
- Download and update games (P2)
- Create and join rooms (P3)
- Rate and review games (P4)
"""

import socket
import sys
import os
import json
import getpass
import shutil
import zipfile
import tempfile
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import Protocol, ProtocolError, Action, StatusCode, create_request


class LobbyClient:
    """Client for players"""

   # 替換後的程式碼：
    def __init__(self, server_host='localhost', server_port=8002, player_name=None):
        self.server_host = server_host
        self.server_port = server_port
        self.socket = None
        self.session_token = None
        self.user_id = None
        self.username = None
        self.player_name = player_name
        self.downloads_dir = None

        # Plugin system
        self.plugin_loader = None

        # Socket lock to prevent concurrent access from multiple threads
        self.socket_lock = threading.Lock()

        # Downloads directory will be set after login

    def connect(self):
        """Connect to lobby server"""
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
        Thread-safe: uses socket_lock to prevent concurrent access

        Returns:
            Response message or None on error
        """
        try:
            with self.socket_lock:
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
        print(" " * 17 + "LOBBY CLIENT")
        print("=" * 50)
        print()
        print("1. Register")
        print("2. Login")
        print("3. Exit")
        print()
        choice = input("Select option (1-3): ").strip()
        return choice

    def show_lobby_menu(self):
        """Show lobby menu (after login)"""
        self.clear_screen()
        print("=" * 50)
        print(f" Player: {self.username}")
        print("=" * 50)
        print()
        print("1. Browse Game Store")
        print("2. My Downloaded Games")
        print("3. Game Rooms")
        print("4. Browse Players")
        print("5. Plugins / Extensions")
        print("6. Logout")
        print()
        choice = input("Select option (1-6): ").strip()
        return choice

    # ==================== Authentication ====================

    def register(self):
        """Register a new player account"""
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

        # Send registration request
        msg = create_request(Action.REGISTER, {
            "username": username,
            "password": password
        })

        response = self.send_request(msg)

        print()
        if response and response.status_code == StatusCode.CREATED:
            print(f"✓ {response.data['message']}")
            print("You can now login with your credentials")
        else:
            print(f"✗ Registration failed: {response.error_msg}")

        input("\nPress Enter to continue...")

    def login(self):
        """Login as player"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 20 + "LOGIN")
        print("=" * 50)
        print()

        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")

        # Send login request
        msg = create_request(Action.LOGIN, {
            "username": username,
            "password": password
        })

        response = self.send_request(msg)

        print()
        if response and response.status_code == StatusCode.SUCCESS:
            self.session_token = response.data['session_token']
            self.user_id = response.data['user_id']
            self.username = response.data['username']

            # Set up downloads directory based on username
            self.player_name = self.username
            relative_path = f"downloads/{self.username}"
            base_dir = os.path.dirname(os.path.abspath(__file__))
            self.downloads_dir = os.path.abspath(os.path.join(base_dir, relative_path))
            os.makedirs(self.downloads_dir, exist_ok=True)

            # Initialize plugin system
            self._init_plugin_system()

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
        response = self.send_request(msg)

        self.session_token = None
        self.user_id = None
        self.username = None

        print("\n✓ Logged out successfully")
        input("Press Enter to continue...")

    # ==================== Game Browsing (P1) ====================

    def browse_store(self):
        """Browse game store"""
        while True:
            self.clear_screen()
            print("=" * 50)
            print(" " * 16 + "GAME STORE")
            print("=" * 50)
            print()

            # Request game list
            msg = create_request(Action.LIST_GAMES, {})
            response = self.send_request(msg)

            if not response or response.status_code != StatusCode.SUCCESS:
                print(f"✗ Failed to get games: {response.error_msg}")
                input("\nPress Enter to continue...")
                return

            games = response.data['games']

            if not games:
                print("No games available yet.")
                input("\nPress Enter to continue...")
                return

            # Display games
            print(f"Available games: {len(games)}\n")
            for i, game in enumerate(games, 1):
                stars = "★" * int(game['avg_rating']) + "☆" * (5 - int(game['avg_rating']))
                print(f"{i}. {game['name']} - by {game['developer']}")
                print(f"   Type: {game['game_type']} | Players: {game['min_players']}-{game['max_players']}")
                print(f"   Rating: {stars} ({game['avg_rating']}/5.0, {game['review_count']} reviews)")
                print()

            print(f"{len(games) + 1}. Back to Main Menu")
            print()

            choice = input(f"Select game to view details (1-{len(games) + 1}): ").strip()

            if choice == str(len(games) + 1):
                return

            try:
                idx = int(choice) - 1
                if idx < 0 or idx >= len(games):
                    print("✗ Invalid choice")
                    input("Press Enter to continue...")
                    continue
            except ValueError:
                print("✗ Invalid input")
                input("Press Enter to continue...")
                continue

            # Show game details
            self.show_game_details(games[idx])

    def show_game_details(self, game_summary):
        """Show detailed game information (P1)"""
        while True:
            self.clear_screen()
            print("=" * 50)
            print(f" Game: {game_summary['name']}")
            print("=" * 50)
            print()

            # Get detailed info and reviews
            msg = create_request(Action.GET_GAME_INFO, {"game_id": game_summary['id']})
            response = self.send_request(msg)

            if not response or response.status_code != StatusCode.SUCCESS:
                print(f"✗ Failed to get game details: {response.error_msg}")
                input("Press Enter to continue...")
                return

            game = response.data['game']

            # Display game info
            print(f"Name: {game['name']}")
            print(f"Developer: {game['developer']}")
            print(f"Version: {game['version']}")
            print(f"Type: {game['game_type']}")
            print(f"Players: {game['min_players']}-{game['max_players']}")
            print(f"Rating: {game['avg_rating']}/5.0 ({game['review_count']} reviews)")
            print()
            print(f"Description:")
            print(f"  {game['description']}")
            print()

            # Get reviews
            msg = create_request(Action.GET_REVIEWS, {"game_id": game['id']})
            response = self.send_request(msg)

            if response and response.status_code == StatusCode.SUCCESS:
                reviews = response.data['reviews']
                if reviews:
                    print("Recent Reviews:")
                    for review in reviews[:5]:  # Show top 5
                        stars = "★" * review['rating'] + "☆" * (5 - review['rating'])
                        print(f"  {stars} - {review['player']}")
                        if review['comment']:
                            print(f"    \"{review['comment']}\"")
                    print()

            # Check if downloaded
            local_version = self.get_local_version(game['name'])
            if local_version:
                if local_version == game['version']:
                    download_status = f"✓ Downloaded (v{local_version}, up to date)"
                else:
                    download_status = f"⚠ Downloaded (v{local_version}, update available: v{game['version']})"
            else:
                download_status = "Not downloaded"

            print(f"Status: {download_status}")
            print()

            # Options
            print("Options:")
            print("1. Download/Update Game")
            print("2. Rate & Review")
            print("3. Create Room with this Game")
            print("4. Back")
            print()

            choice = input("Select option (1-4): ").strip()

            if choice == '1':
                self.download_game(game['id'], game['name'])
            elif choice == '2':
                self.rate_game(game['id'], game['name'])
            elif choice == '3':
                self.create_room_for_game(game['id'], game['name'])
            elif choice == '4':
                return
            else:
                print("✗ Invalid option")
                input("Press Enter to continue...")

    # ==================== Game Download (P2) ====================

    def get_local_version(self, game_name):
        """Check local game version"""
        game_path = os.path.join(self.downloads_dir, game_name)
        config_path = os.path.join(game_path, 'game_config.json')

        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    return config.get('version')
            except:
                return None
        return None

    def download_game(self, game_id, game_name):
        """Download or update a game (P2)"""
        self.clear_screen()
        print("=" * 50)
        print(f" Download: {game_name}")
        print("=" * 50)
        print()

        local_version = self.get_local_version(game_name)

        if local_version:
            print(f"Current local version: v{local_version}")
            print("Checking for updates...")
        else:
            print("Game not downloaded yet.")

        print()

        # Request download
        msg = create_request(Action.DOWNLOAD_GAME, {"game_id": game_id}, session_token=self.session_token)
        response = self.send_request(msg)

        if not response or response.status_code != StatusCode.SUCCESS:
            print(f"✗ Download failed: {response.error_msg}")
            input("\nPress Enter to continue...")
            return

        server_version = response.data['version']

        # Receive game files (server always sends them)
        game_dir = os.path.join(self.downloads_dir, game_name)

        # Create temporary file for zip
        with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
            tmp_path = tmp.name

        # Receive zip file
        if not Protocol.receive_file(self.socket, tmp_path):
            print("✗ Failed to download game files")
            os.remove(tmp_path)
            input("\nPress Enter to continue...")
            return

        # Check if we need to update
        if local_version == server_version:
            print(f"✓ You already have the latest version (v{server_version})")
            os.remove(tmp_path)  # Clean up the downloaded file
            input("\nPress Enter to continue...")
            return

        print(f"Downloading v{server_version}...")

        # Extract zip
        try:
            # Remove old version if exists
            if os.path.exists(game_dir):
                shutil.rmtree(game_dir)

            # Create game directory
            os.makedirs(game_dir, exist_ok=True)

            # Extract files
            with zipfile.ZipFile(tmp_path, 'r') as zip_ref:
                zip_ref.extractall(game_dir)

            # Make scripts executable
            for filename in ['game_server.py', 'game_client.py']:
                filepath = os.path.join(game_dir, filename)
                if os.path.exists(filepath):
                    os.chmod(filepath, 0o755)

            # Install game dependencies if requirements.txt exists
            requirements_file = os.path.join(game_dir, 'requirements.txt')
            if os.path.exists(requirements_file):
                print("\nInstalling game dependencies...")
                try:
                    import subprocess
                    # Try with --user first
                    try:
                        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", requirements_file, "--user", "-q"])
                    except subprocess.CalledProcessError:
                        # If that fails, try with --break-system-packages
                        print("Retrying with --break-system-packages flag...")
                        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", requirements_file, "--user", "--break-system-packages", "-q"])
                    print("✓ Dependencies installed successfully")
                except Exception as e:
                    print(f"⚠ Warning: Failed to install dependencies: {e}")
                    print("You may need to install them manually before playing")

            print(f"✓ Successfully downloaded {game_name} v{server_version}")
            print(f"   Location: {game_dir}")

        except Exception as e:
            print(f"✗ Failed to extract game files: {e}")

        finally:
            # Cleanup
            os.remove(tmp_path)

        input("\nPress Enter to continue...")

    def list_downloaded_games(self):
        """List all downloaded games"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 13 + "MY DOWNLOADED GAMES")
        print("=" * 50)
        print()

        if not os.path.exists(self.downloads_dir):
            print("No games downloaded yet.")
            input("\nPress Enter to continue...")
            return

        game_folders = [d for d in os.listdir(self.downloads_dir)
                       if os.path.isdir(os.path.join(self.downloads_dir, d))]

        if not game_folders:
            print("No games downloaded yet.")
            print("\nTip: Browse the store and download games to play!")
            input("\nPress Enter to continue...")
            return

        print(f"Downloaded games: {len(game_folders)}\n")

        for i, game_folder in enumerate(game_folders, 1):
            game_path = os.path.join(self.downloads_dir, game_folder)
            config_path = os.path.join(game_path, 'game_config.json')

            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r') as f:
                        config = json.load(f)
                    print(f"{i}. {config['name']} (v{config['version']})")
                    print(f"   Type: {config['game_type']} | Players: {config['min_players']}-{config['max_players']}")
                except:
                    print(f"{i}. {game_folder} (config error)")
            else:
                print(f"{i}. {game_folder} (no config)")

            print()

        input("Press Enter to continue...")

    # ==================== Room Management (P3) ====================

    def manage_rooms(self):
        """Manage game rooms"""
        while True:
            self.clear_screen()
            print("=" * 50)
            print(" " * 17 + "GAME ROOMS")
            print("=" * 50)
            print()

            # Request room list
            msg = create_request(Action.LIST_ROOMS, {})
            response = self.send_request(msg)

            if not response:
                print("✗ Lost connection to server")
                input("\nPress Enter to continue...")
                return

            if response.status_code != StatusCode.SUCCESS:
                print(f"✗ Failed to get rooms: {response.error_msg}")
                input("\nPress Enter to continue...")
                return

            rooms = response.data['rooms']

            if not rooms:
                print("No active rooms.")
            else:
                print(f"Active rooms: {len(rooms)}\n")
                for i, room in enumerate(rooms, 1):
                    status_icon = "🎮" if room['status'] == 'playing' else "⏳"
                    print(f"{status_icon} Room {room['room_id']}: {room['game_name']}")
                    print(f"   Host: {room['host']}")
                    print(f"   Players: {room['player_count']}/{room['max_players']}")
                    print(f"   Status: {room['status']}")
                    print()

            print("Options:")
            print("1. Create New Room")
            if rooms:
                print("2. Join Room")
            print("0. Back")
            print()

            choice = input("Select option: ").strip()

            if choice == '1':
                self.create_room()
            elif choice == '2' and rooms:
                self.join_room(rooms)
            elif choice == '0':
                return
            else:
                print("✗ Invalid option")
                input("Press Enter to continue...")

    def create_room(self):
        """Create a new game room (P3)"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 15 + "CREATE NEW ROOM")
        print("=" * 50)
        print()

        # Check if player has downloaded any games
        if not os.path.exists(self.downloads_dir):
            print("You haven't downloaded any games yet!")
            print("Please download games from the store first.")
            input("\nPress Enter to continue...")
            return

        downloaded_folders = [d for d in os.listdir(self.downloads_dir)
                             if os.path.isdir(os.path.join(self.downloads_dir, d))]

        if not downloaded_folders:
            print("You haven't downloaded any games yet!")
            print("Please download games from the store first.")
            input("\nPress Enter to continue...")
            return

        # Get available games from server
        msg = create_request(Action.LIST_GAMES, {})
        response = self.send_request(msg)

        if not response or response.status_code != StatusCode.SUCCESS:
            print(f"✗ Failed to get games: {response.error_msg}")
            input("\nPress Enter to continue...")
            return

        all_games = response.data['games']

        # IMPORTANT: Filter to only show games that are downloaded
        games = []
        for game in all_games:
            # Check if this game exists in downloads directory
            if game['name'] in downloaded_folders:
                games.append(game)

        if not games:
            print("None of your downloaded games are available!")
            print("The games may have been removed by developers.")
            input("\nPress Enter to continue...")
            return

        # Show games
        print("Select game for room:\n")
        for i, game in enumerate(games, 1):
            print(f"{i}. {game['name']} ({game['game_type']}, {game['min_players']}-{game['max_players']} players)")

        print()
        choice = input(f"Select game (1-{len(games)}, or 0 to cancel): ").strip()

        if choice == '0':
            return

        try:
            idx = int(choice) - 1
            if idx < 0 or idx >= len(games):
                print("✗ Invalid choice")
                input("Press Enter to continue...")
                return
        except ValueError:
            print("✗ Invalid input")
            input("Press Enter to continue...")
            return

        game = games[idx]
        self.create_room_for_game(game['id'], game['name'])

    def create_room_for_game(self, game_id, game_name):
        """Create a room for a specific game"""
        room_name = input(f"\nRoom name (default: {game_name} Room): ").strip() or f"{game_name} Room"

        print()
        print(f"Creating room for {game_name}...")

        # Send create room request
        msg = create_request(Action.CREATE_ROOM, {
            "game_id": game_id,
            "room_name": room_name,
            "player_name": self.username
        }, session_token=self.session_token)

        response = self.send_request(msg)

        print()
        if not response:
            print("✗ Lost connection to server")
            input("\nPress Enter to continue...")
            return

        if response.status_code == StatusCode.SUCCESS:
            room = response.data['room']
            room_id = room['room_id']
            print(f"✓ Room created successfully!")
            print(f"   Room ID: {room_id}")
            print(f"   Game: {room['game_name']}")
            print(f"   Players: {room['player_count']}/{room['max_players']}")
            print()

            # Check if game is downloaded
            local_version = self.get_local_version(game_name)
            if not local_version:
                print("⚠️  Warning: You haven't downloaded this game yet!")
                print(f"   Please download '{game_name}' from the store before playing.")
                input("\nPress Enter to continue...")
                return

            print("Room is ready. Other players can join now.")
            print(f"Share Room ID '{room_id}' with other players.")
            print()
            print("Waiting for other players to join...")

            # Host stays in room and waits
            self.wait_in_room(room_id, room['game_name'])
        else:
            print(f"✗ Failed to create room: {response.error_msg}")
            input("\nPress Enter to continue...")

    def wait_in_room(self, room_id, game_name):
        """Wait in room for other players (for host)"""
        import time
        import threading

        last_player_count = 0
        max_players = 2  # Default, will be updated from room data
        user_wants_start = False
        room_lock = threading.Lock()
        chat_messages = []  # For storing chat messages
        last_plugin_message_count = 0  # Track plugin messages already processed

        # Trigger plugin hook: entering room
        self._trigger_plugin_hook('on_room_enter', room_id=room_id, game_name=game_name)

        def input_thread():
            nonlocal user_wants_start
            while True:
                try:
                    user_input = input()

                    # Empty ENTER = start game
                    if not user_input.strip():
                        with room_lock:
                            user_wants_start = True
                        break

                    # Non-empty input = let plugins process (chat message, etc.)
                    hook_results = self._trigger_plugin_hook(
                        'on_room_input',
                        user_input=user_input,
                        room_id=room_id,
                        lobby_client=self
                    )

                    # If no plugin consumed the input, it's an invalid command
                    if not any(hook_results.values()):
                        print("[System] Text input is only available with Room Chat Plugin installed.")
                        print("[System] Press ENTER to start the game.")

                    # Continue listening for more input
                except:
                    break

        print("\nWaiting for other players to join...")
        print("(Press ENTER when ready to start the game, or wait for room to fill)")

        # Show plugin UI if available
        plugin_ui = self._get_plugin_ui('render_room_ui', room_data={'room_id': room_id})
        if plugin_ui:
            print(plugin_ui)

        print()

        # Start input listener thread
        listener = threading.Thread(target=input_thread, daemon=True)
        listener.start()

        while True:
            # Poll room status
            msg = create_request(Action.JOIN_ROOM, {
                "room_id": room_id,
                "player_name": self.username
            }, session_token=self.session_token)

            response = self.send_request(msg)

            if not response:
                print("\n✗ Lost connection to server")
                break

            if response.status_code == StatusCode.SUCCESS:
                room = response.data['room']
                game_started = response.data.get('game_started', False)
                max_players = room.get('max_players', 2)
                current_count = len(room['players'])
                min_players = room.get('min_players', 2)

                # Process new plugin messages (only if plugin loader is available)
                if self.plugin_loader:
                    plugin_messages = room.get('plugin_messages', [])
                    if len(plugin_messages) > last_plugin_message_count:
                        # Process only new messages
                        new_messages = plugin_messages[last_plugin_message_count:]
                        for msg in new_messages:
                            self._trigger_plugin_hook(
                                'on_plugin_message',
                                plugin_id=msg['plugin_id'],
                                data=msg['data'],
                                room_id=room_id
                            )
                        last_plugin_message_count = len(plugin_messages)

                # Only print when player count changes
                if current_count != last_player_count:
                    print(f"   Players in room: {', '.join(room['players'])} ({current_count}/{max_players})")
                    if current_count >= min_players:
                        print("   >>> Press ENTER to start the game <<<")
                    last_player_count = current_count

                    # Trigger plugin hook: room updated
                    self._trigger_plugin_hook('on_room_update', room_data=room)

                # Check if user wants to start (and has minimum players)
                with room_lock:
                    if user_wants_start and current_count >= min_players:
                        print("\nStarting game...")
                        # Send start game request
                        start_msg = create_request(Action.START_GAME, {
                            "room_id": room_id
                        }, session_token=self.session_token)
                        start_response = self.send_request(start_msg)

                        if start_response and start_response.status_code == StatusCode.SUCCESS:
                            game_started = True
                            room = start_response.data.get('room', room)
                        elif start_response:
                            print(f"\n✗ Failed to start game: {start_response.error_msg}")
                        user_wants_start = False  # Reset

                if game_started and room.get('game_server_port'):
                    # Game is starting!
                    # Trigger plugin hook: game starting
                    self._trigger_plugin_hook('on_game_start', game_name=game_name, room_id=room_id)

                    print()
                    print("🎮 Game starting!")
                    print(f"   Connecting to game server on port {room['game_server_port']}...")
                    print("   Waiting for game server to be ready...")
                    time.sleep(2)  # Give game server time to start up
                    self.launch_game_client(game_name, room['game_server_port'])

                    # Trigger plugin hook: game ended
                    self._trigger_plugin_hook('on_game_end', game_name=game_name)

                    # After game finishes, handle play again
                    self.handle_post_game(room_id, game_name)
                    return
            else:
                print()
                print(f"\n✗ Error: {response.error_msg}")
                input("\nPress Enter to continue...")
                return

            time.sleep(1)  # Poll every second

    def join_room(self, rooms):
        """Join an existing room"""
        print()
        room_id = input(f"Enter Room ID to join (or 0 to cancel): ").strip()

        if room_id == '0':
            return

        try:
            room_id = int(room_id)
        except ValueError:
            print("✗ Invalid room ID")
            input("Press Enter to continue...")
            return

        print(f"\nJoining room {room_id}...")

        # Send join room request
        msg = create_request(Action.JOIN_ROOM, {
            "room_id": room_id,
            "player_name": self.username
        }, session_token=self.session_token)

        response = self.send_request(msg)

        print()
        if not response:
            print("\n✗ Lost connection to server")
            input("\nPress Enter to continue...")
            return

        if response.status_code == StatusCode.SUCCESS:
            room = response.data['room']
            game_started = response.data.get('game_started', False)

            print(f"✓ Joined room successfully!")
            print(f"   Game: {room['game_name']}")
            print(f"   Players: {', '.join(room['players'])}")
            print()

            if game_started and room.get('game_server_port'):
                # Game is starting!
                print("🎮 Room is full! Starting game...")
                print(f"   Connecting to game server on port {room['game_server_port']}...")
                print("   Waiting for game server to be ready...")
                import time
                time.sleep(2)  # Give game server time to start up
                self.launch_game_client(room['game_name'], room['game_server_port'])

                # After game finishes, handle play again
                self.handle_post_game(room_id, room['game_name'])
                return
            else:
                print("Waiting for more players to join...")
                print("(Game will auto-launch when room is full - waiting in room...)")
                self.wait_in_room(room_id, room['game_name'])
                return
        else:
            print(f"✗ Failed to join room: {response.error_msg}")

        input("\nPress Enter to continue...")

    def launch_game_client(self, game_name, port):
        """Launch the game client for a specific game"""
        # Find the game in downloads
        game_dir = os.path.join(self.downloads_dir, game_name)

        if not os.path.exists(game_dir):
            print(f"\n✗ Game not downloaded! Please download '{game_name}' first.")
            return

        # Look for game client script
        client_script = os.path.join(game_dir, 'game_client.py')

        if os.path.exists(client_script):
            # Python game client
            print(f"\n🚀 Launching {game_name}...")
            print("=" * 50)
            try:
                # Simple format: python3 game_client.py <host> <port>
                # Use the same server host that the lobby client is connected to
                cmd = ['python3', client_script, self.server_host, str(port)]

                # Launch game client with proper environment for GUI apps
                # Use Popen with os.environ to ensure GUI apps work on macOS
                env = os.environ.copy()
                process = subprocess.Popen(cmd, cwd=game_dir, env=env)

                # Wait for the game to finish
                returncode = process.wait()

                print("=" * 50)
                if returncode == 0:
                    print(f"\n✓ Game finished")
                else:
                    print(f"\n✗ Game exited with code {returncode}")
            except Exception as e:
                print(f"\n✗ Failed to launch game: {e}")
        else:
            # Check for compiled binary
            client_binary = os.path.join(game_dir, 'guess')
            if os.path.exists(client_binary):
                print(f"\n🚀 Launching {game_name}...")
                print("=" * 50)
                try:
                    result = subprocess.run(
                        [client_binary, self.server_host, str(port)],
                        cwd=game_dir
                    )
                    print("=" * 50)
                    if result.returncode == 0:
                        print(f"\n✓ Game finished")
                    else:
                        print(f"\n✗ Game exited with code {result.returncode}")
                except Exception as e:
                    print(f"\n✗ Failed to launch game: {e}")
            else:
                print(f"\n✗ No game client found for '{game_name}'")
                print(f"   Expected: {client_script} or compiled binary")

    def handle_post_game(self, room_id, game_name):
        """Handle post-game actions - ask if player wants to play again"""
        import time
        print()
        print("=" * 50)
        print()

        # Ask if player wants to play again
        while True:
            choice = input("Do you want to play again? (y/n): ").strip().lower()
            if choice in ['y', 'n', 'yes', 'no']:
                break
            print("Please enter 'y' or 'n'")

        play_again = choice in ['y', 'yes']

        # Send decision to lobby server
        msg = create_request(Action.PLAY_AGAIN, {
            "room_id": room_id,
            "play_again": play_again
        }, session_token=self.session_token)

        response = self.send_request(msg)

        print()
        if not response:
            print("\n✗ Lost connection to server")
            return

        if response.status_code == StatusCode.SUCCESS:
            status = response.data.get('status')

            if status == 'waiting_for_opponent':
                print("⏳ Waiting for opponent's decision...")

                # Poll for opponent decision
                while True:
                    time.sleep(1)

                    # Check room status
                    check_msg = create_request(Action.LIST_ROOMS, {}, session_token=self.session_token)
                    check_response = self.send_request(check_msg)

                    if not check_response:
                        print("✗ Lost connection to server")
                        return

                    if check_response.status_code == StatusCode.SUCCESS:
                        rooms = check_response.data.get('rooms', [])
                        current_room = next((r for r in rooms if r['room_id'] == room_id), None)

                        if not current_room:
                            print("✗ Room has been closed")
                            input("\nPress Enter to continue...")
                            return

                        room_status = current_room.get('status', 'waiting')

                        if room_status == 'playing':
                            # Both agreed, game is restarting
                            print()
                            print("✓ Opponent agreed! Restarting game...")
                            time.sleep(2)
                            self.launch_game_client(game_name, current_room.get('game_server_port'))
                            # Recursively handle post-game again
                            self.handle_post_game(room_id, game_name)
                            return

                        elif room_status == 'finished':
                            # Check player count
                            player_count = len(current_room.get('players', []))
                            if player_count == 1:
                                # Opponent left
                                print()
                                print("✗ Your opponent left the room")
                                print()
                                print("Options:")
                                print("  1. Stay and wait for another opponent")
                                print("  2. Leave and delete the room")
                                print()

                                while True:
                                    option = input("Choose option (1/2): ").strip()
                                    if option in ['1', '2']:
                                        break
                                    print("Please enter 1 or 2")

                                if option == '1':
                                    print()
                                    print("⏳ Waiting for another player to join...")
                                    self.wait_in_room(room_id, game_name)
                                    return
                                else:
                                    # Leave room
                                    leave_msg = create_request(Action.LEAVE_ROOM, {
                                        "room_id": room_id
                                    }, session_token=self.session_token)
                                    self.send_request(leave_msg)
                                    print("✓ Left room")
                                    input("\nPress Enter to continue...")
                                    return

            elif status == 'both_declined':
                print("✗ Both players declined. Room closed.")
                input("\nPress Enter to continue...")
                return

            elif status == 'restarting':
                print("✓ Both players agreed! Restarting game...")
                time.sleep(2)
                port = response.data.get('game_server_port')
                if port:
                    self.launch_game_client(game_name, port)
                    # Recursively handle post-game again
                    self.handle_post_game(room_id, game_name)
                return

            elif status == 'opponent_declined':
                print("✗ Opponent declined to play again")
                print()
                print("Options:")
                print("  1. Stay and wait for another opponent")
                print("  2. Leave and delete the room")
                print()

                while True:
                    option = input("Choose option (1/2): ").strip()
                    if option in ['1', '2']:
                        break
                    print("Please enter 1 or 2")

                if option == '1':
                    print()
                    print("⏳ Waiting for another player to join...")
                    self.wait_in_room(room_id, game_name)
                else:
                    # Leave room
                    leave_msg = create_request(Action.LEAVE_ROOM, {
                        "room_id": room_id
                    }, session_token=self.session_token)
                    self.send_request(leave_msg)
                    print("✓ Left room")
                    input("\nPress Enter to continue...")
                return

            elif status == 'you_declined':
                print("✓ You left the room")
                input("\nPress Enter to continue...")
                return
        else:
            print(f"✗ Error: {response.error_msg}")
            input("\nPress Enter to continue...")

    # ==================== Browse Players ====================

    def browse_players(self):
        """Browse registered players"""
        self.clear_screen()
        print("=" * 50)
        print(" " * 17 + "PLAYER LIST")
        print("=" * 50)
        print()

        # Send request to lobby server
        msg = create_request(Action.LIST_PLAYERS, {}, session_token=self.session_token)
        response = self.send_request(msg)

        if not response:
            print("\n✗ Lost connection to server")
            input("\nPress Enter to continue...")
            return

        if response.status_code == StatusCode.SUCCESS:
            players = response.data.get('players', [])

            if not players:
                print("No players registered yet.")
            else:
                print(f"Total players: {len(players)}")
                print()
                print(f"{'Username':<20} {'Account Type':<15}")
                print("-" * 50)
                for player in players:
                    username = player.get('username', 'Unknown')
                    is_developer = player.get('is_developer', False)
                    account_type = 'Developer' if is_developer else 'Player'
                    print(f"{username:<20} {account_type:<15}")
        else:
            print(f"✗ Error: {response.error_msg}")

        print()
        input("Press Enter to continue...")

    # ==================== Rating and Review (P4) ====================

    def rate_game(self, game_id, game_name):
        """Rate and review a game (P4)"""
        self.clear_screen()
        print("=" * 50)
        print(f" Rate & Review: {game_name}")
        print("=" * 50)
        print()

        print("Rating (1-5 stars):")
        print("1 ★☆☆☆☆ - Poor")
        print("2 ★★☆☆☆ - Fair")
        print("3 ★★★☆☆ - Good")
        print("4 ★★★★☆ - Very Good")
        print("5 ★★★★★ - Excellent")
        print()

        rating_input = input("Enter rating (1-5, or 0 to cancel): ").strip()

        if rating_input == '0':
            return

        try:
            rating = int(rating_input)
            if rating < 1 or rating > 5:
                print("✗ Rating must be between 1 and 5")
                input("Press Enter to continue...")
                return
        except ValueError:
            print("✗ Invalid rating")
            input("Press Enter to continue...")
            return

        print()
        comment = input("Write a review (optional, press Enter to skip): ").strip()

        print()
        print("Submitting review...")

        # Send rating
        msg = create_request(Action.RATE_GAME, {
            "game_id": game_id,
            "rating": rating,
            "comment": comment
        }, session_token=self.session_token)

        response = self.send_request(msg)

        print()
        if response.status_code == StatusCode.SUCCESS:
            print(f"✓ {response.data['message']}")
            print("Thank you for your feedback!")
        else:
            print(f"✗ Failed to submit review: {response.error_msg}")

        input("\nPress Enter to continue...")

    # ==================== Plugin Management ====================

    def _init_plugin_system(self):
        """Initialize the plugin system after login."""
        try:
            from plugin_system import PluginLoader

            # Plugin directory and manifest per user
            plugins_dir = os.path.join(self.downloads_dir, "plugins")
            manifest_path = os.path.join(plugins_dir, "plugin_manifest.json")

            self.plugin_loader = PluginLoader(plugins_dir, manifest_path)

            # Load all enabled plugins
            self.plugin_loader.load_all_enabled()

            print(f"[Plugin] System initialized: {len(self.plugin_loader.list_loaded_plugins())} plugins loaded")
        except Exception as e:
            print(f"[Plugin] Failed to initialize plugin system: {e}")
            # Don't crash if plugin system fails
            self.plugin_loader = None

    def manage_plugins(self):
        """Plugin management UI (PL1)."""
        while True:
            self.clear_screen()
            print("=" * 50)
            print(" " * 15 + "PLUGIN MANAGER")
            print("=" * 50)
            print()

            if self.plugin_loader is None:
                print("✗ Plugin system not available")
                input("\nPress Enter to return...")
                return

            # Show installed plugins
            manifest_plugins = self.plugin_loader.manifest.list_plugins()
            loaded_plugins = {p.id: p for p in self.plugin_loader.list_loaded_plugins()}

            print("Installed Plugins:")
            print("-" * 50)

            if not manifest_plugins:
                print("  No plugins installed")
            else:
                for idx, (plugin_id, info) in enumerate(manifest_plugins.items(), 1):
                    status = "✓ ENABLED" if info.get('enabled', False) else "✗ DISABLED"
                    print(f"{idx}. {info['name']} v{info['version']} [{status}]")
                    print(f"   {info['description']}")
                    print()

            print("-" * 50)
            print("\n1. Install Plugin")
            print("2. Enable/Disable Plugin")
            print("3. Uninstall Plugin")
            print("4. Back to Lobby")
            print()

            choice = input("Select option (1-4): ").strip()

            if choice == '1':
                self._install_plugin_ui()
            elif choice == '2':
                self._toggle_plugin_ui(manifest_plugins)
            elif choice == '3':
                self._uninstall_plugin_ui(manifest_plugins)
            elif choice == '4':
                break

    def _install_plugin_ui(self):
        """UI for installing a plugin (PL2)."""
        self.clear_screen()
        print("=" * 50)
        print(" " * 15 + "INSTALL PLUGIN")
        print("=" * 50)
        print()

        # Show available plugins (simulated - in real app would fetch from server)
        print("Available Plugins:")
        print("-" * 50)
        print("1. Room Chat Plugin")
        print("   Enable chat in game rooms")
        print()
        print("0. Cancel")
        print()

        choice = input("Select plugin to install (0-1): ").strip()

        if choice == '1':
            # Install Room Chat Plugin
            self._install_room_chat_plugin()
        elif choice == '0':
            return

    def _install_room_chat_plugin(self):
        """Install the Room Chat Plugin."""
        try:
            plugin_info = {
                'id': 'room_chat',
                'name': 'Room Chat Plugin',
                'description': 'Enable chat in game rooms',
                'version': '1.0.0',
                'min_core_version': '1.0.0',
                'file': 'room_chat.py',
                'enabled': True
            }

            # In a real implementation, would download the plugin file
            # For now, we'll create it
            self._create_room_chat_plugin_file()

            # Install via plugin loader
            if self.plugin_loader.install_plugin('room_chat.py', plugin_info):
                print("\n✓ Room Chat Plugin installed successfully!")
            else:
                print("\n✗ Failed to install plugin")

        except Exception as e:
            print(f"\n✗ Error installing plugin: {e}")

        input("\nPress Enter to continue...")

    def _create_room_chat_plugin_file(self):
        """Create the room chat plugin file."""
        # Copy the plugin template to user's plugin directory
        plugin_template_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "plugins",
            "room_chat.py"
        )

        dest_path = os.path.join(
            self.plugin_loader.plugins_dir,
            "room_chat.py"
        )

        # Copy the file if template exists
        if os.path.exists(plugin_template_path):
            shutil.copy(plugin_template_path, dest_path)
        else:
            # Create a minimal version if template doesn't exist
            print("[Plugin] Warning: Template not found, creating minimal plugin")
            # The plugin file should already exist in plugins/ directory

    def _toggle_plugin_ui(self, manifest_plugins):
        """UI for enabling/disabling a plugin."""
        if not manifest_plugins:
            print("\nNo plugins installed!")
            input("\nPress Enter to continue...")
            return

        self.clear_screen()
        print("=" * 50)
        print(" " * 12 + "ENABLE/DISABLE PLUGIN")
        print("=" * 50)
        print()

        # Show plugins
        plugin_list = list(manifest_plugins.items())
        for idx, (plugin_id, info) in enumerate(plugin_list, 1):
            status = "ENABLED" if info.get('enabled', False) else "DISABLED"
            print(f"{idx}. {info['name']} [{status}]")

        print("\n0. Cancel")
        print()

        choice = input(f"Select plugin (0-{len(plugin_list)}): ").strip()

        try:
            idx = int(choice)
            if idx == 0:
                return
            if 1 <= idx <= len(plugin_list):
                plugin_id, info = plugin_list[idx - 1]
                is_enabled = info.get('enabled', False)

                if is_enabled:
                    # Disable
                    if self.plugin_loader.unload_plugin(plugin_id):
                        print(f"\n✓ {info['name']} disabled")
                    else:
                        print(f"\n✗ Failed to disable plugin")
                else:
                    # Enable
                    if self.plugin_loader.load_plugin(plugin_id, info.get('file', f"{plugin_id}.py")):
                        print(f"\n✓ {info['name']} enabled")
                    else:
                        print(f"\n✗ Failed to enable plugin")
        except ValueError:
            print("\n✗ Invalid selection")

        input("\nPress Enter to continue...")

    def _uninstall_plugin_ui(self, manifest_plugins):
        """UI for uninstalling a plugin (PL2)."""
        if not manifest_plugins:
            print("\nNo plugins installed!")
            input("\nPress Enter to continue...")
            return

        self.clear_screen()
        print("=" * 50)
        print(" " * 14 + "UNINSTALL PLUGIN")
        print("=" * 50)
        print()

        # Show plugins
        plugin_list = list(manifest_plugins.items())
        for idx, (plugin_id, info) in enumerate(plugin_list, 1):
            print(f"{idx}. {info['name']}")

        print("\n0. Cancel")
        print()

        choice = input(f"Select plugin to uninstall (0-{len(plugin_list)}): ").strip()

        try:
            idx = int(choice)
            if idx == 0:
                return
            if 1 <= idx <= len(plugin_list):
                plugin_id, info = plugin_list[idx - 1]

                confirm = input(f"\nAre you sure you want to uninstall {info['name']}? (y/n): ").strip().lower()
                if confirm == 'y':
                    if self.plugin_loader.uninstall_plugin(plugin_id):
                        # Delete plugin file
                        plugin_file = os.path.join(self.plugin_loader.plugins_dir, info.get('file', f"{plugin_id}.py"))
                        if os.path.exists(plugin_file):
                            os.remove(plugin_file)
                        print(f"\n✓ {info['name']} uninstalled")
                    else:
                        print(f"\n✗ Failed to uninstall plugin")
        except ValueError:
            print("\n✗ Invalid selection")

        input("\nPress Enter to continue...")

    def _trigger_plugin_hook(self, hook_name: str, **kwargs):
        """
        Trigger a plugin hook if plugin system is available.

        This is a convenience method that safely calls plugins even if
        the plugin system is not initialized.

        Args:
            hook_name: Name of the hook to trigger
            **kwargs: Arguments to pass to plugins
        """
        if self.plugin_loader:
            try:
                return self.plugin_loader.trigger_hook(hook_name, **kwargs)
            except Exception as e:
                # Error isolation - plugin errors don't affect core functionality
                print(f"[Plugin] Hook error: {e}")
        return {}

    def _get_plugin_ui(self, hook_name: str, **kwargs) -> Optional[str]:
        """
        Get aggregated UI output from plugins.

        Args:
            hook_name: Name of the rendering hook
            **kwargs: Arguments to pass to plugins

        Returns:
            Combined string output, or None
        """
        if self.plugin_loader:
            try:
                return self.plugin_loader.trigger_hook_with_aggregation(hook_name, **kwargs)
            except Exception as e:
                print(f"[Plugin] UI render error: {e}")
        return None

    def send_plugin_message(self, room_id: int, plugin_id: str, data: dict):
        """
        Send a plugin message to the server to broadcast to room members.

        Args:
            room_id: Room ID
            plugin_id: Plugin identifier
            data: Message data to send
        """
        try:
            # Create a plugin message request
            msg = create_request(Action.PLUGIN_MESSAGE, {
                "room_id": room_id,
                "plugin_id": plugin_id,
                "data": data
            }, session_token=self.session_token)

            # Wait for response to keep connection alive
            response = self.send_request(msg)

            if not response or response.status_code != StatusCode.SUCCESS:
                error = response.error_msg if response else "No response"
                print(f"[Plugin] Failed to send message: {error}")
        except Exception as e:
            print(f"[Plugin] Failed to send message: {e}")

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
                            pass  # Continue to lobby menu
                    elif choice == '3':
                        print("\nGoodbye!")
                        break
                    else:
                        print("Invalid option!")
                        input("Press Enter to continue...")

                else:
                    # Logged in - show lobby menu
                    choice = self.show_lobby_menu()

                    if choice == '1':
                        self.browse_store()
                    elif choice == '2':
                        self.list_downloaded_games()
                    elif choice == '3':
                        self.manage_rooms()
                    elif choice == '4':
                        self.browse_players()
                    elif choice == '5':
                        self.manage_plugins()
                    elif choice == '6':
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

    parser = argparse.ArgumentParser(description='Lobby Client for Game Store')
    parser.add_argument('--host', default='localhost', help='Server host')
    parser.add_argument('--port', type=int, default=8002, help='Server port')

    args = parser.parse_args()

    print("\n" + "="*50)
    print("  GAME STORE - LOBBY CLIENT")
    print("="*50)

    client = LobbyClient(args.host, args.port, None)
    client.run()


if __name__ == "__main__":
    main()
