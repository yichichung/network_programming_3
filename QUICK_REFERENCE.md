# Quick Reference Card

## NYCU Server IPs
```
linux1.cs.nycu.edu.tw  =  140.113.17.11
linux2.cs.nycu.edu.tw  =  140.113.17.12
linux3.cs.nycu.edu.tw  =  140.113.17.13
linux4.cs.nycu.edu.tw  =  140.113.17.14
```

---

## Upload to NYCU Server
```bash
# From your Mac
cd /Users/ninachung/Desktop
tar -czf hw3.tar.gz hw3/
scp hw3.tar.gz your_id@linux1.cs.nycu.edu.tw:~/

# On NYCU server
ssh your_id@linux1.cs.nycu.edu.tw
tar -xzf hw3.tar.gz
cd hw3
```

---

## Start/Stop Servers (on NYCU Linux)
```bash
# Start
./start_servers.sh

# Stop
./stop_servers.sh

# Check status
ps aux | grep python3 | grep server
lsof -i :8002
```

---

## Connect Clients

### From Your Mac (to NYCU Server)
```bash
# Developer
cd /Users/ninachung/Desktop/hw3/developer
python3 developer_client.py --host 140.113.17.11 --port 8002

# Player
cd /Users/ninachung/Desktop/hw3/player
python3 lobby_client.py --host 140.113.17.11 --port 8002
```

### From Another NYCU Machine
```bash
# On linux2 (connecting to server on linux1)
python3 developer_client.py --host 140.113.17.11 --port 8002
python3 lobby_client.py --host 140.113.17.11 --port 8002
```

---

## Clean Test Data
```bash
python3 cleanup_test_data.py
```

---

## Troubleshooting

### Port Already in Use
```bash
lsof -ti:8000 | xargs kill -9
lsof -ti:8002 | xargs kill -9
./stop_servers.sh
```

### Check Server is Running
```bash
# On the server machine
ps aux | grep "python3.*server.py" | grep -v grep
lsof -i :8002

# From client machine
nc -zv 140.113.17.11 8002
telnet 140.113.17.11 8002
```

### Connection Refused
1. Verify server is running: `ps aux | grep python3`
2. Check correct IP: `hostname -I` (on server)
3. Test port: `nc -zv 140.113.17.11 8002`
4. Check firewall: May be blocking connections

---

## Architecture Summary

```
┌─────────────────────────────────────────────┐
│          NYCU Linux Server (linux1)         │
│                                             │
│  ┌──────────────────────────────────────┐  │
│  │ Data Server                          │  │
│  │ 127.0.0.1:8000 (localhost only)     │  │
│  └──────────────────────────────────────┘  │
│                    ↑                        │
│  ┌──────────────────────────────────────┐  │
│  │ Lobby Server                         │  │
│  │ 0.0.0.0:8002 (accepts all)          │  │
│  └──────────────────────────────────────┘  │
│                    ↑                        │
└────────────────────┼────────────────────────┘
                     │
         ┌───────────┴──────────┐
         │                      │
    ┌────┴─────┐          ┌────┴─────┐
    │ Mac/PC   │          │ linux2   │
    │ Clients  │          │ Clients  │
    └──────────┘          └──────────┘
```

**Key Points:**
- ✅ Lobby Server listens on `0.0.0.0:8002` → accepts external connections
- ✅ Data Server listens on `127.0.0.1:8000` → localhost only (secure)
- ✅ Clients use `--host` flag to specify server IP
- ✅ Game servers bind to `0.0.0.0` → players can connect from anywhere

---

## For Demo Day

### Before Demo
1. ✅ Upload code to NYCU server
2. ✅ Start servers: `./start_servers.sh`
3. ✅ Clean data: `python3 cleanup_test_data.py`
4. ✅ Note your server IP

### Tell TA
```
Server: 140.113.17.11 (linux1)
Port: 8002

Connect:
  python3 developer_client.py --host 140.113.17.11 --port 8002
  python3 lobby_client.py --host 140.113.17.11 --port 8002
```

### During Demo
- TA clones your GitHub
- TA runs clients on their machine
- TA connects to your server
- Everything works! 🎉
