"""
Communication Protocol for Game Store System

This module defines the unified message format and protocol constants
used for communication between all clients and servers.

Unified Protocol Features:
- 4-byte length prefix (big-endian) + JSON message body
- Compatible with puzzle/guess_num pattern but using structured JSON
- Thread-safe send/receive with partial I/O handling
- Consistent message format across all components
"""

import json
import socket
import struct
from enum import Enum
from typing import Dict, Any, Optional
from datetime import datetime


# Protocol Constants
MAX_MESSAGE_SIZE = 65536  # 64KB max message size
HEADER_SIZE = 4  # 4-byte length header
ENCODING = 'utf-8'


class ProtocolError(Exception):
    """Protocol-level error (connection, encoding, format issues)"""
    pass


class MessageType(Enum):
    """Message type enumeration"""
    REQUEST = "REQUEST"
    RESPONSE = "RESPONSE"
    NOTIFY = "NOTIFY"
    ERROR = "ERROR"


class Action(Enum):
    """Action type enumeration"""
    # Authentication
    REGISTER = "REGISTER"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"

    # Developer actions
    UPLOAD_GAME = "UPLOAD_GAME"
    UPDATE_GAME = "UPDATE_GAME"
    REMOVE_GAME = "REMOVE_GAME"
    LIST_MY_GAMES = "LIST_MY_GAMES"

    # Player actions
    LIST_GAMES = "LIST_GAMES"
    GET_GAME_INFO = "GET_GAME_INFO"
    DOWNLOAD_GAME = "DOWNLOAD_GAME"
    LIST_PLAYERS = "LIST_PLAYERS"
    CREATE_ROOM = "CREATE_ROOM"
    JOIN_ROOM = "JOIN_ROOM"
    LEAVE_ROOM = "LEAVE_ROOM"
    LIST_ROOMS = "LIST_ROOMS"
    START_GAME = "START_GAME"
    PLAY_AGAIN = "PLAY_AGAIN"
    RATE_GAME = "RATE_GAME"
    REVIEW_GAME = "REVIEW_GAME"
    GET_REVIEWS = "GET_REVIEWS"

    # Room notifications
    PLAYER_JOINED = "PLAYER_JOINED"
    PLAYER_LEFT = "PLAYER_LEFT"
    ROOM_UPDATED = "ROOM_UPDATED"
    GAME_STARTED = "GAME_STARTED"

    # Plugin system
    PLUGIN_MESSAGE = "PLUGIN_MESSAGE"

    # Database internal actions (used only between servers and DB)
    DB_VERIFY_SESSION = "DB_VERIFY_SESSION"
    DB_CREATE_GAME = "DB_CREATE_GAME"
    DB_ADD_GAME_VERSION = "DB_ADD_GAME_VERSION"
    DB_REMOVE_GAME = "DB_REMOVE_GAME"
    DB_GET_DEVELOPER_GAMES = "DB_GET_DEVELOPER_GAMES"
    DB_GET_ALL_ACTIVE_GAMES = "DB_GET_ALL_ACTIVE_GAMES"
    DB_GET_GAME_INFO = "DB_GET_GAME_INFO"
    DB_ADD_REVIEW = "DB_ADD_REVIEW"
    DB_GET_GAME_REVIEWS = "DB_GET_GAME_REVIEWS"
    DB_LIST_PLAYERS = "DB_LIST_PLAYERS"


class StatusCode(Enum):
    """Response status codes"""
    SUCCESS = 200
    CREATED = 201
    BAD_REQUEST = 400
    UNAUTHORIZED = 401
    FORBIDDEN = 403
    NOT_FOUND = 404
    CONFLICT = 409
    SERVER_ERROR = 500


