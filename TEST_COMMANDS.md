# Test Commands for Game Store System

## Quick Test (Copy & Paste)

### Terminal 1: Start Servers
```bash
cd /Users/ninachung/Desktop/hw3
./start_servers.sh
```

**Expected Output:**
```
✓ Database Server started (PID: XXXX)
✓ Lobby Server started (PID: YYYY)
✅ Both players AND developers connect to the SAME Lobby Server!
```

---

### Terminal 2: Test Developer Client
```bash
cd /Users/ninachung/Desktop/hw3/developer
python3 developer_client.py
```

**Test Flow:**
```
1. Register: dev1 / pass123
2. Login: dev1 / pass123
3. Select "1" (My Games) - should be empty
4. Logout
```

---

### Terminal 3: Test Player Client 1
```bash
cd /Users/ninachung/Desktop/hw3/player
python3 lobby_client.py
```

**When prompted:** Enter player name: `Alice`

**Test Flow:**
```
1. Register: player1 / pass123
2. Login: player1 / pass123
3. Select "1" (Browse Game Store)
4. Select "3" (Game Rooms) → "1" (Create New Room)
```

---

### Terminal 4: Test Player Client 2
```bash
cd /Users/ninachung/Desktop/hw3/player
python3 lobby_client.py
```

**When prompted:** Enter player name: `Bob`

**Test Flow:**
```
1. Register: player2 / pass123
2. Login: player2 / pass123
3. Select "3" (Game Rooms) → "2" (Join Room) → Room ID: 1
```

---

### Terminal 5: Verify Architecture
```bash
# Check servers are running
lsof -i :8000 -i :8002 | grep LISTEN

# Expected: 2 servers only
# - Port 8000: Database Server (localhost only)
# - Port 8002: Lobby Server (public)
# - NO port 8001 (Developer Server removed!)

# Check processes
ps aux | grep -E "data_server|lobby_server" | grep -v grep

# Expected: 2 Python processes only
```

---

### Stop Everything
```bash
cd /Users/ninachung/Desktop/hw3
./stop_servers.sh
```

---

## Server Logs to Watch

When clients connect, you should see in **Terminal 1** (servers):

```
[Lobby] Connection from ('127.0.0.1', XXXXX)
[Lobby] Received REGISTER from ('127.0.0.1', XXXXX)
[DB] Connection from ('127.0.0.1', YYYYY)
[DB] Received REGISTER from ('127.0.0.1', YYYYY)
[Lobby] Received LOGIN from ('127.0.0.1', XXXXX)
[DB] Received LOGIN from ('127.0.0.1', YYYYY)
```

This shows:
1. Client → Lobby Server (port 8002)
2. Lobby Server → Database Server (port 8000)
3. Data flows through the correct architecture!

---

## One-Liner Tests

**Start everything:**
```bash
cd /Users/ninachung/Desktop/hw3 && ./start_servers.sh
```

**Test developer client:**
```bash
cd /Users/ninachung/Desktop/hw3/developer && python3 developer_client.py
```

**Test player client:**
```bash
cd /Users/ninachung/Desktop/hw3/player && python3 lobby_client.py
```

**Verify ports:**
```bash
lsof -i :8000 -i :8002 | grep LISTEN
```

**Stop all:**
```bash
cd /Users/ninachung/Desktop/hw3 && ./stop_servers.sh
```

---

## Expected Architecture Verification

**✅ Correct:**
```
Developer Client (port 8002) ──┐
                               ├──→ Lobby Server ──→ Database Server (port 8000)
Player Client (port 8002) ─────┘
```

**❌ Old (removed):**
```
Developer Client → Developer Server (port 8001) ──┐
                                                   ├──→ Database
Player Client → Lobby Server (port 8002) ─────────┘
```

---

## Troubleshooting

**If port 8000 or 8002 is busy:**
```bash
./stop_servers.sh
lsof -i :8000 -i :8002
kill -9 <PID>
./start_servers.sh
```

**If database is locked:**
```bash
./stop_servers.sh
rm server/database/gamestore.db*
./start_servers.sh
```

**If clients can't connect:**
```bash
# Check Lobby Server is running
lsof -i :8002

# Check Database Server is running (localhost only)
lsof -i :8000
```

---

## Success Indicators

✅ **2 servers running** (not 3!)
✅ **Port 8000:** Database Server (127.0.0.1 only)
✅ **Port 8002:** Lobby Server (0.0.0.0)
✅ **NO Port 8001** (Developer Server removed)
✅ Both clients connect to **same port** (8002)
✅ Server logs show: `[Lobby] → [DB]` flow
