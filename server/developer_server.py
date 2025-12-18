"""
Developer Server - Handles developer operations

This server handles:
- Developer authentication
- Game uploads (D1)
- Game updates (D2)
- Game removal (D3)
- Managing uploaded game files
"""

import socket
import sys
import os
import json
import shutil
import threading
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import (
    Protocol, MessageType, Action, StatusCode,
    create_response, create_notification
)
from db_client import DatabaseClient


class DeveloperServer:
    """Server handling developer operations"""

    def __init__(self, host='0.0.0.0', port=8001, upload_dir='uploaded_games', db_host='127.0.0.1', db_port=8000):
        self.host = host
        self.port = port
        self.upload_dir = upload_dir

        # Connect to database server
        self.db = DatabaseClient(db_host, db_port)
        if not self.db.connect():
            raise Exception("Failed to connect to Database Server")

        # Ensure upload directory exists
        os.makedirs(self.upload_dir, exist_ok=True)

    def start(self):
        """Start the developer server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        server_socket.listen(5)

        print(f"Developer Server listening on {self.host}:{self.port}")
        print(f"Upload directory: {os.path.abspath(self.upload_dir)}")

        try:
            while True:
                client_socket, addr = server_socket.accept()
                print(f"[Developer] Connection from {addr}")

                # Handle each client in a separate thread
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, addr)
                )
                client_thread.daemon = True
                client_thread.start()

        except KeyboardInterrupt:
            print("\nShutting down Developer Server...")
        finally:
            server_socket.close()

    def handle_client(self, client_socket, addr):
        """Handle a client connection"""
        try:
            while True:
                message = Protocol.receive_message(client_socket)
                if not message:
                    print(f"[Developer] Client {addr} disconnected")
                    break

                print(f"[Developer] Received {message.action.value} from {addr}")
                response = self.process_message(message)

                Protocol.send_message(client_socket, response)

        except Exception as e:
            print(f"[Developer] Error handling client {addr}: {e}")
        finally:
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

        # ==================== Game Management ====================
        elif message.action == Action.UPLOAD_GAME:
            return self.handle_upload_game(message)

        elif message.action == Action.UPDATE_GAME:
            return self.handle_update_game(message)

        elif message.action == Action.REMOVE_GAME:
            return self.handle_remove_game(message)

        elif message.action == Action.LIST_MY_GAMES:
            return self.handle_list_my_games(message)

        else:
            return create_response(
                message.action,
                StatusCode.BAD_REQUEST,
                error_msg="Unknown action"
            )

    # ==================== Authentication Handlers ====================

    def handle_register(self, message):
        """Handle developer registration"""
        username = message.data.get("username")
        password = message.data.get("password")

        if not username or not password:
            return create_response(
                Action.REGISTER,
                StatusCode.BAD_REQUEST,
                error_msg="Username and password required"
            )

        success, msg = self.db.register_developer(username, password)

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
        """Handle developer login"""
        username = message.data.get("username")
        password = message.data.get("password")

        if not username or not password:
            return create_response(
                Action.LOGIN,
                StatusCode.BAD_REQUEST,
                error_msg="Username and password required"
            )

        success, user_id, session_token = self.db.login_developer(username, password)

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
        """Handle developer logout"""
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

    # ==================== Game Management Handlers ====================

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

        # Remove game (soft delete)
        success, msg = self.db.remove_game(game_id, developer_id)

        if success:
            return create_response(
                Action.REMOVE_GAME,
                StatusCode.SUCCESS,
                {"message": msg}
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

    parser = argparse.ArgumentParser(description='Developer Server for Game Store')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=8001, help='Port to bind to')
    parser.add_argument('--upload-dir', default='uploaded_games', help='Directory for uploaded games')
    parser.add_argument('--db-host', default='127.0.0.1', help='Database server host')
    parser.add_argument('--db-port', type=int, default=8000, help='Database server port')

    args = parser.parse_args()

    server = DeveloperServer(args.host, args.port, args.upload_dir, args.db_host, args.db_port)
    server.start()


if __name__ == "__main__":
    main()
