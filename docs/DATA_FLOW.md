# Data Flow and Processing

## Overview

This document explains how data flows through the hw3 Game Store system, from clients to servers to database, using the unified protocol.

## Architecture

```
┌─────────────────┐         ┌─────────────────┐
│ Player Client   │         │ Developer Client│
└────────┬────────┘         └────────┬────────┘
         │                           │
         │ Unified Protocol          │ Unified Protocol
         │ (4-byte + JSON)           │ (4-byte + JSON)
         │                           │
         ▼                           ▼
┌─────────────────┐         ┌─────────────────┐
│  Lobby Server   │         │Developer Server │
│   (Port 8002)   │         │   (Port 8001)   │
└────────┬────────┘         └────────┬────────┘
         │                           │
         │         Both use           │
         └──────►  Data Server  ◄────┘
                 (SQLite DB)
                 In-Process
```

## Data Processing Flow

### 1. Player Registration Flow

```
Player Client                Lobby Server              Data Server
     │                            │                         │
     │──── REGISTER ────────────► │                         │
     │    {username, password}    │                         │
     │                            │─── register_player() ──►│
     │                            │    (hash password)       │
     │                            │                         │
     │                            │◄──── (success/fail) ────│
     │                            │      + user_id          │
     │◄─── RESPONSE ─────────────│                         │
     │    {status_code, data}     │                         │
```

**Data Transformations:**
1. Client: Plain password → JSON message
2. Lobby: Extract data → call DB function
3. Data Server: Hash password (SHA-256) → Store in SQLite
4. Lobby: DB response → JSON response
5. Client: Parse JSON → Display result

### 2. Game Upload Flow (Developer)

```
Developer Client         Developer Server          Data Server
     │                         │                        │
     │─── UPLOAD_GAME ────────►│                        │
     │  {game_config}          │                        │
     │                         │── create_game() ──────►│
     │                         │                        │
     │                         │◄─── game_id ───────────│
     │                         │                        │
     │                         │── add_version() ───────►│
     │                         │   (file_path)          │
     │                         │                        │
     │◄── RESPONSE ────────────│                        │
     │   {upload_path}         │                        │
     │                         │                        │
     │─── [File Transfer] ────►│                        │
     │   (ZIP archive)         │                        │
```

**Data Transformations:**
1. Developer: game_config.json → JSON message
2. Dev Server: Extract → Create DB entries
3. Data Server: Store metadata in SQLite
4. Dev Server: Create upload directory
5. Developer: ZIP game files → Binary transfer
6. Dev Server: Extract ZIP to uploaded_games/

### 3. Game Download Flow (Player)

```
Player Client           Lobby Server            Data Server
     │                       │                       │
     │── DOWNLOAD_GAME ─────►│                       │
     │   {game_id}           │                       │
     │                       │─── get_game_info() ──►│
     │                       │                       │
     │                       │◄── {file_path, ...} ──│
     │                       │                       │
     │                       │ [Verify file exists]  │
     │                       │                       │
     │◄── RESPONSE ──────────│                       │
     │   {version, ...}      │                       │
     │                       │                       │
     │◄── [File Transfer] ───│                       │
     │   (ZIP archive)       │                       │
```

**Data Transformations:**
1. Player: game_id → JSON request
2. Lobby: Query DB for game metadata
3. Data Server: Return file path + metadata
4. Lobby: ZIP game directory → Send to client
5. Player: Receive ZIP → Extract to downloads/

### 4. Room Creation and Game Start Flow

```
Player 1              Lobby Server           Game Server
  │                        │                      │
  │─── CREATE_ROOM ───────►│                      │
  │   {game_id}            │                      │
  │                        │ [Create room in DB]  │
  │                        │ [Track in memory]    │
  │◄── RESPONSE ───────────│                      │
  │   {room_id}            │                      │
  │                        │                      │
  │─── START_GAME ────────►│                      │
  │   {room_id}            │                      │
  │                        │─── spawn() ─────────►│
  │                        │   (dynamic port)      │
  │                        │                      │
  │◄── GAME_START ────────│                      │
  │   {host, port}         │                      │
  │                        │                      │
  │───── [Connect to Game Server] ──────────────►│
  │                                                │
```

**Data Transformations:**
1. Player: Room parameters → JSON request
2. Lobby: Create room (DB + in-memory state)
3. Lobby: Spawn game server subprocess
4. Lobby: Return connection info to players
5. Players: Connect directly to game server
6. Game: Report results back to lobby

### 5. Game Result Processing

```
Game Server          Lobby Server           Data Server
     │                    │                      │
     │─ REPORT_RESULT ───►│                      │
     │  {room_id,         │                      │
     │   winner,          │                      │
     │   results: {...}}  │                      │
     │                    │── create_gamelog()──►│
     │                    │   (match_id,         │
     │                    │    player_stats)     │
     │                    │                      │
     │                    │── update_room() ─────►│
     │                    │   (status=waiting)   │
     │                    │                      │
     │                    │─ NOTIFY: GAME_ENDED ─►Players
     │                    │  {winner, results}    │
```

**Data Transformations:**
1. Game Server: Game state → JSON results
2. Lobby: Extract results → Store game log
3. Data Server: Create match record in SQLite
4. Lobby: Update room status
5. Lobby: Broadcast results to players

