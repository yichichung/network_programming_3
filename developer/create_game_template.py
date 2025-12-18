#!/usr/bin/env python3
"""
Game Template Generator

Creates a new game project from template with all necessary files.
"""

import os
import sys
import json
import shutil


TEMPLATE_CONFIG = {
    "name": "",
    "version": "1.0.0",
    "developer": "",
    "description": "A new game",
    "game_type": "strategy",
    "min_players": 2,
    "max_players": 2,
    "upload_date": "",
    "features": [],
    "requirements": {}
}

GAME_SERVER_TEMPLATE = '''#!/usr/bin/env python3
"""
{game_name} - Game Server

This server handles the game logic and manages player connections.
"""

import socket
import sys
import threading
import json


class {class_name}Server:
    """Server for {game_name}"""

    def __init__(self, port):
        self.port = port
        self.players = []
        self.max_players = {max_players}

    def start(self):
        """Start the game server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('0.0.0.0', self.port))
        server_socket.listen(self.max_players)

        print(f"[Server] {game_name} Server listening on port {{self.port}}")
        print(f"[Server] Waiting for {{self.max_players}} players...")

        # Wait for all players to connect
        while len(self.players) < self.max_players:
            client_socket, addr = server_socket.accept()
            player_id = len(self.players) + 1
            self.players.append({{
                'id': player_id,
                'socket': client_socket,
                'addr': addr
            }})
            print(f"[Server] Player {{player_id}} connected from {{addr}}")

            # Send player their ID
            client_socket.sendall(f"PLAYER_ID:{{player_id}}\\n".encode())

        print(f"[Server] All players connected. Starting game...")

        # Start game loop
        self.game_loop()

        # Cleanup
        for player in self.players:
            player['socket'].close()

    def game_loop(self):
        """Main game logic - IMPLEMENT YOUR GAME HERE"""
        print("[Server] Game loop started")

        # TODO: Implement your game logic here
        # Example: Turn-based game
        turn = 0
        max_turns = 10

        while turn < max_turns:
            current_player_id = (turn % self.max_players) + 1
            print(f"[Server] Turn {{turn + 1}}: Player {{current_player_id}}'s turn")

            # Broadcast current game state to all players
            state_msg = f"TURN:{{current_player_id}}\\n"
            self.broadcast_message(state_msg)

            # Get move from current player
            current_player = self.players[current_player_id - 1]
            move = self.receive_move(current_player)

            print(f"[Server] Player {{current_player_id}} move: {{move}}")

            # Process move (your game logic here)
            # ...

            turn += 1

        # Game over
        self.broadcast_message("GAME_OVER\\n")
        print("[Server] Game finished!")

    def broadcast_message(self, message):
        """Send message to all players"""
        for player in self.players:
            try:
                player['socket'].sendall(message.encode())
            except Exception as e:
                print(f"[Server] Error sending to player {{player['id']}}: {{e}}")

    def receive_move(self, player):
        """Receive move from a player"""
        try:
            data = player['socket'].recv(1024).decode().strip()
            return data
        except Exception as e:
            print(f"[Server] Error receiving from player {{player['id']}}: {{e}}")
            return ""


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 game_server.py <port>")
        sys.exit(1)

    port = int(sys.argv[1])
    server = {class_name}Server(port)
    server.start()


if __name__ == "__main__":
    main()
'''

GAME_CLIENT_TEMPLATE = '''#!/usr/bin/env python3
"""
{game_name} - Game Client

This client connects to the game server and provides the player interface.
"""

import socket
import sys
import threading


class {class_name}Client:
    """Client for {game_name}"""

    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.socket = None
        self.player_id = None
        self.running = True

    def connect(self):
        """Connect to game server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            print(f"[Client] Connected to {{self.host}}:{{self.port}}")

            # Receive player ID
            data = self.socket.recv(1024).decode().strip()
            if data.startswith("PLAYER_ID:"):
                self.player_id = int(data.split(":")[1])
                print(f"[Client] You are Player {{self.player_id}}")

            return True
        except Exception as e:
            print(f"[Client] Connection failed: {{e}}")
            return False

    def play(self):
        """Main game loop"""
        print(f"[Client] Starting {game_name}...")
        print()

        # Start receiver thread
        receiver_thread = threading.Thread(target=self.receive_messages)
        receiver_thread.daemon = True
        receiver_thread.start()

        # Main game loop
        while self.running:
            try:
                # Wait for server messages in receiver thread
                # When it's your turn, you'll be prompted for input
                pass
            except KeyboardInterrupt:
                print("\\n[Client] Exiting...")
                break

        self.socket.close()

    def receive_messages(self):
        """Receive and process messages from server"""
        while self.running:
            try:
                data = self.socket.recv(1024).decode().strip()
                if not data:
                    break

                # Process different message types
                if data.startswith("TURN:"):
                    turn_player = int(data.split(":")[1])
                    if turn_player == self.player_id:
                        print(f"\\n[Client] It's your turn!")
                        move = input("Enter your move: ")
                        self.socket.sendall(f"{{move}}\\n".encode())
                    else:
                        print(f"[Client] Waiting for Player {{turn_player}}...")

                elif data == "GAME_OVER":
                    print("\\n[Client] Game Over!")
                    self.running = False

                else:
                    print(f"[Client] {{data}}")

            except Exception as e:
                if self.running:
                    print(f"[Client] Error: {{e}}")
                break


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 game_client.py <host> <port>")
        sys.exit(1)

    host = sys.argv[1]
    port = int(sys.argv[2])

    client = {class_name}Client(host, port)
    if client.connect():
        client.play()


if __name__ == "__main__":
    main()
'''

