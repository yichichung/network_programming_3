#!/usr/bin/env python3
"""
Color Battle Arena - Game Server
Supports 3-6 players competing for territory control
"""

import socket
import sys
import json
import threading
import time
import random

class ColorBattleServer:
    """Server for Color Battle Arena - 3-6 player game"""

    def __init__(self, port, min_players=3, max_players=6):
        self.port = port
        self.min_players = min_players
        self.max_players = max_players
        self.players = []
        self.lock = threading.Lock()
        self.game_over = False
        self.current_turn = 0
        self.max_turns = 30  # 30 turns per player

        # Game grid (15x15)
        self.grid_size = 15
        self.grid = [[0 for _ in range(self.grid_size)] for _ in range(self.grid_size)]

        # Player colors and starting positions
        self.colors = ['🔴', '🔵', '🟢', '🟡', '🟣', '🟠']
        self.color_names = ['Red', 'Blue', 'Green', 'Yellow', 'Purple', 'Orange']

    def start(self):
        """Start the game server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('0.0.0.0', self.port))
        server_socket.listen(self.max_players)

        print(f"[Server] Color Battle Arena on port {self.port}")
        print(f"[Server] Waiting for {self.min_players}-{self.max_players} players...")

        # Wait for minimum players
        server_socket.settimeout(60)  # 60 second timeout for first player

        try:
            while len(self.players) < self.max_players:
                try:
                    client_socket, addr = server_socket.accept()
                    player_id = len(self.players)

                    # Assign starting position (spread out on grid)
                    start_x, start_y = self.get_starting_position(player_id)

                    player_data = {
                        'id': player_id,
                        'socket': client_socket,
                        'addr': addr,
                        'color': self.colors[player_id],
                        'color_name': self.color_names[player_id],
                        'x': start_x,
                        'y': start_y,
                        'score': 0,
                        'alive': True
                    }
                    self.players.append(player_data)

                    # Claim starting position
                    self.grid[start_y][start_x] = player_id + 1

                    print(f"[Server] Player {player_id} ({self.color_names[player_id]}) connected from {addr}")

                    # Send welcome
                    welcome = json.dumps({
                        'type': 'WELCOME',
                        'player_id': player_id,
                        'color': self.colors[player_id],
                        'color_name': self.color_names[player_id],
                        'position': [start_x, start_y],
                        'grid_size': self.grid_size,
                        'waiting_for': f"{self.min_players - len(self.players)} more player(s)" if len(self.players) < self.min_players else "game starting soon..."
                    })
                    self.send_message(client_socket, welcome)

                    # Start game if we have enough players after a short wait
                    if len(self.players) >= self.min_players:
                        server_socket.settimeout(5)  # Wait 5 more seconds for additional players

                except socket.timeout:
                    if len(self.players) >= self.min_players:
                        print(f"[Server] Starting game with {len(self.players)} players")
                        break
                    else:
                        print(f"[Server] Timeout waiting for players. Need at least {self.min_players}")
                        self.cleanup()
                        return

        except Exception as e:
            print(f"[Server] Error during player connection: {e}")
            self.cleanup()
            return

        if len(self.players) < self.min_players:
            print(f"[Server] Not enough players. Game cancelled.")
            self.cleanup()
            return

        print(f"[Server] Game starting with {len(self.players)} players!")

        # Send game start
        self.broadcast({
            'type': 'GAME_START',
            'message': f'Color Battle Arena! {len(self.players)} players ready!',
            'total_players': len(self.players),
            'max_turns': self.max_turns
        })

        time.sleep(2)

        # Start game loop
        self.game_loop()

        # Cleanup
        self.cleanup()
        server_socket.close()

    def get_starting_position(self, player_id):
        """Get starting position for player (spread around the grid)"""
        positions = [
            (2, 2),           # Top-left
            (12, 2),          # Top-right
            (7, 7),           # Center
            (2, 12),          # Bottom-left
            (12, 12),         # Bottom-right
            (7, 2)            # Top-center
        ]
        if player_id < len(positions):
            return positions[player_id]
        return (random.randint(1, self.grid_size-2), random.randint(1, self.grid_size-2))

    def game_loop(self):
        """Main game loop - turn-based"""
        total_turns = self.max_turns * len(self.players)

        for turn in range(total_turns):
            if self.game_over:
                break

            # Determine whose turn it is
            current_player_id = turn % len(self.players)
            current_player = self.players[current_player_id]

            if not current_player['alive']:
                continue

            self.current_turn = turn

            # Broadcast current game state to ALL players (includes turn info)
            try:
                self.broadcast_game_state(current_player_id)

                # Receive move from current player (with timeout)
                current_player['socket'].settimeout(15)
                data = self.receive_message(current_player['socket'])

                if data:
                    move_data = json.loads(data)
                    self.process_move(current_player, move_data)

                    # Broadcast updated game state after the move
                    self.broadcast_game_state(current_player_id)

            except socket.timeout:
                print(f"[Server] Player {current_player_id} timeout")
            except Exception as e:
                print(f"[Server] Error processing move: {e}")

            time.sleep(0.3)  # Small delay between turns

        # Game over
        self.end_game()

    def process_move(self, player, move_data):
        """Process player move"""
        direction = move_data.get('direction', '')

        old_x, old_y = player['x'], player['y']
        new_x, new_y = old_x, old_y

        # Calculate new position
        if direction == 'W':
            new_y = max(0, old_y - 1)
        elif direction == 'S':
            new_y = min(self.grid_size - 1, old_y + 1)
        elif direction == 'A':
            new_x = max(0, old_x - 1)
        elif direction == 'D':
            new_x = min(self.grid_size - 1, old_x + 1)

        # Update position
        player['x'] = new_x
        player['y'] = new_y

        # Claim territory
        self.grid[new_y][new_x] = player['id'] + 1

        # Update scores
        self.calculate_scores()

    def calculate_scores(self):
        """Calculate each player's territory score"""
        for player in self.players:
            score = 0
            for row in self.grid:
                for cell in row:
                    if cell == player['id'] + 1:
                        score += 1
            player['score'] = score

    def broadcast_game_state(self, current_player_id):
        """Send current game state to all players"""
        # Calculate scores
        self.calculate_scores()

        # Build grid representation
        grid_str = self.build_grid_string()

        # Build scores
        scores = {p['color_name']: p['score'] for p in self.players}

        # Build player positions
        positions = {p['id']: [p['x'], p['y']] for p in self.players}

        # Send personalized state to each player
        for player in self.players:
            state = {
                'type': 'GAME_STATE',
                'grid': self.grid,  # Send actual grid data
                'grid_str': grid_str,  # Also send ASCII for terminal display
                'positions': positions,  # Player positions
                'scores': scores,
                'current_player_name': self.players[current_player_id]['color_name'],
                'current_player_id': current_player_id,
                'is_my_turn': player['id'] == current_player_id,  # Single source of truth
                'turn_number': self.current_turn + 1
            }
            self.send_message(player['socket'], json.dumps(state))

    def build_grid_string(self):
        """Build ASCII grid representation"""
        lines = []

        # Top border
        lines.append('┌' + '─' * (self.grid_size * 2) + '┐')

        # Grid rows
        for y, row in enumerate(self.grid):
            line = '│'
            for x, cell in enumerate(row):
                if cell == 0:
                    line += '  '
                else:
                    # Find player at this position
                    is_player_here = False
                    for p in self.players:
                        if p['x'] == x and p['y'] == y:
                            line += '●' + self.colors[p['id']][-1]
                            is_player_here = True
                            break
                    if not is_player_here:
                        line += '█' + self.colors[cell - 1][-1] if cell > 0 else '  '
            line += '│'
            lines.append(line)

        # Bottom border
        lines.append('└' + '─' * (self.grid_size * 2) + '┘')

        return '\n'.join(lines)

    def end_game(self):
        """End game and announce winner"""
        self.game_over = True
        self.calculate_scores()

        # Find winner
        winner = max(self.players, key=lambda p: p['score'])

        results = {
            'type': 'GAME_OVER',
            'winner': winner['color_name'],
            'final_scores': {p['color_name']: p['score'] for p in self.players},
            'message': f"{winner['color_name']} wins with {winner['score']} territory!"
        }

        self.broadcast(results)
        print(f"[Server] Game Over! Winner: {winner['color_name']} ({winner['score']} points)")

        time.sleep(5)

    def broadcast(self, data):
        """Send message to all players"""
        message = json.dumps(data)
        for player in self.players:
            try:
                self.send_message(player['socket'], message)
            except:
                pass

    def send_message(self, sock, message):
        """Send a JSON message"""
        try:
            sock.sendall(message.encode('utf-8') + b'\n')
        except Exception as e:
            print(f"[Server] Send error: {e}")

    def receive_message(self, sock):
        """Receive a JSON message"""
        try:
            data = b''
            while True:
                chunk = sock.recv(1024)
                if not chunk:
                    return None
                data += chunk
                if b'\n' in data:
                    break
            return data.decode('utf-8').strip()
        except Exception as e:
            return None

    def cleanup(self):
        """Clean up connections"""
        for player in self.players:
            try:
                player['socket'].close()
            except:
                pass

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: python3 game_server.py <port>")
        sys.exit(1)

    port = int(sys.argv[1])
    server = ColorBattleServer(port)
    server.start()