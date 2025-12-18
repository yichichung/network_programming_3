"""
Database Client - Client wrapper for connecting to the Database TCP Server

This module provides a client interface for lobby_server and developer_server
to communicate with the database server over TCP.
"""

import socket
import sys
import os
from typing import Optional, Tuple, List, Dict, Any
import threading
# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import Protocol, Action, StatusCode, create_request, Message


class DatabaseClient:
    """Client for connecting to the database TCP server"""

    def __init__(self, db_host='127.0.0.1', db_port=8000):
        self.db_host = db_host
        self.db_port = db_port
        self.socket = None
        self.lock = threading.Lock()

    def connect(self):
        """Connect to database server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.db_host, self.db_port))
            print(f"✓ Connected to Database Server at {self.db_host}:{self.db_port}")
            return True
        except Exception as e:
            print(f"✗ Failed to connect to Database Server: {e}")
            return False

    def disconnect(self):
        """Disconnect from database server"""
        if self.socket:
            self.socket.close()
            self.socket = None

    def _send_request(self, message: Message) -> Optional[Message]:
        """傳送請求至 DB Server 並取得回應，具備執行緒安全與自動重連"""
        
        # 1. 使用 with 語句確保鎖一定會釋放 (避免死鎖)
        with self.lock:
            try:
                # 2. 檢查連線狀態，若無連線則重連
                if not self.socket:
                    if not self.connect():
                        return None
                
                # 3. 嘗試傳送
                Protocol.send_message(self.socket, message)
                
                # 4. 嘗試接收
                response = Protocol.receive_message(self.socket)
                
                if response is None:
                    # 伺服器端主動關閉連線
                    self.disconnect()
                
                return response

            except Exception as e:
                print(f"✗ Database communication error: {e}")
                self.disconnect() # 發生錯誤時重置 socket，下次請求會重連
                return None

    # ==================== Developer Operations ====================

    def register_developer(self, username: str, password: str) -> Tuple[bool, str]:
        """Register a new developer account"""
        msg = create_request(Action.REGISTER, {
            "username": username,
            "password": password,
            "user_type": "developer"
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.CREATED:
            return True, response.data['message']
        elif response:
            return False, response.error_msg
        else:
            return False, "Database communication error"

    def login_developer(self, username: str, password: str) -> Tuple[bool, Optional[int], Optional[str]]:
        """Authenticate developer and create session"""
        msg = create_request(Action.LOGIN, {
            "username": username,
            "password": password,
            "user_type": "developer"
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return True, response.data['user_id'], response.data['session_token']
        else:
            return False, None, None

    # ==================== Player Operations ====================

    def register_player(self, username: str, password: str) -> Tuple[bool, str]:
        """Register a new player account"""
        msg = create_request(Action.REGISTER, {
            "username": username,
            "password": password,
            "user_type": "player"
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.CREATED:
            return True, response.data['message']
        elif response:
            return False, response.error_msg
        else:
            return False, "Database communication error"

    def login_player(self, username: str, password: str) -> Tuple[bool, Optional[int], Optional[str]]:
        """Authenticate player and create session"""
        msg = create_request(Action.LOGIN, {
            "username": username,
            "password": password,
            "user_type": "player"
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return True, response.data['user_id'], response.data['session_token']
        else:
            return False, None, None

    # ==================== Session Management ====================

    def verify_session(self, session_token: str, expected_type: str = None) -> Tuple[bool, Optional[int]]:
        """Verify session token and return user_id if valid"""
        msg = create_request(Action.DB_VERIFY_SESSION, {
            "session_token": session_token,
            "expected_type": expected_type
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return response.data['valid'], response.data['user_id']
        else:
            return False, None

    def logout(self, session_token: str) -> bool:
        """Invalidate session token"""
        msg = create_request(Action.LOGOUT, {
            "session_token": session_token
        })
        response = self._send_request(msg)

        return response and response.status_code == StatusCode.SUCCESS

    # ==================== Game Management ====================

    def create_game(self, name: str, developer_id: int, description: str,
                   game_type: str, min_players: int, max_players: int) -> Tuple[bool, Optional[int], str]:
        """Create a new game entry"""
        msg = create_request(Action.DB_CREATE_GAME, {
            "name": name,
            "developer_id": developer_id,
            "description": description,
            "game_type": game_type,
            "min_players": min_players,
            "max_players": max_players
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return True, response.data['game_id'], response.data['message']
        elif response:
            return False, None, response.error_msg
        else:
            return False, None, "Database communication error"

    def add_game_version(self, game_id: int, version: str, file_path: str,
                        changelog: str = "") -> Tuple[bool, str]:
        """Add a new version for a game"""
        msg = create_request(Action.DB_ADD_GAME_VERSION, {
            "game_id": game_id,
            "version": version,
            "file_path": file_path,
            "changelog": changelog
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return True, response.data['message']
        elif response:
            return False, response.error_msg
        else:
            return False, "Database communication error"

    def remove_game(self, game_id: int, developer_id: int) -> Tuple[bool, str]:
        """Mark a game as inactive (soft delete)"""
        msg = create_request(Action.DB_REMOVE_GAME, {
            "game_id": game_id,
            "developer_id": developer_id
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return True, response.data['message']
        elif response:
            return False, response.error_msg
        else:
            return False, "Database communication error"

    def get_developer_games(self, developer_id: int) -> List[Dict[str, Any]]:
        """Get all games by a developer"""
        msg = create_request(Action.DB_GET_DEVELOPER_GAMES, {
            "developer_id": developer_id
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return response.data['games']
        else:
            return []

    def get_all_active_games(self) -> List[Dict[str, Any]]:
        """Get all active games with their latest versions"""
        msg = create_request(Action.DB_GET_ALL_ACTIVE_GAMES, {})
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return response.data['games']
        else:
            return []

    def get_game_info(self, game_id: int) -> Optional[Dict[str, Any]]:
        """Get detailed information about a game"""
        msg = create_request(Action.DB_GET_GAME_INFO, {
            "game_id": game_id
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return response.data['game']
        else:
            return None

    # ==================== Review Management ====================

    def add_review(self, game_id: int, player_id: int, rating: int,
                  comment: str = "") -> Tuple[bool, str]:
        """Add or update a review"""
        msg = create_request(Action.DB_ADD_REVIEW, {
            "game_id": game_id,
            "player_id": player_id,
            "rating": rating,
            "comment": comment
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return True, response.data['message']
        elif response:
            return False, response.error_msg
        else:
            return False, "Database communication error"

    def get_game_reviews(self, game_id: int) -> List[Dict[str, Any]]:
        """Get all reviews for a game"""
        msg = create_request(Action.DB_GET_GAME_REVIEWS, {
            "game_id": game_id
        })
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return response.data['reviews']
        else:
            return []

    def list_players(self) -> Optional[List[Dict[str, Any]]]:
        """Get list of all registered players"""
        msg = create_request(Action.DB_LIST_PLAYERS, {})
        response = self._send_request(msg)

        if response and response.status_code == StatusCode.SUCCESS:
            return response.data['players']
        else:
            return None
