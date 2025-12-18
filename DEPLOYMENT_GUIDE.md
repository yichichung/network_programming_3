# Deployment Guide for NYCU Servers

## Available NYCU Servers

```
linux1.cs.nycu.edu.tw  →  140.113.17.11
linux2.cs.nycu.edu.tw  →  140.113.17.12
linux3.cs.nycu.edu.tw  →  140.113.17.13
linux4.cs.nycu.edu.tw  →  140.113.17.14
```

---

## Server Deployment (on NYCU Linux)

### 1. Upload Code to Server

```bash
# On your local machine
cd /Users/ninachung/Desktop
tar -czf hw3.tar.gz hw3/

# Upload to NYCU server (example: linux1)
scp hw3.tar.gz your_student_id@linux1.cs.nycu.edu.tw:~/

# SSH to the server
ssh your_student_id@linux1.cs.nycu.edu.tw

# Extract
cd ~
tar -xzf hw3.tar.gz
cd hw3
```

### 2. Start Servers on NYCU Linux

```bash
# Make sure you're in the hw3 directory
cd ~/hw3

# Start the servers
./start_servers.sh
```

**What this does:**
- Starts **Data Server** on `127.0.0.1:8000` (localhost only, secure)
- Starts **Lobby Server** on `0.0.0.0:8002` (accepts connections from anywhere)

### 3. Verify Servers are Running

```bash
# Check if servers are listening
lsof -i :8000  # Should show data_server.py
lsof -i :8002  # Should show lobby_server.py

# Or use netstat
netstat -tuln | grep 8000
netstat -tuln | grep 8002
```

### 4. Keep Servers Running (Optional)

If you want servers to keep running after you log out:

```bash
# Use nohup
nohup ./start_servers.sh > server.log 2>&1 &

# Or use screen/tmux
screen -S gamestore
./start_servers.sh
# Press Ctrl+A, then D to detach
```

---

## Client Usage (from Any Machine)

### Developer Client

```bash
# Connect to your NYCU server
# Replace 140.113.17.11 with your actual server IP

cd developer
python3 developer_client.py --host 140.113.17.11 --port 8002
```

### Lobby Client (Players)

```bash
# Connect to your NYCU server
cd player
python3 lobby_client.py --host 140.113.17.11 --port 8002
```

---

## Testing Multi-Machine Setup

### Example: Server on linux1, Clients on linux2 and linux3

**On linux1 (Server):**
```bash
ssh student@linux1.cs.nycu.edu.tw
cd ~/hw3
./start_servers.sh
```

**On linux2 (Developer):**
```bash
ssh student@linux2.cs.nycu.edu.tw
# Copy the hw3 code or just the client code
cd ~/hw3/developer
python3 developer_client.py --host 140.113.17.11 --port 8002
```

**On linux3 (Player 1):**
```bash
ssh student@linux3.cs.nycu.edu.tw
cd ~/hw3/player
python3 lobby_client.py --host 140.113.17.11 --port 8002
```

**On linux4 (Player 2):**
```bash
ssh student@linux4.cs.nycu.edu.tw
cd ~/hw3/player
python3 lobby_client.py --host 140.113.17.11 --port 8002
```

---

## Network Configuration Summary

### Current Setup (Already Correct!)

| Component | Binding | Port | Accessible From |
|-----------|---------|------|-----------------|
| Data Server | `127.0.0.1` | 8000 | Same machine only |
| Lobby Server | `0.0.0.0` | 8002 | Any machine |
| Game Servers | `0.0.0.0` | Dynamic | Any machine |

**Why this is secure:**
- Database Server (`127.0.0.1:8000`) only accepts local connections
- Only Lobby Server can access the database
- Clients cannot directly access the database (prevents SQL injection, race conditions)

---

## Troubleshooting

### Port Already in Use
```bash
# Find and kill existing processes
lsof -ti:8000 | xargs kill -9
lsof -ti:8002 | xargs kill -9

# Or use the stop script
./stop_servers.sh
```

### Firewall Issues
```bash
# Check if ports are open
nc -zv 140.113.17.11 8002

# If connection fails, check firewall (may need admin rights)
sudo iptables -L -n | grep 8002
```

### Connection Timeout
- Verify the server IP is correct
- Make sure server is running: `ps aux | grep python3`
- Check if firewall is blocking: `telnet 140.113.17.11 8002`

---

## Quick Reference Commands

```bash
# Start servers
./start_servers.sh

# Stop servers
./stop_servers.sh

# Clean test data
python3 cleanup_test_data.py

# Developer client (local)
python3 developer/developer_client.py

# Developer client (remote server)
python3 developer/developer_client.py --host 140.113.17.11 --port 8002

# Lobby client (local)
python3 player/lobby_client.py

# Lobby client (remote server)
python3 player/lobby_client.py --host 140.113.17.11 --port 8002
```

---

## For TA Demo

### Setup Before Demo

1. **Deploy server to NYCU Linux** (e.g., linux1)
2. **Clean all test data:**
   ```bash
   python3 cleanup_test_data.py
   ```
3. **Start servers:**
   ```bash
   ./start_servers.sh
   ```
4. **Note your server IP** (e.g., `140.113.17.11`)

### During Demo

Give TA the following information:
- **Server IP:** `140.113.17.11` (example)
- **Port:** `8002`
- **Connection command:**
  ```bash
  # For developer
  python3 developer_client.py --host 140.113.17.11 --port 8002

  # For players
  python3 lobby_client.py --host 140.113.17.11 --port 8002
  ```

The TA can then:
1. Clone your GitHub repo
2. Run clients on their own machine
3. Connect to your NYCU server
4. Test all functionality
