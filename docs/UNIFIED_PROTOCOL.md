# Unified Communication Protocol

## Overview

The hw3 Game Store system uses a **unified communication protocol** for all client-server and server-server communications. This protocol is inspired by the data processing patterns from the `puzzle` and `guess_num` games, but uses structured JSON messages for flexibility and maintainability.

## Design Philosophy

### Goals
1. **Consistency**: Same protocol across all components (lobby, developer, data servers)
2. **Robustness**: Handle partial I/O and network issues gracefully
3. **Compatibility**: Inspired by puzzle/guess_num patterns but with modern JSON structure
4. **Thread-Safety**: Safe for concurrent multi-client operations

### Lessons from Previous Games

#### From `puzzle` (Python):
- ✅ 4-byte length prefix (big-endian/network byte order)
- ✅ Robust partial I/O handling with `recv_exact()`
- ✅ Clear ProtocolError exceptions
- ✅ UTF-8 encoding

#### From `guess_num` (C++):
- ✅ Simple text-based commands (adapted to JSON)
- ✅ Clear request/response pattern
- ✅ Status codes in responses (OK/ERR → SUCCESS/ERROR)

## Wire Protocol Format

### Message Structure

```
+------------------+---------------------------+
| 4-byte Header    | Variable-Length Body      |
| (Big-Endian)     | (UTF-8 JSON)              |
+------------------+---------------------------+
| Message Length   | JSON Message              |
| (uint32_t)       | (see structure below)     |
+------------------+---------------------------+
```

### Header Format
- **Size**: 4 bytes
- **Encoding**: Big-endian (network byte order)
- **Content**: Length of message body in bytes
- **Max Size**: 65536 bytes (64KB)

### Body Format (JSON)

```json
{
  "type": "REQUEST" | "RESPONSE" | "NOTIFY" | "ERROR",
  "action": "LOGIN" | "REGISTER" | "CREATE_ROOM" | ...,
  "data": {
    // Action-specific payload
  },
  "user_id": "optional user identifier",
  "session_token": "optional session token for auth",
  "status_code": 200,  // For RESPONSE type
  "error_msg": "error description",  // For ERROR responses
  "timestamp": "2025-11-30T12:34:56"
}
```

## Protocol Implementation

### Location
`common/protocol.py` - Unified protocol module used by all components

### Key Classes

#### 1. Message
Structured message object with type-safe fields.

#### 2. Protocol
Static utility class with core send/receive methods.

**Key Methods:**
- `send_message(sock, message)` - Send a Message with robust partial I/O
- `receive_message(sock)` - Receive a Message, returns None on clean close
- `_recv_exact(sock, num_bytes)` - Helper for partial I/O handling

#### 3. ProtocolError
Exception raised for protocol-level errors (connection, encoding, format).

### Constants

```python
MAX_MESSAGE_SIZE = 65536  # 64KB max message
HEADER_SIZE = 4           # 4-byte length header
ENCODING = 'utf-8'        # UTF-8 encoding
```

## Message Types

### 1. REQUEST
Client → Server request for an action.

```json
{
  "type": "REQUEST",
  "action": "LOGIN",
  "data": {
    "username": "player1",
    "password": "secret"
  }
}
```

### 2. RESPONSE
Server → Client response to a request.

```json
{
  "type": "RESPONSE",
  "action": "LOGIN",
  "status_code": 200,
  "data": {
    "user_id": 42,
    "session_token": "abc123..."
  }
}
```

### 3. NOTIFY
Server → Client notification (async event).

```json
{
  "type": "NOTIFY",
  "action": "PLAYER_JOINED",
  "data": {
    "room_id": 5,
    "player_name": "player2"
  }
}
```

### 4. ERROR
Server → Client error response.

```json
{
  "type": "ERROR",
  "action": "LOGIN",
  "status_code": 401,
  "error_msg": "Invalid username or password"
}
```

## Actions

### Authentication
- `REGISTER` - Register new account
- `LOGIN` - Authenticate user
- `LOGOUT` - End session

### Developer Actions
- `UPLOAD_GAME` - Upload new game
- `UPDATE_GAME` - Update existing game
- `REMOVE_GAME` - Remove game from store
- `LIST_MY_GAMES` - List developer's games

### Player Actions
- `LIST_GAMES` - Browse game store
- `GET_GAME_INFO` - Get game details
- `DOWNLOAD_GAME` - Download game files
- `CREATE_ROOM` - Create game room
- `JOIN_ROOM` - Join existing room
- `LEAVE_ROOM` - Leave room
- `LIST_ROOMS` - List active rooms
- `START_GAME` - Start game in room
- `RATE_GAME` - Rate and review game
- `GET_REVIEWS` - Get game reviews

### Notifications
- `PLAYER_JOINED` - Player joined room
- `PLAYER_LEFT` - Player left room
- `ROOM_UPDATED` - Room state changed
- `GAME_STARTED` - Game started

## Status Codes

Similar to HTTP status codes:

```python
SUCCESS = 200       # Request successful
CREATED = 201       # Resource created
BAD_REQUEST = 400   # Invalid request
UNAUTHORIZED = 401  # Authentication required
FORBIDDEN = 403     # Access denied
NOT_FOUND = 404     # Resource not found
CONFLICT = 409      # Resource conflict
SERVER_ERROR = 500  # Internal server error
```