class Message:
    """Message format for client-server communication"""

    def __init__(self,
                 msg_type: MessageType,
                 action: Action,
                 data: Optional[Dict[str, Any]] = None,
                 user_id: Optional[str] = None,
                 session_token: Optional[str] = None,
                 status_code: Optional[StatusCode] = None,
                 error_msg: Optional[str] = None):
        self.type = msg_type
        self.action = action
        self.data = data or {}
        self.user_id = user_id
        self.session_token = session_token
        self.status_code = status_code
        self.error_msg = error_msg
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary"""
        msg_dict = {
            "type": self.type.value,
            "action": self.action.value,
            "data": self.data,
            "timestamp": self.timestamp
        }

        if self.user_id:
            msg_dict["user_id"] = self.user_id
        if self.session_token:
            msg_dict["session_token"] = self.session_token
        if self.status_code:
            msg_dict["status_code"] = self.status_code.value
        if self.error_msg:
            msg_dict["error_msg"] = self.error_msg

        return msg_dict

    def to_json(self) -> str:
        """Convert message to JSON string"""
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, msg_dict: Dict[str, Any]) -> 'Message':
        """Create message from dictionary"""
        return cls(
            msg_type=MessageType(msg_dict["type"]),
            action=Action(msg_dict["action"]),
            data=msg_dict.get("data"),
            user_id=msg_dict.get("user_id"),
            session_token=msg_dict.get("session_token"),
            status_code=StatusCode(msg_dict["status_code"]) if "status_code" in msg_dict else None,
            error_msg=msg_dict.get("error_msg")
        )

    @classmethod
    def from_json(cls, json_str: str) -> 'Message':
        """Create message from JSON string"""
        return cls.from_dict(json.loads(json_str))


class Protocol:
    """
    Unified Protocol utilities for sending and receiving messages

    Features:
    - Handles partial I/O gracefully
    - Compatible with puzzle/guess_num patterns
    - Thread-safe operations
    - Proper error handling with ProtocolError exceptions
    """

    @staticmethod
    def send_message(sock: socket.socket, message: Message) -> bool:
        """
        Send a message over socket with robust partial I/O handling

        Wire Format: [4-byte length (big-endian)][JSON UTF-8 bytes]

        Args:
            sock: Socket to send on
            message: Message object to send

        Returns:
            True on success

        Raises:
            ProtocolError: On send failure or connection issues
        """
        try:
            # 1. Convert message to JSON bytes
            json_data = message.to_json()
            message_bytes = json_data.encode(ENCODING)

            # 2. Check message size
            msg_len = len(message_bytes)
            if msg_len > MAX_MESSAGE_SIZE:
                raise ProtocolError(f"Message too large: {msg_len} bytes (max {MAX_MESSAGE_SIZE})")

            # 3. Build header (4 bytes, big-endian/network byte order)
            header = struct.pack('!I', msg_len)

            # 4. Send header + message (handle partial I/O)
            full_data = header + message_bytes
            total_sent = 0

            while total_sent < len(full_data):
                try:
                    sent = sock.send(full_data[total_sent:])
                    if sent == 0:
                        raise ProtocolError("Socket connection closed")
                    total_sent += sent
                except socket.error as e:
                    raise ProtocolError(f"Send failed: {e}")

            return True

        except ProtocolError:
            raise
        except Exception as e:
            raise ProtocolError(f"Failed to send message: {e}")

    @staticmethod
    def receive_message(sock: socket.socket) -> Optional[Message]:
        """
        Receive a message from socket with robust partial I/O handling

        Wire Format: [4-byte length (big-endian)][JSON UTF-8 bytes]

        Args:
            sock: Socket to receive from

        Returns:
            Message object or None if connection closed

        Raises:
            ProtocolError: On receive failure, invalid format, or decode errors
        """
        try:
            # 1. Receive 4-byte header
            header = Protocol._recv_exact(sock, HEADER_SIZE)
            if not header:
                return None  # Connection closed gracefully

            # 2. Parse message length
            msg_len = struct.unpack('!I', header)[0]

            # 3. Validate length
            if msg_len <= 0:
                raise ProtocolError(f"Invalid message length: {msg_len}")
            if msg_len > MAX_MESSAGE_SIZE:
                raise ProtocolError(f"Message too large: {msg_len} bytes (max {MAX_MESSAGE_SIZE})")

            # 4. Receive message body
            message_bytes = Protocol._recv_exact(sock, msg_len)
            if not message_bytes:
                raise ProtocolError("Connection closed while reading message body")

            # 5. Decode and parse JSON
            json_data = message_bytes.decode(ENCODING)
            return Message.from_json(json_data)

        except ProtocolError:
            raise
        except UnicodeDecodeError as e:
            raise ProtocolError(f"UTF-8 decode failed: {e}")
        except json.JSONDecodeError as e:
            raise ProtocolError(f"JSON parse failed: {e}")
        except Exception as e:
            raise ProtocolError(f"Failed to receive message: {e}")

    @staticmethod
    def _recv_exact(sock: socket.socket, num_bytes: int) -> Optional[bytes]:
        """
        Receive exact number of bytes from socket (handles partial I/O)

        Args:
            sock: Socket to receive from
            num_bytes: Exact number of bytes to receive

        Returns:
            Bytes received or None if connection closed

        Raises:
            ProtocolError: On receive failure or timeout
        """
        data = b''
        while len(data) < num_bytes:
            try:
                chunk = sock.recv(num_bytes - len(data))
                if not chunk:
                    # Connection closed
                    if len(data) == 0:
                        return None  # Clean close
                    else:
                        raise ProtocolError("Connection closed during receive (partial data)")
                data += chunk
            except socket.timeout:
                raise ProtocolError("Receive timeout")
            except socket.error as e:
                raise ProtocolError(f"Receive failed: {e}")
        return data

    @staticmethod
    def send_file(sock: socket.socket, file_path: str, chunk_size: int = 8192) -> bool:
        """Send a file over socket"""
        try:
            import os

            # Send file size first
            file_size = os.path.getsize(file_path)
            sock.sendall(file_size.to_bytes(8, byteorder='big'))

            # Send file data in chunks
            with open(file_path, 'rb') as f:
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    sock.sendall(chunk)

            return True

        except Exception as e:
            print(f"Error sending file: {e}")
            return False

    @staticmethod
    def receive_file(sock: socket.socket, output_path: str, chunk_size: int = 8192) -> bool:
        """Receive a file from socket"""
        try:
            # Receive file size
            size_bytes = Protocol._recv_exact(sock, 8)
            if not size_bytes:
                return False

            file_size = int.from_bytes(size_bytes, byteorder='big')

            # Receive file data
            received = 0
            with open(output_path, 'wb') as f:
                while received < file_size:
                    chunk_size_to_recv = min(chunk_size, file_size - received)
                    chunk = sock.recv(chunk_size_to_recv)
                    if not chunk:
                        return False
                    f.write(chunk)
                    received += len(chunk)

            return True

        except Exception as e:
            print(f"Error receiving file: {e}")
            return False


def create_request(action: Action, data: Optional[Dict] = None,
                   user_id: Optional[str] = None,
                   session_token: Optional[str] = None) -> Message:
    """Helper to create a request message"""
    return Message(MessageType.REQUEST, action, data, user_id, session_token)


def create_response(action: Action, status_code: StatusCode,
                   data: Optional[Dict] = None,
                   error_msg: Optional[str] = None) -> Message:
    """Helper to create a response message"""
    return Message(MessageType.RESPONSE, action, data,
                  status_code=status_code, error_msg=error_msg)


def create_notification(action: Action, data: Optional[Dict] = None) -> Message:
    """Helper to create a notification message"""
    return Message(MessageType.NOTIFY, action, data)


# Standalone wrapper functions that work with both Message objects and raw strings
def send_message(sock: socket.socket, message) -> bool:
    """
    Universal send function that works with both Message objects and raw strings

    Args:
        sock: Socket to send on
        message: Either a Message object or a string (JSON or plain text)

    Returns:
        True on success

    Raises:
        ProtocolError: On send failure
    """
    if isinstance(message, Message):
        # Use structured Message protocol
        return Protocol.send_message(sock, message)
    elif isinstance(message, str):
        # Use raw string protocol (for game clients/servers)
        return send_raw_string(sock, message)
    else:
        raise ProtocolError(f"Unsupported message type: {type(message)}")


def recv_message(sock: socket.socket, parse_message: bool = False):
    """
    Universal receive function that works with both protocols

    Args:
        sock: Socket to receive from
        parse_message: If True, parse as Message object. If False, return raw string.

    Returns:
        Message object (if parse_message=True) or string (if parse_message=False)
        Returns None if connection closed

    Raises:
        ProtocolError: On receive failure
    """
    raw_data = recv_raw_string(sock)
    if raw_data is None:
        return None

    if parse_message:
        # Parse as Message object (for lobby system)
        return Message.from_json(raw_data)
    else:
        # Return raw string (for game clients/servers)
        return raw_data


# Raw string send/receive functions for game clients/servers that use custom protocols
def send_raw_string(sock: socket.socket, data: str) -> bool:
    """
    Send a raw string over socket with length prefix (for custom game protocols)

    Args:
        sock: Socket to send on
        data: String data to send (will be encoded as UTF-8)

    Returns:
        True on success

    Raises:
        ProtocolError: On send failure
    """
    try:
        message_bytes = data.encode(ENCODING)
        msg_len = len(message_bytes)

        if msg_len > MAX_MESSAGE_SIZE:
            raise ProtocolError(f"Message too large: {msg_len} bytes")

        # Send length header + data
        header = struct.pack('!I', msg_len)
        full_data = header + message_bytes

        total_sent = 0
        while total_sent < len(full_data):
            sent = sock.send(full_data[total_sent:])
            if sent == 0:
                raise ProtocolError("Socket connection closed")
            total_sent += sent

        return True
    except Exception as e:
        raise ProtocolError(f"Failed to send: {e}")


def recv_raw_string(sock: socket.socket) -> Optional[str]:
    """
    Receive a raw string from socket with length prefix (for custom game protocols)

    Args:
        sock: Socket to receive from

    Returns:
        String data or None if connection closed

    Raises:
        ProtocolError: On receive failure
    """
    try:
        # Receive length header
        header = Protocol._recv_exact(sock, HEADER_SIZE)
        if not header:
            return None

        msg_len = struct.unpack('!I', header)[0]

        if msg_len <= 0 or msg_len > MAX_MESSAGE_SIZE:
            raise ProtocolError(f"Invalid message length: {msg_len}")

        # Receive data
        message_bytes = Protocol._recv_exact(sock, msg_len)
        if not message_bytes:
            raise ProtocolError("Connection closed while reading data")

        return message_bytes.decode(ENCODING)
    except UnicodeDecodeError as e:
        raise ProtocolError(f"UTF-8 decode failed: {e}")
    except Exception as e:
        raise ProtocolError(f"Failed to receive: {e}")
