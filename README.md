# HW3: Game Store System

Network Programming - Game Platform with Lobby and Store

---

## Quick Start

### Local Testing (Single Machine)

#### 1. Start Servers
```bash
cd hw3
./start_servers.sh
```

#### 2. Start Developer Client (Upload Games)
```bash
cd developer
python3 developer_client.py
```

#### 3. Start Player Client(s)
```bash
cd player
python3 lobby_client.py
```

#### 4. Stop Everything
```bash
./stop_servers.sh
```

---

### Remote Testing (NYCU Servers)

#### Available NYCU Servers
```
linux1.cs.nycu.edu.tw  →  140.113.17.11
linux2.cs.nycu.edu.tw  →  140.113.17.12
linux3.cs.nycu.edu.tw  →  140.113.17.13
linux4.cs.nycu.edu.tw  →  140.113.17.14
```

#### Step 1: SSH to Remote Server
```bash
ssh chungyc711@linux1.cs.nycu.edu.tw
```

#### Step 2: Start Servers on Remote Machine
```bash
cd /net/cs/112/112550210/hw3
./start_servers.sh
```

You should see:
```
================================================
  Game Store System - Server Startup
================================================

✓ Database Server started (PID: XXXXX)
✓ Lobby Server started (PID: XXXXX)

Server Status:
  - Database Server: 127.0.0.1:8000 (localhost only)
  - Lobby Server:    0.0.0.0:8002   (accepts remote connections)
```

#### Step 3: Connect Developer Client (from your Mac)
```bash
cd /Users/ninachung/Desktop/hw3/developer
python3 developer_client.py --host 140.113.17.11 --port 8002
```

#### Step 4: Connect Player Client (from your Mac)
```bash
cd /Users/ninachung/Desktop/hw3/player
python3 lobby_client.py --host 140.113.17.11 --port 8002
```

**Note:** Keep the SSH session to the remote server open while clients are connected.

**📖 See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for detailed deployment instructions**

---

## Add Your Games

1. **Place game folder in `developer/games/`**

2. **Add `game_config.json` to your game folder:**
```json
{
  "name": "YourGame",
  "version": "1.0.0",
  "author": "YourName",
  "description": "Game description",
  "game_type": "CLI",
  "min_players": 2,
  "max_players": 2,
  "server_entry": "game_server.py",
  "client_entry": "game_client.py"
}
```

3. **Upload via Developer Client:**
   - Register → Login → Upload New Game → Select your game

---

## Complete Demo Workflow

### Developer Side:
1. Start developer client
2. Register account (e.g., `dev1` / `password123`)
3. Login
4. Upload your first game
5. Upload your second game

### Player Side:
1. Start lobby client (enter player name, e.g., "Player1")
2. Register account (e.g., `player1` / `password123`)
3. Login
4. Browse store (see uploaded games)
5. Download a game
6. Create room
7. Wait for Player 2 to join
8. After playing, rate the game

### Second Player:
1. Start lobby client (enter player name, e.g., "Player2")
2. Register and login (e.g., `player2` / `password123`)
3. View room list
4. Join Player 1's room
5. Play together

---

## System Architecture

```
Developer Client  ──┐
                    ├─→  Lobby Server (8002)  ─→  Data Server (8000, 127.0.0.1 only)
Lobby Client(s)   ──┘

✅ NEW: Both developers and players connect to the SAME Lobby Server!
✅ Database Server only accessible from localhost (prevents race conditions)

Unified Protocol (All Communications):
- Wire Format: [4-byte length header][JSON UTF-8 body]
- Inspired by puzzle (robust I/O) + guess_num (simple commands)
- Structured Message objects with type safety
- Consistent error handling with ProtocolError

File Storage:
- server/uploaded_games/    ← Games available for download (puzzle, guess_num included)
- developer/games/          ← Your game development workspace
- player/downloads/         ← Downloaded games per player
```

**⚠️ IMPORTANT:** The Developer Server (port 8001) has been removed! Developer functionality is now handled by the Lobby Server (port 8002).

**Pre-installed Games:**
- `2-Player Competitive Tetris` (puzzle) - Real-time multiplayer Tetris
- `Number Guessing Battle` (guess_num) - Turn-based number guessing game

---

## Deploy to Linux Server

```bash
# On server
git clone <your-repo>
cd hw3
./scripts/start_all_servers.sh

# On your local machine
./scripts/start_developer_client.sh <SERVER_IP> 8001
./scripts/start_lobby_client.sh <SERVER_IP> 8002
```

---

## Utility Scripts

