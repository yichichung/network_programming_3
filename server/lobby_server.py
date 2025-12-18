"""
Lobby Server - Handles player operations and game rooms

This server handles:
- Player authentication
- Game browsing (P1)
- Game downloads (P2)
- Room creation and management (P3)
- Game ratings and reviews (P4)
"""

import socket
import sys
import os
import json
import threading
import shutil
import zipfile
import subprocess
import random
from typing import Dict, List
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import (
    Protocol, MessageType, Action, StatusCode,
    create_response, create_notification
)
from db_client import DatabaseClient


class Room:
    """Represents a game room"""
    def __init__(self, room_id, game_id, game_name, host_id, host_name, max_players, min_players=2, game_path=None):
        self.room_id = room_id
        self.game_id = game_id
        self.game_name = game_name
        self.host_id = host_id
        self.host_name = host_name
        self.max_players = max_players
        self.min_players = min_players
        self.players = {host_id: host_name}  # player_id: player_name
        self.game_server_port = None
        self.game_server_process = None
        self.game_path = game_path
        self.status = 'waiting'  # waiting, playing, finished
        self.play_again_responses = {}  # player_id: bool
        self.plugin_messages = []  # List of plugin messages

    def is_full(self):
        """Check if room is full"""
        return len(self.players) >= self.max_players

    def add_player(self, player_id, player_name):
        """Add a player to the room"""
        if len(self.players) >= self.max_players:
            return False, "Room is full"
        if player_id in self.players:
            return False, "Player already in room"

        self.players[player_id] = player_name
        return True, "Joined successfully"

    def remove_player(self, player_id):
        """Remove a player from the room"""
        if player_id in self.players:
            del self.players[player_id]
            # Also remove from play_again_responses if present
            if player_id in self.play_again_responses:
                del self.play_again_responses[player_id]
            return True
        return False

    def start_game_server(self):
        """Start the game server for this room"""
        if not self.game_path or not os.path.exists(self.game_path):
            error_msg = "Game files not found (game_path is None or directory does not exist)"
            return False, None, error_msg

        # Find available port (random port in range 9000-9999)
        port = random.randint(9000, 9999)

        # Determine game server entry point

        # 1. Check for standard Python server structure: [game_path]/game_server/game_server.py
        server_script = os.path.join(self.game_path, 'game_server', 'game_server.py')

        if not os.path.exists(server_script):
            # 2. Check for alternative Python server structure: [game_path]/game_server.py
            server_script = os.path.join(self.game_path, 'game_server.py')

        if os.path.exists(server_script):
            # Python game server found
            try:
                self.game_server_process = subprocess.Popen(
                    ['python3', server_script, str(port)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                self.game_server_port = port
                self.status = 'playing'
                print(f"[Lobby] Game server started on port {port}")
                return True, port, None
            except Exception as e:
                error_msg = f"Failed to start Python game server process: {e}"
                return False, None, error_msg

        # 3. Check for compiled binary (e.g., [game_path]/host)
        server_binary = os.path.join(self.game_path, 'host')

        if os.path.exists(server_binary):
            # Binary server found
            try:
                self.game_server_process = subprocess.Popen(
                    [server_binary, str(port)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                self.game_server_port = port
                self.status = 'playing'
                print(f"[Lobby] Game server started on port {port}")
                return True, port, None
            except Exception as e:
                error_msg = f"Failed to start binary game server process: {e}"
                return False, None, error_msg

        # Final return if no entry point was found
        final_error_msg = "No game server found (None of the expected scripts or binaries exist)"
        return False, None, final_error_msg

    def stop_game_server(self):
        """Stop the game server"""
        if self.game_server_process:
            self.game_server_process.terminate()
            self.game_server_process.wait(timeout=5)
            self.game_server_process = None
            self.status = 'finished'

    def remove_player(self, player_id):
        """Remove a player from the room"""
        if player_id in self.players:
            del self.players[player_id]
            return True
        return False

    def to_dict(self):
        """Convert room to dictionary"""
        return {
            'room_id': self.room_id,
            'game_id': self.game_id,
            'game_name': self.game_name,
            'host': self.host_name,
            'players': list(self.players.values()),
            'player_count': len(self.players),
            'max_players': self.max_players,
            'min_players': self.min_players,
            'status': self.status,
            'game_server_port': self.game_server_port,
            'plugin_messages': self.plugin_messages
        }


class LobbyServer:
    """Server handling player operations and game lobby"""

    def __init__(self, host='0.0.0.0', port=8002, upload_dir='uploaded_games', db_host='127.0.0.1', db_port=8000):
        self.host = host
        self.port = port
        self.upload_dir = upload_dir

        # Connect to database server
        self.db = DatabaseClient(db_host, db_port)
        if not self.db.connect():
            raise Exception("Failed to connect to Database Server")

        # Room management
        self.rooms: Dict[int, Room] = {}
        self.room_counter = 0
        self.rooms_lock = threading.Lock()

    def start(self):
        """Start the lobby server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        server_socket.listen(5)

        print(f"Lobby Server listening on {self.host}:{self.port}")

        try:
            while True:
                client_socket, addr = server_socket.accept()
                print(f"[Lobby] Connection from {addr}")

                # Handle each client in a separate thread
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, addr)
                )
                client_thread.daemon = True
                client_thread.start()

        except KeyboardInterrupt:
            print("\nShutting down Lobby Server...")
        finally:
            server_socket.close()

    def handle_client(self, client_socket, addr):
        """Handle client connection"""
        try:
            while True:
                # Receive message from client
                message = Protocol.receive_message(client_socket)
                if not message:
                    break

                # Process message and get response
                response = self.process_message(message)

                # Send response back to client
                if response:
                    Protocol.send_message(client_socket, response)

                    # Handle file download if this was a successful DOWNLOAD_GAME request
                    if (message.action == Action.DOWNLOAD_GAME and
                        response.status_code == StatusCode.SUCCESS):
                        # Send the game files after the response
                        file_path = response.data.get('file_path')
                        if file_path:
                            self.send_game_files(client_socket, file_path)

                    # Handle file upload if this was a successful UPLOAD_GAME request
                    elif (message.action == Action.UPLOAD_GAME and
                          response.status_code == StatusCode.SUCCESS):
                        # Receive the game files from client
                        upload_path = response.data.get('upload_path')
                        if upload_path:
                            self.receive_game_files(client_socket, upload_path)

        except Exception as e:
            import traceback
            print(f"[Lobby] Error handling client {addr}: {e}")
            traceback.print_exc()
        finally:
            print(f"[Lobby] Closing connection from {addr}")
            client_socket.close()

    def process_message(self, message):
        """Process incoming message and return response"""

        # ==================== Authentication ====================
        if message.action == Action.REGISTER:
            return self.handle_register(message)

        elif message.action == Action.LOGIN:
            return self.handle_login(message)

        elif message.action == Action.LOGOUT:
            return self.handle_logout(message)

        # ==================== Developer Actions ====================
        elif message.action == Action.UPLOAD_GAME:
            return self.handle_upload_game(message)

        elif message.action == Action.UPDATE_GAME:
            return self.handle_update_game(message)

        elif message.action == Action.REMOVE_GAME:
            return self.handle_remove_game(message)

        elif message.action == Action.LIST_MY_GAMES:
            return self.handle_list_my_games(message)

        # ==================== Game Browsing ====================
        elif message.action == Action.LIST_GAMES:
            return self.handle_list_games(message)

        elif message.action == Action.GET_GAME_INFO:
            return self.handle_get_game_info(message)

        elif message.action == Action.GET_REVIEWS:
            return self.handle_get_reviews(message)

        # ==================== Game Download ====================
        elif message.action == Action.DOWNLOAD_GAME:
            return self.handle_download_game(message)

        # ==================== Player List ====================
        elif message.action == Action.LIST_PLAYERS:
            return self.handle_list_players(message)

        # ==================== Room Management ====================
        elif message.action == Action.LIST_ROOMS:
            return self.handle_list_rooms(message)

        elif message.action == Action.CREATE_ROOM:
            return self.handle_create_room(message)

        elif message.action == Action.JOIN_ROOM:
            return self.handle_join_room(message)

        elif message.action == Action.LEAVE_ROOM:
            return self.handle_leave_room(message)

        elif message.action == Action.START_GAME:
            return self.handle_start_game(message)

        elif message.action == Action.PLAY_AGAIN:
            return self.handle_play_again(message)

        # ==================== Reviews ====================
        elif message.action == Action.RATE_GAME:
            return self.handle_rate_game(message)

        # ==================== Plugin System ====================
        elif message.action == Action.PLUGIN_MESSAGE:
            return self.handle_plugin_message(message)

        else:
            return create_response(
                message.action,
                StatusCode.BAD_REQUEST,
                error_msg="Unknown action"
            )

    # ==================== Authentication Handlers ====================

    def handle_register(self, message):
        """Handle player and developer registration"""
        username = message.data.get("username")
        password = message.data.get("password")
        user_type = message.data.get("user_type", "player")  # default to player

        if not username or not password:
            return create_response(
                Action.REGISTER,
                StatusCode.BAD_REQUEST,
                error_msg="Username and password required"
            )

        # Register as player or developer based on user_type
        if user_type == "developer":
            success, msg = self.db.register_developer(username, password)
        else:
            success, msg = self.db.register_player(username, password)

        if success:
            return create_response(
                Action.REGISTER,
                StatusCode.CREATED,
                {"message": msg}
            )
        else:
            return create_response(
                Action.REGISTER,
                StatusCode.CONFLICT,
                error_msg=msg
            )

    def handle_login(self, message):
        """Handle player and developer login"""
        username = message.data.get("username")
        password = message.data.get("password")
        user_type = message.data.get("user_type", "player")  # default to player

        if not username or not password:
            return create_response(
                Action.LOGIN,
                StatusCode.BAD_REQUEST,
                error_msg="Username and password required"
            )

        # Login as player or developer based on user_type
        if user_type == "developer":
            success, user_id, session_token = self.db.login_developer(username, password)
        else:
            success, user_id, session_token = self.db.login_player(username, password)

        if success:
            return create_response(
                Action.LOGIN,
                StatusCode.SUCCESS,
                {
                    "user_id": user_id,
                    "username": username,
                    "session_token": session_token
                }
            )
        else:
            return create_response(
                Action.LOGIN,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid username or password"
            )

    def handle_logout(self, message):
        """Handle player logout"""
        session_token = message.session_token

        if not session_token:
            return create_response(
                Action.LOGOUT,
                StatusCode.BAD_REQUEST,
                error_msg="Session token required"
            )

        success = self.db.logout(session_token)

        if success:
            return create_response(
                Action.LOGOUT,
                StatusCode.SUCCESS,
                {"message": "Logged out successfully"}
            )
        else:
            return create_response(
                Action.LOGOUT,
                StatusCode.SERVER_ERROR,
                error_msg="Logout failed"
            )

    # ==================== Game Browsing Handlers (P1) ====================

    def handle_list_games(self, message):
        """Handle game listing (P1)"""
        games = self.db.get_all_active_games()

        return create_response(
            Action.LIST_GAMES,
            StatusCode.SUCCESS,
            {"games": games}
        )

    def handle_get_game_info(self, message):
        """Handle get game details (P1)"""
        game_id = message.data.get("game_id")

        if not game_id:
            return create_response(
                Action.GET_GAME_INFO,
                StatusCode.BAD_REQUEST,
                error_msg="game_id required"
            )

        game_info = self.db.get_game_info(game_id)

        if game_info:
            return create_response(
                Action.GET_GAME_INFO,
                StatusCode.SUCCESS,
                {"game": game_info}
            )
        else:
            return create_response(
                Action.GET_GAME_INFO,
                StatusCode.NOT_FOUND,
                error_msg="Game not found"
            )

    def handle_get_reviews(self, message):
        """Handle get game reviews (P1)"""
        game_id = message.data.get("game_id")

        if not game_id:
            return create_response(
                Action.GET_REVIEWS,
                StatusCode.BAD_REQUEST,
                error_msg="game_id required"
            )

        reviews = self.db.get_game_reviews(game_id)

        return create_response(
            Action.GET_REVIEWS,
            StatusCode.SUCCESS,
            {"reviews": reviews}
        )

    # ==================== Game Download Handler (P2) ====================

    def handle_download_game(self, message):
        """Handle game download request (P2)"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.DOWNLOAD_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.DOWNLOAD_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get game info
        game_id = message.data.get("game_id")
        if not game_id:
            return create_response(
                Action.DOWNLOAD_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="game_id required"
            )

        game_info = self.db.get_game_info(game_id)
        if not game_info:
            return create_response(
                Action.DOWNLOAD_GAME,
                StatusCode.NOT_FOUND,
                error_msg="Game not found"
            )

        if not game_info['is_active']:
            return create_response(
                Action.DOWNLOAD_GAME,
                StatusCode.FORBIDDEN,
                error_msg="Game is no longer available"
            )

        # Get game file path
        file_path = game_info['file_path']
        if not os.path.exists(file_path):
            return create_response(
                Action.DOWNLOAD_GAME,
                StatusCode.NOT_FOUND,
                error_msg="Game files not found on server"
            )

        return create_response(
            Action.DOWNLOAD_GAME,
            StatusCode.SUCCESS,
            {
                "game_name": game_info['name'],
                "version": game_info['version'],
                "file_path": file_path
            }
        )

    def send_game_files(self, client_socket, game_dir):
        """Send game files to client"""
        try:
            # Create a temporary zip file
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
                zip_path = tmp.name

            # Zip the game directory
            shutil.make_archive(zip_path[:-4], 'zip', game_dir)

            # Send the zip file
            Protocol.send_file(client_socket, zip_path)

            # Clean up
            os.remove(zip_path)

            print(f"[Lobby] Sent game files from {game_dir}")

        except Exception as e:
            print(f"[Lobby] Error sending game files: {e}")

    def receive_game_files(self, client_socket, upload_dir):
        """Receive game files from client"""
        try:
            import tempfile
            import zipfile

            # Create temporary file for receiving zip
            with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
                zip_path = tmp.name

            # Receive the zip file from client
            if not Protocol.receive_file(client_socket, zip_path):
                print(f"[Lobby] Failed to receive game files")
                os.remove(zip_path)
                return

            # Extract zip contents to upload directory
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(upload_dir)

            # Clean up
            os.remove(zip_path)

            print(f"[Lobby] Successfully received and extracted game files to {upload_dir}")

        except Exception as e:
            print(f"[Lobby] Error receiving game files: {e}")

    # ==================== Room Management Handlers (P3) ====================

    def handle_list_rooms(self, message):
        """List all active rooms"""
        with self.rooms_lock:
            rooms_list = [room.to_dict() for room in self.rooms.values()]

        return create_response(
            Action.LIST_ROOMS,
            StatusCode.SUCCESS,
            {"rooms": rooms_list}
        )

    # ==================== Player List Handler ====================

    def handle_list_players(self, message):
        """Handle listing all registered players"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.LIST_PLAYERS,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.LIST_PLAYERS,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Request player list from database
        players = self.db.list_players()

        if players is None:
            return create_response(
                Action.LIST_PLAYERS,
                StatusCode.SERVER_ERROR,
                error_msg="Failed to retrieve player list"
            )

        return create_response(
            Action.LIST_PLAYERS,
            StatusCode.SUCCESS,
            {"players": players}
        )

    def handle_create_room(self, message):
        """Handle room creation (P3)"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.CREATE_ROOM,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.CREATE_ROOM,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        game_id = message.data.get("game_id")
        room_name = message.data.get("room_name", "New Room")
        player_name = message.data.get("player_name", f"Player{player_id}")

        if not game_id:
            return create_response(
                Action.CREATE_ROOM,
                StatusCode.BAD_REQUEST,
                error_msg="game_id required"
            )

        # Get game info
        game_info = self.db.get_game_info(game_id)
        if not game_info:
            return create_response(
                Action.CREATE_ROOM,
                StatusCode.NOT_FOUND,
                error_msg="Game not found"
            )

        if not game_info['is_active']:
            return create_response(
                Action.CREATE_ROOM,
                StatusCode.FORBIDDEN,
                error_msg="Game is no longer available"
            )

        # Create room
        with self.rooms_lock:
            self.room_counter += 1
            room_id = self.room_counter

            room = Room(
                room_id=room_id,
                game_id=game_id,
                game_name=game_info['name'],
                host_id=player_id,
                host_name=player_name,
                max_players=game_info['max_players'],
                min_players=game_info.get('min_players', 2),
                game_path=game_info['file_path']
            )

            self.rooms[room_id] = room

        print(f"[Lobby] Room {room_id} created for game '{game_info['name']}' by {player_name}")

        return create_response(
            Action.CREATE_ROOM,
            StatusCode.SUCCESS,
            {
                "message": "Room created successfully",
                "room": room.to_dict()
            }
        )

    def handle_join_room(self, message):
        """Handle joining a room"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.JOIN_ROOM,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.JOIN_ROOM,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        room_id = message.data.get("room_id")
        player_name = message.data.get("player_name", f"Player{player_id}")

        if not room_id:
            return create_response(
                Action.JOIN_ROOM,
                StatusCode.BAD_REQUEST,
                error_msg="room_id required"
            )

        with self.rooms_lock:
            if room_id not in self.rooms:
                return create_response(
                    Action.JOIN_ROOM,
                    StatusCode.NOT_FOUND,
                    error_msg="Room not found"
                )

            room = self.rooms[room_id]

            # Check if player is already in the room (rejoining)
            is_rejoining = player_id in room.players

            if not is_rejoining:
                success, msg = room.add_player(player_id, player_name)
                if not success:
                    return create_response(
                        Action.JOIN_ROOM,
                        StatusCode.CONFLICT,
                        error_msg=msg
                    )
            else:
                msg = "Rejoined successfully"

            # Check if game is already running (for reconnections)
            game_started = False

            # Don't auto-start - players must press ENTER to start
            # This gives time for chat, strategy discussion, etc.
            if room.status == 'playing':
                # Game already started, let them reconnect
                game_started = True

        print(f"[Lobby] {player_name} joined room {room_id}")

        response_data = {
            "message": msg,
            "room": room.to_dict(),
            "game_started": game_started
        }

        return create_response(
            Action.JOIN_ROOM,
            StatusCode.SUCCESS,
            response_data
        )

    def handle_leave_room(self, message):
        """Handle leaving a room"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.LEAVE_ROOM,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.LEAVE_ROOM,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        room_id = message.data.get("room_id")

        if not room_id:
            return create_response(
                Action.LEAVE_ROOM,
                StatusCode.BAD_REQUEST,
                error_msg="room_id required"
            )

        with self.rooms_lock:
            if room_id not in self.rooms:
                return create_response(
                    Action.LEAVE_ROOM,
                    StatusCode.NOT_FOUND,
                    error_msg="Room not found"
                )

            room = self.rooms[room_id]
            success = room.remove_player(player_id)

            if not success:
                return create_response(
                    Action.LEAVE_ROOM,
                    StatusCode.BAD_REQUEST,
                    error_msg="You are not in this room"
                )

            # Delete room if empty
            if len(room.players) == 0:
                del self.rooms[room_id]
                print(f"[Lobby] Room {room_id} deleted (empty)")

        print(f"[Lobby] Player {player_id} left room {room_id}")

        return create_response(
            Action.LEAVE_ROOM,
            StatusCode.SUCCESS,
            {"message": "Left room successfully"}
        )

    def handle_start_game(self, message):
        """Handle manual game start by room host"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.START_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.START_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        room_id = message.data.get("room_id")

        if not room_id:
            return create_response(
                Action.START_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="room_id required"
            )

        with self.rooms_lock:
            if room_id not in self.rooms:
                return create_response(
                    Action.START_GAME,
                    StatusCode.NOT_FOUND,
                    error_msg="Room not found"
                )

            room = self.rooms[room_id]

            # Check if requester is the host
            if room.host_id != player_id:
                return create_response(
                    Action.START_GAME,
                    StatusCode.FORBIDDEN,
                    error_msg="Only the room host can start the game"
                )

            # Check if game is already running
            if room.status == 'playing':
                return create_response(
                    Action.START_GAME,
                    StatusCode.CONFLICT,
                    error_msg="Game is already running"
                )

            # Get game info to check min_players
            game_info = self.db.get_game_info(room.game_id)
            if not game_info:
                return create_response(
                    Action.START_GAME,
                    StatusCode.NOT_FOUND,
                    error_msg="Game not found"
                )

            min_players = game_info.get('min_players', 2)
            current_players = len(room.players)

            # Check if we have minimum players
            if current_players < min_players:
                return create_response(
                    Action.START_GAME,
                    StatusCode.BAD_REQUEST,
                    error_msg=f"Need at least {min_players} players (currently {current_players})"
                )

            # Start game server
            success, port, error = room.start_game_server()
            if not success:
                return create_response(
                    Action.START_GAME,
                    StatusCode.SERVER_ERROR,
                    error_msg=f"Failed to start game server: {error}"
                )

            print(f"[Lobby] Game manually started for room {room_id} on port {port} by host (player {player_id})")

        return create_response(
            Action.START_GAME,
            StatusCode.SUCCESS,
            {
                "message": "Game started successfully",
                "room": room.to_dict()
            }
        )

    def handle_play_again(self, message):
        """Handle play again request after game ends"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.PLAY_AGAIN,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.PLAY_AGAIN,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        room_id = message.data.get("room_id")
        play_again = message.data.get("play_again", False)

        if room_id is None:
            return create_response(
                Action.PLAY_AGAIN,
                StatusCode.BAD_REQUEST,
                error_msg="room_id required"
            )

        with self.rooms_lock:
            if room_id not in self.rooms:
                return create_response(
                    Action.PLAY_AGAIN,
                    StatusCode.NOT_FOUND,
                    error_msg="Room not found"
                )

            room = self.rooms[room_id]

            # Verify player is in room
            if player_id not in room.players:
                return create_response(
                    Action.PLAY_AGAIN,
                    StatusCode.BAD_REQUEST,
                    error_msg="You are not in this room"
                )

            # Mark room as finished (if not already)
            if room.status == 'playing':
                room.status = 'finished'
                # Stop the old game server if it's running
                if room.game_server_process:
                    try:
                        room.game_server_process.terminate()
                        room.game_server_process.wait(timeout=2)
                    except:
                        try:
                            room.game_server_process.kill()
                        except:
                            pass
                    room.game_server_process = None
                print(f"[Lobby] Room {room_id} marked as finished")

            # Record player's decision
            room.play_again_responses[player_id] = play_again

            print(f"[Lobby] Player {player_id} play_again={play_again} in room {room_id}")

            # If player declined, remove them from room
            if not play_again:
                room.remove_player(player_id)
                print(f"[Lobby] Player {player_id} left room {room_id} (declined play again)")

                # Check if room is now empty
                if len(room.players) == 0:
                    del self.rooms[room_id]
                    print(f"[Lobby] Room {room_id} deleted (empty)")
                    return create_response(
                        Action.PLAY_AGAIN,
                        StatusCode.SUCCESS,
                        {"status": "you_declined", "message": "Room closed"}
                    )

                return create_response(
                    Action.PLAY_AGAIN,
                    StatusCode.SUCCESS,
                    {"status": "you_declined"}
                )

            # Player agreed - check if all players have responded
            players_responded = set(room.play_again_responses.keys())
            current_players = set(room.players.keys())

            if players_responded == current_players:
                # All players responded
                all_agreed = all(room.play_again_responses.values())

                if all_agreed:
                    # All players agreed - restart game
                    print(f"[Lobby] All players agreed to play again in room {room_id}")

                    # Clear play again responses for next round
                    room.play_again_responses.clear()

                    # Restart game server
                    success, port, error = room.start_game_server()

                    if success:
                        return create_response(
                            Action.PLAY_AGAIN,
                            StatusCode.SUCCESS,
                            {
                                "status": "restarting",
                                "game_server_port": port,
                                "message": "Game restarting"
                            }
                        )
                    else:
                        room.status = 'finished'
                        return create_response(
                            Action.PLAY_AGAIN,
                            StatusCode.SERVER_ERROR,
                            error_msg=f"Failed to restart game server: {error}"
                        )
                else:
                    # Not all agreed - some declined
                    print(f"[Lobby] Not all players agreed in room {room_id}")

                    # Find who declined and remove them
                    declined_players = [pid for pid, agreed in room.play_again_responses.items() if not agreed]
                    for pid in declined_players:
                        room.remove_player(pid)

                    # Clear responses
                    room.play_again_responses.clear()

                    # Check if room is empty
                    if len(room.players) == 0:
                        del self.rooms[room_id]
                        print(f"[Lobby] Room {room_id} deleted (all declined)")
                        return create_response(
                            Action.PLAY_AGAIN,
                            StatusCode.SUCCESS,
                            {"status": "both_declined", "message": "Room closed"}
                        )

                    # Room has players who agreed but opponent(s) declined
                    return create_response(
                        Action.PLAY_AGAIN,
                        StatusCode.SUCCESS,
                        {"status": "opponent_declined"}
                    )
            else:
                # Waiting for other players to respond
                return create_response(
                    Action.PLAY_AGAIN,
                    StatusCode.SUCCESS,
                    {"status": "waiting_for_opponent"}
                )

    # ==================== Review Handler (P4) ====================

    def handle_rate_game(self, message):
        """Handle game rating and review (P4)"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.RATE_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, player_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.RATE_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        game_id = message.data.get("game_id")
        rating = message.data.get("rating")
        comment = message.data.get("comment", "")

        if not game_id or rating is None:
            return create_response(
                Action.RATE_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="game_id and rating required"
            )

        if not (1 <= rating <= 5):
            return create_response(
                Action.RATE_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="Rating must be between 1 and 5"
            )

        # Add review
        success, msg = self.db.add_review(game_id, player_id, rating, comment)

        if success:
            return create_response(
                Action.RATE_GAME,
                StatusCode.SUCCESS,
                {"message": msg}
            )
        else:
            return create_response(
                Action.RATE_GAME,
                StatusCode.SERVER_ERROR,
                error_msg=msg
            )

    def handle_plugin_message(self, message):
        """Handle plugin messages and broadcast to room members"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.PLUGIN_MESSAGE,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, sender_id = self.db.verify_session(session_token)
        if not valid:
            return create_response(
                Action.PLUGIN_MESSAGE,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get parameters
        room_id = message.data.get("room_id")
        plugin_id = message.data.get("plugin_id")
        data = message.data.get("data", {})

        if not room_id or not plugin_id:
            return create_response(
                Action.PLUGIN_MESSAGE,
                StatusCode.BAD_REQUEST,
                error_msg="room_id and plugin_id required"
            )

        # Find room and store message
        with self.rooms_lock:
            room = self.rooms.get(room_id)
            if not room:
                return create_response(
                    Action.PLUGIN_MESSAGE,
                    StatusCode.NOT_FOUND,
                    error_msg="Room not found"
                )

            # Verify sender is in room
            if sender_id not in room.players:
                return create_response(
                    Action.PLUGIN_MESSAGE,
                    StatusCode.FORBIDDEN,
                    error_msg="You are not in this room"
                )

            # Store the plugin message for clients to retrieve
            room.plugin_messages.append({
                'plugin_id': plugin_id,
                'data': data,
                'sender_id': sender_id
            })

            # Keep only last 50 messages to prevent memory issues
            if len(room.plugin_messages) > 50:
                room.plugin_messages = room.plugin_messages[-50:]

        return create_response(
            Action.PLUGIN_MESSAGE,
            StatusCode.SUCCESS,
            {"message": "Plugin message received"}
        )

    # ==================== Developer Handlers ====================

    def handle_upload_game(self, message):
        """Handle game upload (D1)"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.UPLOAD_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, developer_id = self.db.verify_session(session_token, 'developer')
        if not valid:
            return create_response(
                Action.UPLOAD_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Extract game metadata
        game_config = message.data.get("game_config")
        if not game_config:
            return create_response(
                Action.UPLOAD_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="game_config required"
            )

        # Validate required fields
        required_fields = ['name', 'version', 'description', 'game_type', 'min_players', 'max_players']
        for field in required_fields:
            if field not in game_config:
                return create_response(
                    Action.UPLOAD_GAME,
                    StatusCode.BAD_REQUEST,
                    error_msg=f"Missing required field: {field}"
                )

        # Create game entry in database
        success, game_id, msg = self.db.create_game(
            name=game_config['name'],
            developer_id=developer_id,
            description=game_config['description'],
            game_type=game_config['game_type'],
            min_players=game_config['min_players'],
            max_players=game_config['max_players']
        )

        if not success:
            return create_response(
                Action.UPLOAD_GAME,
                StatusCode.SERVER_ERROR,
                error_msg=msg
            )

        # Create directory for game files
        version = game_config['version']
        game_dir = os.path.join(self.upload_dir, f"{game_config['name']}_v{version}")
        # Convert to absolute path
        game_dir = os.path.abspath(game_dir)
        os.makedirs(game_dir, exist_ok=True)

        # Save game config
        config_path = os.path.join(game_dir, 'game_config.json')
        with open(config_path, 'w') as f:
            json.dump(game_config, f, indent=2)

        # Add version to database
        success, msg = self.db.add_game_version(game_id, version, game_dir)

        if not success:
            # Cleanup
            shutil.rmtree(game_dir, ignore_errors=True)
            return create_response(
                Action.UPLOAD_GAME,
                StatusCode.SERVER_ERROR,
                error_msg=msg
            )

        # Return success and await file upload
        return create_response(
            Action.UPLOAD_GAME,
            StatusCode.SUCCESS,
            {
                "message": "Game created, ready to receive files",
                "game_id": game_id,
                "upload_path": game_dir
            }
        )

    def handle_update_game(self, message):
        """Handle game update (D2)"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.UPDATE_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, developer_id = self.db.verify_session(session_token, 'developer')
        if not valid:
            return create_response(
                Action.UPDATE_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get game_id and new version info
        game_id = message.data.get("game_id")
        new_version = message.data.get("version")
        game_config = message.data.get("game_config")

        if not all([game_id, new_version, game_config]):
            return create_response(
                Action.UPDATE_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="game_id, version, and game_config required"
            )

        # Verify ownership
        game_info = self.db.get_game_info(game_id)
        if not game_info:
            return create_response(
                Action.UPDATE_GAME,
                StatusCode.NOT_FOUND,
                error_msg="Game not found"
            )

        # Check ownership through developer_games
        dev_games = self.db.get_developer_games(developer_id)
        if not any(g['id'] == game_id for g in dev_games):
            return create_response(
                Action.UPDATE_GAME,
                StatusCode.FORBIDDEN,
                error_msg="You don't have permission to update this game"
            )

        # Create directory for new version
        game_name = game_config.get('name', game_info['name'])
        game_dir = os.path.join(self.upload_dir, f"{game_name}_v{new_version}")
        # Convert to absolute path
        game_dir = os.path.abspath(game_dir)
        os.makedirs(game_dir, exist_ok=True)

        # Save game config
        config_path = os.path.join(game_dir, 'game_config.json')
        with open(config_path, 'w') as f:
            json.dump(game_config, f, indent=2)

        # Add new version to database
        changelog = message.data.get("changelog", "")
        success, msg = self.db.add_game_version(game_id, new_version, game_dir, changelog)

        if not success:
            # Cleanup
            shutil.rmtree(game_dir, ignore_errors=True)
            return create_response(
                Action.UPDATE_GAME,
                StatusCode.CONFLICT,
                error_msg=msg
            )

        return create_response(
            Action.UPDATE_GAME,
            StatusCode.SUCCESS,
            {
                "message": "Game updated successfully",
                "game_id": game_id,
                "version": new_version,
                "upload_path": game_dir
            }
        )

    def handle_remove_game(self, message):
        """Handle game removal (D3)"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.REMOVE_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, developer_id = self.db.verify_session(session_token, 'developer')
        if not valid:
            return create_response(
                Action.REMOVE_GAME,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get game_id
        game_id = message.data.get("game_id")
        if not game_id:
            return create_response(
                Action.REMOVE_GAME,
                StatusCode.BAD_REQUEST,
                error_msg="game_id required"
            )

        # Get game info before removing (to get game name for file deletion)
        game_info = self.db.get_game_info(game_id)
        if not game_info:
            return create_response(
                Action.REMOVE_GAME,
                StatusCode.NOT_FOUND,
                error_msg="Game not found"
            )

        game_name = game_info['name']

        # Remove game from database (soft delete)
        success, msg = self.db.remove_game(game_id, developer_id)

        if success:
            # Delete all physical files for this game (all versions)
            import glob
            game_file_pattern = os.path.join(self.upload_dir, f"{game_name}_v*")
            matching_dirs = glob.glob(game_file_pattern)

            deleted_count = 0
            for dir_path in matching_dirs:
                if os.path.isdir(dir_path):
                    try:
                        shutil.rmtree(dir_path)
                        deleted_count += 1
                        print(f"[Lobby] Deleted game files: {dir_path}")
                    except Exception as e:
                        print(f"[Lobby] Failed to delete {dir_path}: {e}")

            return create_response(
                Action.REMOVE_GAME,
                StatusCode.SUCCESS,
                {"message": f"{msg} ({deleted_count} version(s) deleted from disk)"}
            )
        else:
            status = StatusCode.FORBIDDEN if "permission" in msg else StatusCode.NOT_FOUND
            return create_response(
                Action.REMOVE_GAME,
                status,
                error_msg=msg
            )

    def handle_list_my_games(self, message):
        """List all games by this developer"""
        # Verify session
        session_token = message.session_token
        if not session_token:
            return create_response(
                Action.LIST_MY_GAMES,
                StatusCode.UNAUTHORIZED,
                error_msg="Authentication required"
            )

        valid, developer_id = self.db.verify_session(session_token, 'developer')
        if not valid:
            return create_response(
                Action.LIST_MY_GAMES,
                StatusCode.UNAUTHORIZED,
                error_msg="Invalid or expired session"
            )

        # Get developer's games
        games = self.db.get_developer_games(developer_id)

        return create_response(
            Action.LIST_MY_GAMES,
            StatusCode.SUCCESS,
            {"games": games}
        )


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description='Lobby Server for Game Store')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=8002, help='Port to bind to')
    parser.add_argument('--upload-dir', default='uploaded_games', help='Directory with uploaded games')
    parser.add_argument('--db-host', default='127.0.0.1', help='Database server host')
    parser.add_argument('--db-port', type=int, default=8000, help='Database server port')

    args = parser.parse_args()

    server = LobbyServer(args.host, args.port, args.upload_dir, args.db_host, args.db_port)
    server.start()


if __name__ == "__main__":
    main()