README_TEMPLATE = '''# {game_name}

{description}

## Game Info

- **Type**: {game_type}
- **Players**: {min_players}-{max_players}
- **Version**: {version}
- **Developer**: {developer}

## How to Play

[Add game rules and instructions here]

## Testing Locally

### Start the game server:
```bash
python3 game_server.py 5000
```

### Start game clients (in separate terminals):
```bash
# Player 1
python3 game_client.py localhost 5000

# Player 2
python3 game_client.py localhost 5000
```

## Development

### Files
- `game_config.json` - Game metadata
- `game_server.py` - Server-side game logic
- `game_client.py` - Client-side player interface
- `README.md` - This file

### Next Steps
1. Implement your game logic in `game_server.py`
2. Implement the player interface in `game_client.py`
3. Test locally
4. Upload to the game store via Developer Client
'''


def create_game_template(game_name):
    """Create a new game from template"""

    # Sanitize game name
    game_name = game_name.strip().replace(' ', '_')
    if not game_name:
        print("Error: Game name cannot be empty")
        return False

    # Create directory
    game_dir = os.path.join("games", game_name)

    if os.path.exists(game_dir):
        print(f"Error: Game '{game_name}' already exists at {game_dir}")
        overwrite = input("Overwrite? (y/n): ").strip().lower()
        if overwrite != 'y':
            print("Cancelled.")
            return False
        shutil.rmtree(game_dir)

    os.makedirs(game_dir, exist_ok=True)

    # Get game info
    print(f"\nCreating game: {game_name}")
    print("=" * 50)

    developer = input("Developer name: ").strip() or "Unknown"
    description = input("Description: ").strip() or "A new game"
    game_type = input("Type (strategy/puzzle/action/adventure) [strategy]: ").strip().lower() or "strategy"

    try:
        min_players = int(input("Minimum players [2]: ").strip() or "2")
        max_players = int(input("Maximum players [2]: ").strip() or str(min_players))
    except ValueError:
        min_players = 2
        max_players = 2

    # Get today's date
    from datetime import datetime
    today = datetime.now().strftime("%Y-%m-%d")

    # Create config
    config = TEMPLATE_CONFIG.copy()
    config['name'] = game_name
    config['developer'] = developer
    config['description'] = description
    config['game_type'] = game_type
    config['min_players'] = min_players
    config['max_players'] = max_players
    config['upload_date'] = today
    config['features'] = [
        "Multiplayer gameplay",
        "Real-time interaction"
    ]
    config['requirements'] = {
        "python": "3.8+",
        "platform": "Cross-platform (Windows/Linux/macOS)"
    }

    # Save config
    with open(os.path.join(game_dir, 'game_config.json'), 'w') as f:
        json.dump(config, f, indent=2)

    # Create class name (CamelCase)
    class_name = ''.join(word.capitalize() for word in game_name.split('_'))

    # Create game_server.py
    with open(os.path.join(game_dir, 'game_server.py'), 'w') as f:
        f.write(GAME_SERVER_TEMPLATE.format(
            game_name=game_name,
            class_name=class_name,
            max_players=max_players
        ))

    # Create game_client.py
    with open(os.path.join(game_dir, 'game_client.py'), 'w') as f:
        f.write(GAME_CLIENT_TEMPLATE.format(
            game_name=game_name,
            class_name=class_name
        ))

    # Create README.md
    with open(os.path.join(game_dir, 'README.md'), 'w') as f:
        f.write(README_TEMPLATE.format(
            game_name=game_name,
            description=description,
            game_type=game_type,
            min_players=min_players,
            max_players=max_players,
            version=config['version'],
            developer=developer
        ))

    # Make scripts executable
    os.chmod(os.path.join(game_dir, 'game_server.py'), 0o755)
    os.chmod(os.path.join(game_dir, 'game_client.py'), 0o755)

    print()
    print("=" * 50)
    print(f"✓ Game template created at: {game_dir}")
    print("=" * 50)
    print()
    print("Next steps:")
    print(f"  1. cd {game_dir}")
    print("  2. Edit game_server.py - implement your game logic")
    print("  3. Edit game_client.py - implement player interface")
    print("  4. Test locally (see README.md)")
    print("  5. Upload via Developer Client")
    print()

    return True


def main():
    if len(sys.argv) < 2:
        print("Game Template Generator")
        print("=" * 50)
        print()
        game_name = input("Enter game name: ").strip()
    else:
        game_name = sys.argv[1]

    if not game_name:
        print("Error: Game name required")
        print("Usage: python3 create_game_template.py <game_name>")
        sys.exit(1)

    create_game_template(game_name)


if __name__ == "__main__":
    main()