## Error Handling

### Server-Side

```python
try:
    message = Protocol.receive_message(client_socket)
    if not message:
        # Client disconnected cleanly
        break

    response = process_message(message)
    Protocol.send_message(client_socket, response)

except ProtocolError as e:
    # Protocol-level error (connection, format, encoding)
    print(f"Protocol error: {e}")
    break  # Close connection
```

### Client-Side

```python
try:
    Protocol.send_message(socket, request)
    response = Protocol.receive_message(socket)

    if response and response.status_code == StatusCode.SUCCESS:
        # Handle success
        pass
    else:
        # Handle error
        print(f"Error: {response.error_msg}")

except ProtocolError as e:
    print(f"Communication error: {e}")
    # Reconnect or inform user
```

## Comparison with Previous Games

### puzzle Protocol
```python
# puzzle/db_server/protocol.py
send_message(sock, "LOGIN user pass")  # Plain text
→ recv_message(sock) → "OK LOGIN_SUCCESS"

# hw3 Unified Protocol
send_message(sock, Message(
    type=MessageType.REQUEST,
    action=Action.LOGIN,
    data={"username": "user", "password": "pass"}
))
→ receive_message(sock) → Message(
    type=MessageType.RESPONSE,
    status_code=StatusCode.SUCCESS,
    data={"session_token": "..."}
)
```

### guess_num Protocol
```cpp
// guess_num/common/net.hpp
send_line(fd, "GUESS 42");  // Newline-delimited text
→ recv_line(fd, line) → "RESULT LOW"

// hw3 Unified Protocol (same structure, JSON format)
{
  "type": "REQUEST",
  "action": "GUESS",
  "data": {"number": 42}
}
→ {
  "type": "RESPONSE",
  "status_code": 200,
  "data": {"result": "LOW"}
}
```

## Benefits of Unified Protocol

1. **Type Safety**: Structured Message objects vs string parsing
2. **Extensibility**: Easy to add new fields without breaking compatibility
3. **Debugging**: JSON is human-readable and tooling-friendly
4. **Error Handling**: Consistent ProtocolError across all components
5. **Partial I/O**: Robust handling inherited from puzzle pattern
6. **Thread Safety**: Stateless protocol safe for concurrent operations

## Usage Examples

### Server (Lobby/Developer/Data)

```python
from common.protocol import Protocol, ProtocolError, create_response

def handle_client(client_socket, addr):
    try:
        while True:
            try:
                message = Protocol.receive_message(client_socket)
                if not message:
                    break  # Client disconnected

                # Process message
                response = process_message(message)
                Protocol.send_message(client_socket, response)

            except ProtocolError as e:
                print(f"Protocol error: {e}")
                break
    finally:
        client_socket.close()
```

### Client (Player/Developer)

```python
from common.protocol import Protocol, ProtocolError, create_request

def send_request(socket, action, data):
    try:
        request = create_request(action, data, session_token=token)
        Protocol.send_message(socket, request)
        response = Protocol.receive_message(socket)
        return response
    except ProtocolError as e:
        print(f"Communication error: {e}")
        return None
```

## Migration from Old Patterns

### Before (puzzle style)
```python
# db_server/protocol.py
send_message(sock, f"ADDWIN {user} {delta}")
response = recv_message(sock)  # "OK" or "ERR ..."
```

### After (hw3 unified)
```python
# common/protocol.py
msg = create_request(Action.UPDATE_STATS, {
    "user_id": user,
    "win_delta": delta
})
Protocol.send_message(sock, msg)
response = Protocol.receive_message(sock)
if response.status_code == StatusCode.SUCCESS:
    # Success
```

## Testing

### Manual Testing
```bash
# Start servers
python3 server/data_server.py &
python3 server/lobby_server.py &
python3 server/developer_server.py &

# Test with clients
python3 player/lobby_client.py
python3 developer/developer_client.py
```

### Protocol Verification
- All messages properly framed with 4-byte header ✓
- JSON parsing never fails on valid messages ✓
- Partial I/O handled correctly ✓
- ProtocolError raised on invalid data ✓
- Clean connection close detected (returns None) ✓

## Future Enhancements

1. **Compression**: Add optional gzip compression for large messages
2. **Encryption**: TLS/SSL support for secure communication
3. **Binary Protocol**: Optional binary encoding for performance
4. **Versioning**: Protocol version negotiation
5. **Streaming**: Support for large file transfers with progress

## Summary

The unified protocol combines the best practices from `puzzle` (robust I/O handling) and `guess_num` (simple command structure) while adding modern JSON structure for flexibility. It provides a consistent, thread-safe, and maintainable foundation for the entire hw3 Game Store system.

---

**Related Files:**
- [common/protocol.py](../common/protocol.py) - Protocol implementation
- [server/lobby_server.py](../server/lobby_server.py) - Lobby server using protocol
- [server/developer_server.py](../server/developer_server.py) - Developer server using protocol
- [player/lobby_client.py](../player/lobby_client.py) - Player client using protocol
- [developer/developer_client.py](../developer/developer_client.py) - Developer client using protocol