```bash
./scripts/start_all_servers.sh         # Start all servers
./scripts/stop_all_servers.sh          # Kill all servers
./scripts/clean_database.sh            # Reset database
python3 scripts/populate_test_data.py  # Add test accounts
```

---

## Project Structure

```
hw3/
├── common/
│   ├── protocol.py                    # Unified protocol (4-byte + JSON)
│   └── __init__.py
├── server/
│   ├── data_server.py                 # SQLite database layer
│   ├── developer_server.py            # Developer operations (port 8001)
│   ├── lobby_server.py                # Player operations (port 8002)
│   └── uploaded_games/                # Game repository
│       ├── puzzle/                    # 2-Player Tetris
│       └── guess_num/                 # Number Guessing Battle
├── developer/
│   ├── developer_client.py            # Developer CLI
│   └── games/                         # Game development workspace
├── player/
│   ├── lobby_client.py                # Player CLI
│   └── downloads/                     # Downloaded games per player
├── docs/
│   ├── UNIFIED_PROTOCOL.md            # Protocol specification
│   └── DATA_FLOW.md                   # Data flow diagrams
├── scripts/                           # Automation scripts
├── puzzle/                            # Original puzzle game (reference)
├── guess_num/                         # Original guess_num game (reference)
└── README.md                          # This file
```

---

## Features Implemented

**Developer (25 pts):**
- ✅ Upload games (D1 - 10 pts)
- ✅ Update games (D2 - 10 pts)
- ✅ Remove games (D3 - 5 pts)

**Player (30 pts):**
- ✅ Browse store (P1 - 5 pts)
- ✅ Download/update games (P2 - 10 pts)
- ✅ Create/join rooms (P3 - 10 pts)
- ✅ Rate & review games (P4 - 5 pts)

**System (15 pts):**
- ✅ Clean architecture (5 pts)
- ✅ Menu-driven UX (5 pts)
- ✅ Code quality (5 pts)

**Q&A (15 pts):** Prepared
**Games (5-15 pts):** Based on your game implementation

**Total Base:** 85-100 pts

---

## Requirements

- Python 3.8+
- No external dependencies (uses standard library only)

---

## Troubleshooting

**Servers won't start:**
```bash
./scripts/stop_all_servers.sh
./scripts/start_all_servers.sh
```

**Port already in use:**
```bash
lsof -i :8000
lsof -i :8001
lsof -i :8002
kill -9 <PID>
```

**Reset everything:**
```bash
./scripts/stop_all_servers.sh
./scripts/clean_database.sh
rm -rf server/uploaded_games/*
./scripts/start_all_servers.sh
```

---

## Team Information

**Team Members:** [Your Name] - [Student ID]

**Server:** [Your Server IP]
- Database Server: Port 8000 (localhost only - not accessible externally)
- Lobby Server: Port 8002 (handles BOTH players and developers)

**Repository:** [GitHub URL]

**📖 See [FINAL_ARCHITECTURE.md](FINAL_ARCHITECTURE.md) for complete architecture documentation**

---

## Unified Protocol

This project uses a **unified communication protocol** across all components, inspired by the best practices from puzzle and guess_num games:

### Key Features
- **Wire Format**: 4-byte length prefix (big-endian) + JSON UTF-8 body
- **Robust I/O**: Handles partial sends/receives (from puzzle pattern)
- **Structured Messages**: Type-safe Message objects with JSON serialization
- **Error Handling**: Consistent ProtocolError exceptions across all components
- **Thread-Safe**: Stateless protocol safe for concurrent operations

### Message Structure
```json
{
  "type": "REQUEST|RESPONSE|NOTIFY|ERROR",
  "action": "LOGIN|REGISTER|CREATE_ROOM|...",
  "data": { /* action-specific payload */ },
  "session_token": "optional auth token",
  "status_code": 200,
  "error_msg": "optional error message"
}
```

### Documentation
- [**UNIFIED_PROTOCOL.md**](docs/UNIFIED_PROTOCOL.md) - Complete protocol specification
- [**DATA_FLOW.md**](docs/DATA_FLOW.md) - Data flow and processing diagrams

### Comparison with Previous Games

| Feature | puzzle | guess_num | hw3 Unified |
|---------|--------|-----------|-------------|
| Wire Format | 4-byte + UTF-8 string | Line-based (newline) | 4-byte + JSON |
| Message Parsing | String split | String split | JSON deserialize |
| Error Handling | ProtocolError | Return codes | ProtocolError |
| Type Safety | String | String | Message objects |
| Extensibility | Low | Low | High (JSON) |

---

## License

Academic project for Network Programming course.
