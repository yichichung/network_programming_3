# Testing Auto-Launch Game Feature

## What's New

When a room becomes full (all players joined), the system now:
1. **Automatically starts the game server** on a random port (9000-9999)
2. **Auto-launches the game client** for the last player who joined
3. **Updates room status** to "playing"

## How to Test

### Prerequisites
1. Make sure servers are running:
   ```bash
   # Data server should be running on port 8000
   # Lobby server should be running on port 8002
   ps aux | grep -E "(data_server|lobby_server)"
   ```

2. Have TWO players ready (two terminal windows or two users)

### Test Steps

#### Player 1 (Host):
1. Start lobby client:
   ```bash
   cd player
   python3 lobby_client.py
   ```

2. Login or register

3. **Download the game first!**
   - Go to "Browse Game Store"
   - Select a game (e.g., "2-Player Competitive Tetris")
   - Choose "Download/Update Game"
   - Wait for download to complete

4. Create a room:
   - Go to "Game Rooms" → "Create New Room"
   - Select the game you downloaded
   - Note the **Room ID** (e.g., "Room ID: 5")

5. **Wait for Player 2 to join**

#### Player 2 (Joiner):
1. Start lobby client in a NEW terminal:
   ```bash
   cd player
   python3 lobby_client.py
   ```

2. Login or register (use a different username!)

3. **Download the same game** that Player 1 chose

4. Join the room:
   - Go to "Game Rooms" → "Join Room"
   - Enter the Room ID that Player 1 shared
   - Press Enter

5. **🎮 The game should automatically launch!**

## What Should Happen

When Player 2 joins and the room becomes full:

1. **On the Server**:
   ```
   [Lobby] Player2 joined room 5
   [Lobby] Game server started for room 5 on port 9234
   ```

2. **On Player 2's Screen**:
   ```
   ✓ Joined room successfully!
      Game: 2-Player Competitive Tetris
      Players: Player1, Player2

   🎮 Room is full! Starting game...
      Connecting to game server on port 9234...

   🚀 Launching 2-Player Competitive Tetris...
   ==================================================
   [Game client output here...]
   ==================================================
   ```

3. **Game plays through to completion**

4. **After game ends**, player returns to lobby menu

## Important Notes

### For the Host (Player 1):
- Currently, the host needs to **rejoin the room** after Player 2 joins to trigger the game launch
- This is a known limitation - a future update could add push notifications

### Game Requirements:
- Both players MUST download the game before playing
- Games must be in `downloads/<username>/<game_name>/`
- Game client must accept: `python3 game_client.py <host> <port>`

### Supported Games:
- **2-Player Competitive Tetris** (puzzle) - Python client
- **Number Guessing Battle** (guess_num) - C++ client (if compiled)

## Troubleshooting

### "Game not downloaded!"
- Go to Browse Game Store → Download the game first

### "No game client found"
- Check if `game_client.py` exists in the downloaded game folder
- Path: `downloads/<username>/<game_name>/game_client.py`

### Game server fails to start
- Check server logs: `cat /tmp/lobby_server.log`
- Ensure game files exist at the path in database

### Host doesn't see the game launch
- Host needs to rejoin the room after it fills up
- Or wait for push notifications feature (future update)

## Technical Details

### Auto-Start Flow:
1. Player 2 joins room → `handle_join_room()`
2. Check if room is full → `room.is_full()`
3. Start game server → `room.start_game_server()`
4. Return `game_started=True` + `game_server_port` to Player 2
5. Player 2 client auto-launches → `launch_game_client()`

### Files Modified:
- `server/lobby_server.py`: Room class with game server management
- `player/lobby_client.py`: Auto-launch game client logic
