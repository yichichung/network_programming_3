"""
Data Server - Database layer for Game Store System

This server runs as a TCP server and handles all database operations including:
- User authentication (developers and players)
- Game metadata storage
- Version management
- Reviews and ratings
- Session management

ONLY lobby_server and developer_server can connect to this server.
"""

import sqlite3
import hashlib
import secrets
import os
import socket
import json
import sys
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict, Any
import threading

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import Protocol, Action, StatusCode, create_response


class DataServer:
    """Database server with thread-safe operations"""

    def __init__(self, db_file="database/gamestore.db"):
        """Initialize database connection"""
        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_file), exist_ok=True)

        self.db_file = db_file
        self.lock = threading.Lock()
        self.init_database()

    def get_connection(self):
        """Get a new database connection (for thread safety)"""
        conn = sqlite3.connect(self.db_file, check_same_thread=False, timeout=30.0)
        # Enable WAL mode for better concurrent access
        conn.execute('PRAGMA journal_mode=WAL')
        return conn

    def init_database(self):
        """Initialize database schema"""
        conn = self.get_connection()
        cursor = conn.cursor()

        # Developers table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS developers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Players table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Games table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                developer_id INTEGER NOT NULL,
                description TEXT,
                game_type TEXT,
                min_players INTEGER,
                max_players INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                FOREIGN KEY (developer_id) REFERENCES developers(id)
            )
        ''')

        # Game versions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                version TEXT NOT NULL,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                file_path TEXT NOT NULL,
                is_latest BOOLEAN DEFAULT 1,
                changelog TEXT,
                FOREIGN KEY (game_id) REFERENCES games(id),
                UNIQUE(game_id, version)
            )
        ''')

        # Reviews table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                player_id INTEGER NOT NULL,
                rating INTEGER CHECK(rating >= 1 AND rating <= 5),
                comment TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (game_id) REFERENCES games(id),
                FOREIGN KEY (player_id) REFERENCES players(id),
                UNIQUE(game_id, player_id)
            )
        ''')

        # Sessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                user_type TEXT NOT NULL,
                session_token TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL
            )
        ''')

        conn.commit()
        conn.close()
        print("Database initialized successfully")

    def hash_password(self, password: str) -> str:
        """Hash password using SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()

    def generate_session_token(self) -> str:
        """Generate a random session token"""
        return secrets.token_urlsafe(32)

    # ==================== Developer Operations ====================

    def register_developer(self, username: str, password: str) -> Tuple[bool, str]:
        """Register a new developer account"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                password_hash = self.hash_password(password)

                cursor.execute(
                    "INSERT INTO developers (username, password_hash) VALUES (?, ?)",
                    (username, password_hash)
                )
                conn.commit()
                conn.close()
                return True, "Developer registration successful"
            except sqlite3.IntegrityError:
                return False, "Username already exists"
            except Exception as e:
                return False, f"Registration failed: {str(e)}"

    def login_developer(self, username: str, password: str) -> Tuple[bool, Optional[int], Optional[str]]:
        """Authenticate developer and create session"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                password_hash = self.hash_password(password)

                cursor.execute(
                    "SELECT id FROM developers WHERE username=? AND password_hash=?",
                    (username, password_hash)
                )
                result = cursor.fetchone()

                if result:
                    user_id = result[0]
                    # Create session token
                    session_token = self.generate_session_token()
                    expires_at = datetime.now() + timedelta(hours=24)

                    cursor.execute(
                        "INSERT INTO sessions (user_id, user_type, session_token, expires_at) VALUES (?, ?, ?, ?)",
                        (user_id, 'developer', session_token, expires_at)
                    )
                    conn.commit()
                    conn.close()
                    return True, user_id, session_token

                conn.close()
                return False, None, None
            except Exception as e:
                print(f"Login error: {e}")
                return False, None, None

    # ==================== Player Operations ====================

    def register_player(self, username: str, password: str) -> Tuple[bool, str]:
        """Register a new player account"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                password_hash = self.hash_password(password)

                cursor.execute(
                    "INSERT INTO players (username, password_hash) VALUES (?, ?)",
                    (username, password_hash)
                )
                conn.commit()
                conn.close()
                return True, "Player registration successful"
            except sqlite3.IntegrityError:
                return False, "Username already exists"
            except Exception as e:
                return False, f"Registration failed: {str(e)}"

    def login_player(self, username: str, password: str) -> Tuple[bool, Optional[int], Optional[str]]:
        """Authenticate player and create session"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                password_hash = self.hash_password(password)

                cursor.execute(
                    "SELECT id FROM players WHERE username=? AND password_hash=?",
                    (username, password_hash)
                )
                result = cursor.fetchone()

                if result:
                    user_id = result[0]
                    session_token = self.generate_session_token()
                    expires_at = datetime.now() + timedelta(hours=24)

                    cursor.execute(
                        "INSERT INTO sessions (user_id, user_type, session_token, expires_at) VALUES (?, ?, ?, ?)",
                        (user_id, 'developer', session_token, expires_at)
                    )
                    conn.commit()
                    conn.close()
                    return True, user_id, session_token

                conn.close()
                return False, None, None
            except Exception as e:
                print(f"Login error: {e}")
                return False, None, None

    # ==================== Session Management ====================

    def verify_session(self, session_token: str, expected_type: str = None) -> Tuple[bool, Optional[int]]:
        """Verify session token and return user_id if valid"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                query = "SELECT user_id, user_type, expires_at FROM sessions WHERE session_token=?"
                cursor.execute(query, (session_token,))
                result = cursor.fetchone()

                if result:
                    user_id, user_type, expires_at = result
                    expires_at = datetime.fromisoformat(expires_at)

                    # Check if session expired
                    if expires_at < datetime.now():
                        conn.close()
                        return False, None

                    # Check user type if specified
                    if expected_type and user_type != expected_type:
                        conn.close()
                        return False, None

                    conn.close()
                    return True, user_id

                conn.close()
                return False, None
            except Exception as e:
                print(f"Session verification error: {e}")
                return False, None

    def logout(self, session_token: str) -> bool:
        """Invalidate session token"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM sessions WHERE session_token=?", (session_token,))
                conn.commit()
                conn.close()
                return True
            except Exception as e:
                print(f"Logout error: {e}")
                return False

    # ==================== Game Management ====================

    def create_game(self, name: str, developer_id: int, description: str,
                   game_type: str, min_players: int, max_players: int) -> Tuple[bool, Optional[int], str]:
        """Create a new game entry"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO games (name, developer_id, description, game_type, min_players, max_players)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (name, developer_id, description, game_type, min_players, max_players))

                game_id = cursor.lastrowid
                conn.commit()
                conn.close()
                return True, game_id, "Game created successfully"
            except Exception as e:
                return False, None, f"Failed to create game: {str(e)}"

    def add_game_version(self, game_id: int, version: str, file_path: str,
                        changelog: str = "") -> Tuple[bool, str]:
        """Add a new version for a game"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                # Mark all previous versions as not latest
                cursor.execute("UPDATE game_versions SET is_latest=0 WHERE game_id=?", (game_id,))

                # Add new version
                cursor.execute('''
                    INSERT INTO game_versions (game_id, version, file_path, changelog, is_latest)
                    VALUES (?, ?, ?, ?, 1)
                ''', (game_id, version, file_path, changelog))

                conn.commit()
                conn.close()
                return True, "Version added successfully"
            except sqlite3.IntegrityError:
                return False, "Version already exists"
            except Exception as e:
                return False, f"Failed to add version: {str(e)}"

    def remove_game(self, game_id: int, developer_id: int) -> Tuple[bool, str]:
        """Mark a game as inactive (soft delete)"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                # Verify ownership
                cursor.execute("SELECT developer_id FROM games WHERE id=?", (game_id,))
                result = cursor.fetchone()

                if not result:
                    conn.close()
                    return False, "Game not found"

                if result[0] != developer_id:
                    conn.close()
                    return False, "You don't have permission to remove this game"

                # Mark as inactive
                cursor.execute("UPDATE games SET is_active=0 WHERE id=?", (game_id,))
                conn.commit()
                conn.close()
                return True, "Game removed successfully"
            except Exception as e:
                return False, f"Failed to remove game: {str(e)}"

    def get_developer_games(self, developer_id: int) -> List[Dict[str, Any]]:
        """Get all games by a developer"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT g.id, g.name, g.description, g.game_type, g.min_players, g.max_players,
                           g.is_active, gv.version, gv.upload_date
                    FROM games g
                    LEFT JOIN game_versions gv ON g.id = gv.game_id AND gv.is_latest = 1
                    WHERE g.developer_id = ? AND g.is_active = 1
                    ORDER BY g.created_at DESC
                ''', (developer_id,))

                games = []
                for row in cursor.fetchall():
                    games.append({
                        'id': row[0],
                        'name': row[1],
                        'description': row[2],
                        'game_type': row[3],
                        'min_players': row[4],
                        'max_players': row[5],
                        'is_active': bool(row[6]),
                        'latest_version': row[7],
                        'last_updated': row[8]
                    })

                conn.close()
                return games
            except Exception as e:
                print(f"Error getting developer games: {e}")
                return []

    def get_all_active_games(self) -> List[Dict[str, Any]]:
        """Get all active games with their latest versions"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT g.id, g.name, d.username as developer, g.description,
                           g.game_type, g.min_players, g.max_players,
                           gv.version, COALESCE(AVG(r.rating), 0) as avg_rating,
                           COUNT(DISTINCT r.id) as review_count
                    FROM games g
                    JOIN developers d ON g.developer_id = d.id
                    LEFT JOIN game_versions gv ON g.id = gv.game_id AND gv.is_latest = 1
                    LEFT JOIN reviews r ON g.id = r.game_id
                    WHERE g.is_active = 1
                    GROUP BY g.id
                    ORDER BY avg_rating DESC, g.created_at DESC
                ''')

                games = []
                for row in cursor.fetchall():
                    games.append({
                        'id': row[0],
                        'name': row[1],
                        'developer': row[2],
                        'description': row[3],
                        'game_type': row[4],
                        'min_players': row[5],
                        'max_players': row[6],
                        'version': row[7],
                        'avg_rating': round(row[8], 1),
                        'review_count': row[9]
                    })

                conn.close()
                return games
            except Exception as e:
                print(f"Error getting active games: {e}")
                return []

    def get_game_info(self, game_id: int) -> Optional[Dict[str, Any]]:
        """Get detailed information about a game"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT g.id, g.name, d.username as developer, g.description,
                           g.game_type, g.min_players, g.max_players, g.is_active,
                           gv.version, gv.file_path, gv.upload_date,
                           COALESCE(AVG(r.rating), 0) as avg_rating,
                           COUNT(DISTINCT r.id) as review_count
                    FROM games g
                    JOIN developers d ON g.developer_id = d.id
                    LEFT JOIN game_versions gv ON g.id = gv.game_id AND gv.is_latest = 1
                    LEFT JOIN reviews r ON g.id = r.game_id
                    WHERE g.id = ?
                    GROUP BY g.id
                ''', (game_id,))

                row = cursor.fetchone()
                if not row:
                    conn.close()
                    return None

                game_info = {
                    'id': row[0],
                    'name': row[1],
                    'developer': row[2],
                    'description': row[3],
                    'game_type': row[4],
                    'min_players': row[5],
                    'max_players': row[6],
                    'is_active': bool(row[7]),
                    'version': row[8],
                    'file_path': row[9],
                    'upload_date': row[10],
                    'avg_rating': round(row[11], 1),
                    'review_count': row[12]
                }

                conn.close()
                return game_info
            except Exception as e:
                print(f"Error getting game info: {e}")
                return None

    # ==================== Review Management ====================

    def add_review(self, game_id: int, player_id: int, rating: int,
                  comment: str = "") -> Tuple[bool, str]:
        """Add or update a review"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                # Check if review already exists
                cursor.execute(
                    "SELECT id FROM reviews WHERE game_id=? AND player_id=?",
                    (game_id, player_id)
                )
                existing = cursor.fetchone()

                if existing:
                    # Update existing review
                    cursor.execute('''
                        UPDATE reviews SET rating=?, comment=?, created_at=CURRENT_TIMESTAMP
                        WHERE game_id=? AND player_id=?
                    ''', (rating, comment, game_id, player_id))
                    message = "Review updated successfully"
                else:
                    # Insert new review
                    cursor.execute('''
                        INSERT INTO reviews (game_id, player_id, rating, comment)
                        VALUES (?, ?, ?, ?)
                    ''', (game_id, player_id, rating, comment))
                    message = "Review added successfully"

                conn.commit()
                conn.close()
                return True, message
            except Exception as e:
                return False, f"Failed to add review: {str(e)}"

    def get_game_reviews(self, game_id: int) -> List[Dict[str, Any]]:
        """Get all reviews for a game"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT p.username, r.rating, r.comment, r.created_at
                    FROM reviews r
                    JOIN players p ON r.player_id = p.id
                    WHERE r.game_id = ?
                    ORDER BY r.created_at DESC
                ''', (game_id,))

                reviews = []
                for row in cursor.fetchall():
                    reviews.append({
                        'player': row[0],
                        'rating': row[1],
                        'comment': row[2],
                        'date': row[3]
                    })

                conn.close()
                return reviews
            except Exception as e:
                print(f"Error getting reviews: {e}")
                return []

    def get_all_players(self) -> List[Dict[str, Any]]:
        """Get list of all registered players (both regular players and developers)"""
        with self.lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()

                # Get all players (not developers)
                cursor.execute('''
                    SELECT username, 0 as is_developer
                    FROM players
                ''')
                players = []
                for row in cursor.fetchall():
                    players.append({
                        'username': row[0],
                        'is_developer': bool(row[1])
                    })

                # Get all developers
                cursor.execute('''
                    SELECT username, 1 as is_developer
                    FROM developers
                ''')
                for row in cursor.fetchall():
                    players.append({
                        'username': row[0],
                        'is_developer': bool(row[1])
                    })

                # Sort by username
                players.sort(key=lambda x: x['username'])

                conn.close()
                return players
            except Exception as e:
                print(f"Error getting players: {e}")
                return []


class DatabaseTCPServer:
    """TCP Server wrapper for DataServer - only accepts connections from lobby/developer servers"""

    def __init__(self, host='127.0.0.1', port=8000, db_file=None):
        self.host = host
        self.port = port
        # Use the provided db_file or default to parent directory's database
        if db_file is None:
            # Default to database in parent directory (hw3/database/gamestore.db)
            db_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'database', 'gamestore.db')
        self.db = DataServer(db_file)

    def start(self):
        """Start the database TCP server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        server_socket.listen(5)

        print(f"Database Server listening on {self.host}:{self.port}")
        print("ONLY lobby_server and developer_server should connect to this server!")

        try:
            while True:
                client_socket, addr = server_socket.accept()
                print(f"[DB] Connection from {addr}")

                # Handle each client in a separate thread
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, addr)
                )
                client_thread.daemon = True
                client_thread.start()

        except KeyboardInterrupt:
            print("\nShutting down Database Server...")
        finally:
            server_socket.close()

    def handle_client(self, client_socket, addr):
        """Handle a client connection"""
        try:
            while True:
                message = Protocol.receive_message(client_socket)
                if not message:
                    print(f"[DB] Client {addr} disconnected")
                    break

                print(f"[DB] Received {message.action.value} from {addr}")
                response = self.process_request(message)

                Protocol.send_message(client_socket, response)

        except Exception as e:
            print(f"[DB] Error handling client {addr}: {e}")
            import traceback
            traceback.print_exc()
        finally:
            client_socket.close()

    def process_request(self, message):
        """Process database request and return response"""
        action = message.action
        data = message.data

        # Developer operations
        if action == Action.REGISTER and data.get('user_type') == 'developer':
            success, msg = self.db.register_developer(data['username'], data['password'])
            return create_response(
                action,
                StatusCode.CREATED if success else StatusCode.CONFLICT,
                {"message": msg} if success else None,
                error_msg=msg if not success else None
            )

        elif action == Action.LOGIN and data.get('user_type') == 'developer':
            success, user_id, token = self.db.login_developer(data['username'], data['password'])
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.UNAUTHORIZED,
                {"user_id": user_id, "session_token": token} if success else None,
                error_msg="Invalid credentials" if not success else None
            )

        # Player operations
        elif action == Action.REGISTER and data.get('user_type') == 'player':
            success, msg = self.db.register_player(data['username'], data['password'])
            return create_response(
                action,
                StatusCode.CREATED if success else StatusCode.CONFLICT,
                {"message": msg} if success else None,
                error_msg=msg if not success else None
            )

        elif action == Action.LOGIN and data.get('user_type') == 'player':
            success, user_id, token = self.db.login_player(data['username'], data['password'])
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.UNAUTHORIZED,
                {"user_id": user_id, "session_token": token} if success else None,
                error_msg="Invalid credentials" if not success else None
            )

        # Session operations
        elif action == Action.LOGOUT:
            success = self.db.logout(data['session_token'])
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.SERVER_ERROR,
                {"success": success}
            )

        elif action == Action.DB_VERIFY_SESSION:
            valid, user_id = self.db.verify_session(
                data['session_token'],
                data.get('expected_type')
            )
            return create_response(
                action,
                StatusCode.SUCCESS,
                {"valid": valid, "user_id": user_id}
            )

        # Game operations
        elif action == Action.DB_CREATE_GAME:
            success, game_id, msg = self.db.create_game(**data)
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.SERVER_ERROR,
                {"game_id": game_id, "message": msg} if success else None,
                error_msg=msg if not success else None
            )

        elif action == Action.DB_ADD_GAME_VERSION:
            success, msg = self.db.add_game_version(**data)
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.CONFLICT,
                {"message": msg} if success else None,
                error_msg=msg if not success else None
            )

        elif action == Action.DB_REMOVE_GAME:
            success, msg = self.db.remove_game(data['game_id'], data['developer_id'])
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.FORBIDDEN,
                {"message": msg} if success else None,
                error_msg=msg if not success else None
            )

        elif action == Action.DB_GET_DEVELOPER_GAMES:
            games = self.db.get_developer_games(data['developer_id'])
            return create_response(action, StatusCode.SUCCESS, {"games": games})

        elif action == Action.DB_GET_ALL_ACTIVE_GAMES:
            games = self.db.get_all_active_games()
            return create_response(action, StatusCode.SUCCESS, {"games": games})

        elif action == Action.DB_GET_GAME_INFO:
            game_info = self.db.get_game_info(data['game_id'])
            return create_response(
                action,
                StatusCode.SUCCESS if game_info else StatusCode.NOT_FOUND,
                {"game": game_info} if game_info else None,
                error_msg="Game not found" if not game_info else None
            )

        # Review operations
        elif action == Action.DB_ADD_REVIEW:
            success, msg = self.db.add_review(**data)
            return create_response(
                action,
                StatusCode.SUCCESS if success else StatusCode.SERVER_ERROR,
                {"message": msg} if success else None,
                error_msg=msg if not success else None
            )

        elif action == Action.DB_GET_GAME_REVIEWS:
            reviews = self.db.get_game_reviews(data['game_id'])
            return create_response(action, StatusCode.SUCCESS, {"reviews": reviews})

        # Player list
        elif action == Action.DB_LIST_PLAYERS:
            players = self.db.get_all_players()
            return create_response(action, StatusCode.SUCCESS, {"players": players})

        else:
            return create_response(
                action,
                StatusCode.BAD_REQUEST,
                error_msg=f"Unknown action: {action.value}"
            )


# Singleton instance
_db_instance = None

def get_db() -> DataServer:
    """Get the singleton database instance (for backwards compatibility)"""
    global _db_instance
    if _db_instance is None:
        _db_instance = DataServer()
    return _db_instance


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Database Server for Game Store')
    parser.add_argument('--host', default='127.0.0.1', help='Host to bind to (use 127.0.0.1 for localhost only)')
    parser.add_argument('--port', type=int, default=8000, help='Port to bind to')
    parser.add_argument('--db-file', default=None, help='Path to database file (defaults to ../database/gamestore.db)')

    args = parser.parse_args()

    server = DatabaseTCPServer(args.host, args.port, args.db_file)
    server.start()
