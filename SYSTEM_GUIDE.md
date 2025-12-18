# Game Store System - Complete Architecture & Testing Guide

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [System Flow](#system-flow)
3. [How It Works](#how-it-works)
4. [Testing Guide](#testing-guide)
5. [File Structure](#file-structure)
6. [Security Features](#security-features)

---

## Architecture Overview

### Current Architecture (2-Tier)

```
┌─────────────────────┐
│  Developer Client   │  (developer/developer_client.py)
│  (port 8002)        │
└──────────┬──────────┘
           │
           │  TCP Connection
           │
           ▼
┌─────────────────────┐         ┌─────────────────────┐
│   Lobby Server      │────────▶│  Database Server    │
│   (port 8002)       │  TCP    │  (port 8000)        │
│   0.0.0.0           │         │  127.0.0.1 ONLY     │
└─────────────────────┘         └─────────────────────┘
           ▲
           │
           │  TCP Connection
           │
┌──────────┴──────────┐
│   Player Client     │  (player/lobby_client.py)
│   (port 8002)       │
└─────────────────────┘
```

### Key Points

1. **Only 2 Servers**:
   - Database Server (port 8000, localhost only)
   - Lobby Server (port 8002, public)

2. **Both Client Types Connect to Port 8002**:
   - Developer Client → Lobby Server (8002)
   - Player Client → Lobby Server (8002)

3. **Database Isolation**:
   - Database only accessible from 127.0.0.1 (localhost)
   - Clients CANNOT access database directly
   - Prevents race conditions (競爭)

---

## System Flow

### Startup Flow

```
Step 1: Database Server Starts
  ├─ Binds to 127.0.0.1:8000
  ├─ Initializes SQLite database
  └─ Waits for Lobby Server connection

Step 2: Lobby Server Starts
  ├─ Connects to Database Server (127.0.0.1:8000)
  ├─ Binds to 0.0.0.0:8002
  └─ Waits for client connections

Step 3: Clients Connect
  ├─ Developer Client → 0.0.0.0:8002
  └─ Player Client → 0.0.0.0:8002
```

### Request Flow Example: Developer Uploads Game

```
1. Developer Client
   ↓ UPLOAD_GAME request (with session_token)

2. Lobby Server (port 8002)
   ├─ Receives request
   ├─ Verifies session via DB_VERIFY_SESSION → Database Server
   │  └─ Database Server validates and returns user_id
   ├─ Creates game via DB_CREATE_GAME → Database Server
   │  └─ Database Server stores metadata and returns game_id
   ├─ Creates local game directory
   └─ Returns success to Developer Client

3. Developer Client
   └─ Receives confirmation
```

### Request Flow Example: Player Login

```
1. Player Client
   ↓ LOGIN request (username, password, user_type: "player")

2. Lobby Server (port 8002)
   ├─ Receives request
   ├─ Forwards to Database Server with user_type
   │
3. Database Server (port 8000)
   ├─ Validates player credentials
   ├─ Creates session token
   └─ Returns (user_id, session_token)

4. Lobby Server
   └─ Forwards response to Player Client

5. Player Client
   └─ Stores session_token for future requests
```

### Authentication Flow

Both players and developers authenticate through the **same Lobby Server**, but are distinguished by the `user_type` field:

**Developer Registration/Login:**
```json
{
  "action": "REGISTER" | "LOGIN",
  "data": {
    "username": "dev1",
    "password": "pass123",
    "user_type": "developer"  ← This distinguishes developers
  }
}
```

**Player Registration/Login:**
```json
{
  "action": "REGISTER" | "LOGIN",
  "data": {
    "username": "player1",
    "password": "pass123",
    "user_type": "player"  ← This distinguishes players (or omit, defaults to player)
  }
}
```

The Lobby Server then calls:
- `db.login_developer()` for developers
- `db.login_player()` for players

---

## How It Works

### 1. Database Server (`server/data_server.py`)

**Purpose**: Centralized database management

**Functionality**:
- Runs as TCP server on `127.0.0.1:8000` (localhost only)
- Handles all SQLite operations
- Thread-safe with locks and WAL mode
- Only accepts connections from Lobby Server

**Key Classes**:
- `DataServer`: SQLite operations (CRUD for users, games, reviews)
- `DatabaseTCPServer`: TCP wrapper that handles protocol messages

**Protocol Actions Handled**:
- `REGISTER` (with user_type: developer/player)
- `LOGIN` (with user_type: developer/player)
- `LOGOUT`
- `DB_VERIFY_SESSION`
- `DB_CREATE_GAME`, `DB_ADD_GAME_VERSION`, `DB_REMOVE_GAME`
- `DB_GET_DEVELOPER_GAMES`, `DB_GET_ALL_ACTIVE_GAMES`, `DB_GET_GAME_INFO`
- `DB_ADD_REVIEW`, `DB_GET_GAME_REVIEWS`

### 2. Lobby Server (`server/lobby_server.py`)

**Purpose**: Unified application server for all clients

**Functionality**:
- Runs as TCP server on `0.0.0.0:8002` (public)
- Connects to Database Server on startup
- Handles BOTH player and developer operations
- Proxies all database requests through `DatabaseClient`

**Key Components**:
- **Player Operations**: Browse games, download, rooms, reviews
- **Developer Operations**: Upload, update, remove games
- **Authentication**: Handles both player and developer login/register
- **Room Management**: In-memory room tracking

**Protocol Actions Handled**:
- Authentication: `REGISTER`, `LOGIN`, `LOGOUT`
- Developer: `UPLOAD_GAME`, `UPDATE_GAME`, `REMOVE_GAME`, `LIST_MY_GAMES`
- Player: `LIST_GAMES`, `GET_GAME_INFO`, `DOWNLOAD_GAME`
- Rooms: `LIST_ROOMS`, `CREATE_ROOM`, `JOIN_ROOM`, `LEAVE_ROOM`
- Reviews: `RATE_GAME`, `GET_REVIEWS`

### 3. Database Client (`server/db_client.py`)

**Purpose**: TCP client wrapper for Lobby Server to communicate with Database Server

**Functionality**:
- Connects to Database Server (127.0.0.1:8000)
- Translates method calls to Protocol messages
- Provides same API as old direct database access

**Example Usage in Lobby Server**:
```python
# Lobby Server initialization
self.db = DatabaseClient(db_host='127.0.0.1', db_port=8000)
self.db.connect()

# Lobby Server handling login
success, user_id, token = self.db.login_player(username, password)
# Internally sends TCP message to Database Server
```

### 4. Developer Client (`developer/developer_client.py`)

**Purpose**: CLI interface for game developers

**Connects To**: Lobby Server (port 8002)

**Operations**:
1. Register/Login (with `user_type: "developer"`)
2. Upload new games
3. Update existing games
4. Remove games
5. List my games

### 5. Player Client (`player/lobby_client.py`)

**Purpose**: CLI interface for players

**Connects To**: Lobby Server (port 8002)

**Operations**:
1. Register/Login (with `user_type: "player"`)
2. Browse game store
3. Download/update games
4. Create/join game rooms
5. Rate and review games

---

## Testing Guide

### Quick Start Test

**Terminal 1: Start Servers**
```bash
cd /Users/ninachung/Desktop/hw3
./start_servers.sh
```

**Expected Output:**
```
================================================
  Game Store System - Server Startup
================================================

Checking for existing servers...
✓ All ports are clear

Starting Database Server (port 8000)...
Database initialized successfully
Database Server listening on 127.0.0.1:8000
ONLY lobby_server and developer_server should connect to this server!
✓ Database Server started (PID: 4847)

Starting Lobby Server (port 8002)...
✓ Connected to Database Server at 127.0.0.1:8000
Lobby Server listening on 0.0.0.0:8002
✓ Lobby Server started (PID: 4851)

================================================
  All servers are running!
================================================

Server Status:
  - Database Server: 127.0.0.1:8000 (PID: 4847)
  - Lobby Server:    0.0.0.0:8002   (PID: 4851)

Architecture:
  Developer Client ──┐
                     ├──→ Lobby Server (8002) ──→ Database Server (8000)
  Player Client ─────┘

✅ Both players AND developers connect to the SAME Lobby Server!
✅ Only the Lobby Server can access the Database (no direct client access)

To stop all servers, run: ./stop_servers.sh
Or press Ctrl+C to stop this script (servers will continue running)...
```

**Server Activity Logs (When clients connect):**
```
[Lobby] Connection from ('127.0.0.1', 49332)
[Lobby] Received REGISTER from ('127.0.0.1', 49332)
[DB] Connection from ('127.0.0.1', 49330)
[DB] Received REGISTER from ('127.0.0.1', 49330)
[Lobby] Received LOGIN from ('127.0.0.1', 49332)
[DB] Received LOGIN from ('127.0.0.1', 49330)
```

This shows the correct flow: **Client → Lobby → Database**

---

**Terminal 2: Developer Client Test**
```bash
cd /Users/ninachung/Desktop/hw3/developer
python3 developer_client.py
```

**Test Steps:**
```
1. Select: 1 (Register)
   Username: dev1
   Password: pass123
   Confirm: pass123
   Expected: ✓ Developer registration successful

2. Select: 2 (Login)
   Username: dev1
   Password: pass123
   Expected: ✓ Login successful! Welcome, dev1

3. Select: 1 (My Games)
   Expected: You haven't uploaded any games yet.

4. Select: 2 (Upload New Game) [if you have games in developer/games/]
   Expected: Game upload flow

5. Select: 5 (Logout)
   Expected: ✓ Logged out successfully
```

---

**Terminal 3: Player Client 1 Test**
```bash
cd /Users/ninachung/Desktop/hw3/player
python3 lobby_client.py
```

**When prompted for player name:** `Alice`

**Test Steps:**
```
1. Select: 1 (Register)
   Username: player1
   Password: pass123
   Confirm: pass123
   Expected: ✓ Player registration successful

2. Select: 2 (Login)
   Username: player1
   Password: pass123
   Expected: ✓ Login successful! Welcome, player1

3. Select: 1 (Browse Game Store)
   Expected: List of available games

4. Select: 3 (Game Rooms) → 1 (Create New Room)
   Expected: Room created successfully

5. Select: 4 (Logout)
   Expected: ✓ Logged out successfully
```

---

**Terminal 4: Player Client 2 Test**
```bash
cd /Users/ninachung/Desktop/hw3/player
python3 lobby_client.py
```

**When prompted for player name:** `Bob`

**Test Steps:**
```
1. Select: 1 (Register)
   Username: player2
   Password: pass123

2. Select: 2 (Login)
   Username: player2
   Password: pass123

3. Select: 3 (Game Rooms) → 2 (Join Room)
   Enter Room ID: 1
   Expected: ✓ Joined room successfully
```

---

**Terminal 5: Verify Architecture**
```bash
# Check servers are running
lsof -i :8000 -i :8002 | grep LISTEN
```

**Expected Output:**
```
python3.1 XXXX ... TCP localhost:irdmi (LISTEN)        # Database Server (8000)
python3.1 YYYY ... TCP *:teradataordbms (LISTEN)       # Lobby Server (8002)
```

**✅ Verification Checklist:**
- [ ] Exactly 2 servers running (not 3!)
- [ ] Port 8000: Database Server (localhost only)
- [ ] Port 8002: Lobby Server (public)
- [ ] NO server on port 8001 (Developer Server removed!)
- [ ] Both clients connect to same port (8002)

---

**Stop Everything:**
```bash
cd /Users/ninachung/Desktop/hw3
./stop_servers.sh
```

**Expected Output:**
```
================================================
  Game Store System - Stopping Servers
================================================

Reading server PIDs from file...
✓ Servers stopped from PID file

Checking for any remaining servers by port...

✓ All servers stopped
```

---

## File Structure

### Servers
```
server/
├── data_server.py          # Database TCP Server (port 8000)
│   ├── DataServer class    # SQLite operations
│   └── DatabaseTCPServer   # TCP wrapper
│
├── lobby_server.py         # Unified Lobby Server (port 8002)
│   ├── Player handlers     # Browse, download, rooms, reviews
│   └── Developer handlers  # Upload, update, remove games
│
├── db_client.py           # Database client for Lobby Server
│   └── DatabaseClient     # TCP client wrapper
│
└── uploaded_games/        # Game files storage
```

### Clients
```
developer/
├── developer_client.py    # Developer CLI (connects to 8002)
└── games/                # Game development workspace

player/
├── lobby_client.py       # Player CLI (connects to 8002)
└── downloads/            # Downloaded games per player
```

### Common
```
common/
└── protocol.py           # Unified protocol
    ├── Message class     # Structured messages
    ├── Protocol class    # Send/receive logic
    └── Action enum       # All action types including DB_* internal actions
```

### Scripts
```
start_servers.sh          # Start DB + Lobby servers
stop_servers.sh           # Stop all servers
```

### Documentation
```
README.md                 # Main project README
SYSTEM_GUIDE.md          # This file - complete guide
TEST_COMMANDS.md         # Quick test commands reference
```

---

## Security Features

### 1. Database Isolation

**Implementation:**
```python
# Database Server binds to localhost only
server_socket.bind(('127.0.0.1', 8000))  # NOT 0.0.0.0!
```

**Benefit**: External clients physically cannot connect to database

### 2. No Direct Client Access

```
❌ BLOCKED: Client → Database Server (port 8000 is 127.0.0.1 only)
✅ ALLOWED: Client → Lobby Server → Database Server
```

### 3. Single Database Process

- Only ONE process manages the database
- Thread-safe with locks
- SQLite WAL mode for concurrent reads
- No race conditions (無競爭)

### 4. Session-Based Authentication

```python
# All protected operations require session_token
def handle_upload_game(self, message):
    session_token = message.session_token
    valid, developer_id = self.db.verify_session(session_token, 'developer')
    if not valid:
        return UNAUTHORIZED
```

### 5. Role Separation

- Developers stored in `developers` table
- Players stored in `players` table
- Different authentication paths
- Session verification checks user type

---

## Protocol Overview

### Message Format

```python
{
  "type": "REQUEST" | "RESPONSE" | "NOTIFY",
  "action": "LOGIN" | "UPLOAD_GAME" | "CREATE_ROOM" | ...,
  "data": { ... },                    # Action-specific payload
  "session_token": "abc123...",       # Optional auth token
  "status_code": 200,                 # Response only
  "error_msg": "Error description"    # Response only (on error)
}
```

### Wire Format

```
[4-byte length (big-endian)][JSON UTF-8 bytes]
```

### Client-Side Actions
- `REGISTER`, `LOGIN`, `LOGOUT`
- `UPLOAD_GAME`, `UPDATE_GAME`, `REMOVE_GAME`, `LIST_MY_GAMES` (Developer)
- `LIST_GAMES`, `GET_GAME_INFO`, `DOWNLOAD_GAME` (Player)
- `CREATE_ROOM`, `JOIN_ROOM`, `LEAVE_ROOM`, `LIST_ROOMS`
- `RATE_GAME`, `GET_REVIEWS`

### Internal (Server-to-DB) Actions
- `DB_VERIFY_SESSION`
- `DB_CREATE_GAME`, `DB_ADD_GAME_VERSION`, `DB_REMOVE_GAME`
- `DB_GET_DEVELOPER_GAMES`, `DB_GET_ALL_ACTIVE_GAMES`, `DB_GET_GAME_INFO`
- `DB_ADD_REVIEW`, `DB_GET_GAME_REVIEWS`

---

## Summary

### What We Built

✅ **2-Tier Architecture**:
- Database Server (localhost only)
- Lobby Server (handles both players & developers)

✅ **Unified Access**:
- Both client types connect to port 8002
- Distinguished by `user_type` field

✅ **Secure & Isolated**:
- Database only accessible from localhost
- No direct client access
- Single database process

✅ **No Race Conditions**:
- Centralized database management
- Thread-safe operations
- Proper locking

### Key Innovation

**Before**: 3 servers (Database, Developer Server, Lobby Server)
**After**: 2 servers (Database, Lobby Server)

**Result**:
- Simpler architecture
- Same functionality
- Better security
- No race conditions (無競爭)

### Flow Summary

```
1. DB Server starts (127.0.0.1:8000)
2. Lobby Server starts and connects to DB
3. Clients (Developer/Player) connect to Lobby Server (8002)
4. Lobby Server proxies all data operations to DB
5. Database only accessible via Lobby Server
```

**The exact flow you requested!** ✅