## Data Formats at Each Layer

### Wire Format (All Communications)
```
[4 bytes: length] [JSON UTF-8 bytes]
```

### Database Layer (SQLite)
```sql
-- Users (developers/players)
CREATE TABLE developers (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE,
    password_hash TEXT,
    created_at TIMESTAMP
);

-- Games
CREATE TABLE games (
    id INTEGER PRIMARY KEY,
    name TEXT,
    developer_id INTEGER,
    description TEXT,
    game_type TEXT,
    min_players INTEGER,
    max_players INTEGER,
    is_active BOOLEAN
);

-- Game Versions
CREATE TABLE game_versions (
    id INTEGER PRIMARY KEY,
    game_id INTEGER,
    version TEXT,
    file_path TEXT,
    is_latest BOOLEAN,
    changelog TEXT
);

-- Reviews
CREATE TABLE reviews (
    id INTEGER PRIMARY KEY,
    game_id INTEGER,
    player_id INTEGER,
    rating INTEGER CHECK(rating >= 1 AND rating <= 5),
    comment TEXT,
    UNIQUE(game_id, player_id)
);
```

### In-Memory State (Lobby Server)
```python
# Room tracking
rooms = {
    room_id: {
        "members": [player_id_1, player_id_2],
        "game_server_port": 12345,
        "status": "playing"
    }
}

# Active games
active_games = {
    room_id: {
        "process": subprocess.Popen(...),
        "port": 12345,
        "players": [player1, player2]
    }
}
```

### File System Layout
```
uploaded_games/
├── puzzle/
│   ├── game_config.json
│   ├── game_server/
│   │   ├── game_server.py
│   │   └── tetris_engine.py
│   └── game_client.py
└── guess_num/
    ├── game_config.json
    ├── Makefile
    ├── guess.cpp
    └── common/
        └── net.hpp
```

## Unified Protocol Benefits

### Before (Different Protocols)
- **puzzle**: 4-byte + string → DB parses "COMMAND ARG1 ARG2"
- **guess_num**: Line-based → Parse space-separated commands
- **hw3 initial**: Different formats per server

### After (Unified)
- **All components**: 4-byte + JSON → Structured Message objects
- **Consistent error handling**: ProtocolError everywhere
- **Type-safe data**: No string parsing bugs
- **Easy to extend**: Add fields without breaking compatibility

## Data Processing Patterns

### Pattern 1: Request-Response (Synchronous)
```python
# Client sends request
request = create_request(Action.LIST_GAMES, {})
Protocol.send_message(socket, request)

# Server processes and responds
response = process_message(request)
Protocol.send_message(socket, response)

# Client receives response
response = Protocol.receive_message(socket)
```

### Pattern 2: Notify (Asynchronous)
```python
# Server pushes notification to clients
for player_id in room_players:
    notify = create_notification(Action.PLAYER_JOINED, {
        "room_id": room_id,
        "player_name": new_player
    })
    send_to_user(player_id, notify)
```

### Pattern 3: File Transfer
```python
# After metadata exchange
response = create_response(Action.DOWNLOAD_GAME, StatusCode.SUCCESS, {
    "file_path": "/path/to/game"
})
Protocol.send_message(socket, response)

# Then send file using Protocol.send_file()
Protocol.send_file(socket, file_path)
```

## Thread Safety

### Lobby Server
```python
# Room state protected by lock
lock = threading.Lock()

with lock:
    rooms[room_id]["members"].append(player_id)

# Protocol is stateless - thread-safe
# Each thread has its own socket
```

### Data Server
```python
# SQLite with thread-safe wrapper
lock = threading.Lock()

with lock:
    conn = self.get_connection()
    cursor.execute(...)
    conn.commit()
```

## Error Propagation

```
Layer 1: Network
   ↓ socket.error → ProtocolError
Layer 2: Protocol
   ↓ ProtocolError → Log + Close connection
Layer 3: Server
   ↓ Business logic error → ERROR response
Layer 4: Client
   ↓ Display error to user
```

## Comparison with Previous Games

### puzzle Data Flow
```
Player → Lobby Server → DB Server → SQLite
         (JSON)         (String)
         Protocol       Protocol
```

### guess_num Data Flow
```
Player → Lobby (DB) Server → File (users.db)
         (Line-based)
         send_line/recv_line
```

### hw3 Unified Data Flow
```
Player/Dev → Lobby/Dev Server → Data Server → SQLite
             (JSON Protocol)    (Python API)
             Unified across all components
```

## Key Improvements

1. **Standardized Format**: JSON everywhere (wire protocol)
2. **Type Safety**: Message objects vs string parsing
3. **Error Handling**: Consistent ProtocolError
4. **Scalability**: Thread-safe design
5. **Maintainability**: Single protocol implementation
6. **Debugging**: JSON is human-readable

## Summary

The hw3 system uses a unified protocol inspired by `puzzle` (robust I/O) and `guess_num` (simple commands) but with structured JSON for modern, maintainable client-server communication. Data flows consistently through:

1. **Wire**: 4-byte length + JSON UTF-8
2. **Application**: Message objects with type checking
3. **Database**: SQLite with thread-safe wrapper
4. **File System**: Organized game uploads

This provides a solid foundation for the Game Store shopping center with clear data flow and processing at every layer.
