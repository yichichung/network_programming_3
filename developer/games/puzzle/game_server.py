#!/usr/bin/env python3
"""
2-Player Competitive Tetris - Game Server
Real Tetris with piece generation and game state management
"""

import socket
import sys
import json
import threading
import random
import time

# Tetris pieces (standard shapes)
PIECES = {
    'I': [[1,1,1,1]],
    'O': [[1,1],[1,1]],
    'T': [[0,1,0],[1,1,1]],
    'S': [[0,1,1],[1,1,0]],
    'Z': [[1,1,0],[0,1,1]],
    'J': [[1,0,0],[1,1,1]],
    'L': [[0,0,1],[1,1,1]]
}

class TetrisServer:
    """Server for 2-Player Competitive Tetris"""

    def __init__(self, port):
        self.port = port
        self.players = []
        self.max_players = 2
        self.seed = int(time.time())
        self.lock = threading.Lock()
        self.game_over = False
        self.winner = None
        self.current_turn = 0
        self.max_turns = 50  # 50 turns per player

    def start(self):
        """Start the game server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('0.0.0.0', self.port))
        server_socket.listen(self.max_players)

        print(f"[Server] Tetris Server on port {self.port}")

        # Wait for players
        while len(self.players) < self.max_players:
            client_socket, addr = server_socket.accept()
            player_id = len(self.players)
            self.players.append({
                'id': player_id,
                'socket': client_socket,
                'addr': addr,
                'alive': True,
                'lines': 0
            })
            print(f"[Server] Player {player_id} connected")

            # Send welcome with game info
            welcome = json.dumps({
                'type': 'WELCOME',
                'player_id': player_id,
                'seed': self.seed,
                'opponent_count': self.max_players - 1
            })
            self.send_message(client_socket, welcome)

        print(f"[Server] All players connected. Starting game...")

        # Send game start
        self.broadcast({
            'type': 'GAME_START',
            'message': 'Game starting! Take turns to play Tetris!',
            'total_players': len(self.players),
            'max_turns': self.max_turns
        })
        print(f"[Server] Game starting with {len(self.players)} players!")

        time.sleep(2)

        # Start turn-based game loop
        self.game_loop()

        print(f"[Server] Game finished!")
        time.sleep(2)
        
        # Cleanup
        for player in self.players:
            try:
                player['socket'].close()
            except:
                pass
        server_socket.close()

    def game_loop(self):
        """Main turn-based game loop"""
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

                # Receive move/action from current player (with timeout)
                current_player['socket'].settimeout(30)
                data = self.receive_message(current_player['socket'])

                if data:
                    move_data = json.loads(data)
                    msg_type = move_data.get('type')

                    if msg_type == 'UPDATE':
                        # Player sent game state update
                        current_player['lines'] = move_data.get('lines', 0)
                    elif msg_type == 'GAME_OVER':
                        # Player topped out during their turn
                        current_player['alive'] = False
                        print(f"[Server] Player {current_player_id} topped out")

                    # Broadcast updated game state after the move
                    self.broadcast_game_state(current_player_id)

            except socket.timeout:
                print(f"[Server] Player {current_player_id} timeout")
            except Exception as e:
                print(f"[Server] Error processing turn: {e}")

            time.sleep(0.5)  # Small delay between turns

        # Game over
        self.end_game()

    def broadcast_game_state(self, current_player_id):
        """Send current game state to all players"""
        # Send personalized state to each player
        for player in self.players:
            state = {
                'type': 'GAME_STATE',
                'current_player_id': current_player_id,
                'is_my_turn': player['id'] == current_player_id,
                'turn_number': self.current_turn + 1,
                'scores': {f"Player {p['id']}": p['lines'] for p in self.players}
            }
            self.send_message(player['socket'], json.dumps(state))

    def end_game(self):
        """End game and announce winner"""
        self.game_over = True

        # Find winner (most lines cleared)
        alive_players = [p for p in self.players if p['alive']]
        if alive_players:
            winner = max(alive_players, key=lambda p: p['lines'])
        else:
            # All topped out, highest lines wins
            winner = max(self.players, key=lambda p: p['lines'])

        self.winner = winner

        results = {
            'type': 'GAME_OVER',
            'winner_id': winner['id'],
            'final_scores': {f"Player {p['id']}": p['lines'] for p in self.players},
            'message': f"Player {winner['id']} wins with {winner['lines']} lines!"
        }

        self.broadcast(results)
        print(f"[Server] Game Over! Winner: Player {winner['id']} ({winner['lines']} lines)")

        time.sleep(3)

    def broadcast(self, message_dict):
        """Send to all players"""
        msg = json.dumps(message_dict)
        for player in self.players:
            try:
                self.send_message(player['socket'], msg)
            except:
                pass

    def send_message(self, sock, message):
        """Send length-prefixed message"""
        import struct
        data = message.encode('utf-8')
        length = struct.pack('!I', len(data))
        sock.sendall(length + data)

    def receive_message(self, sock):
        """Receive length-prefixed message"""
        import struct
        length_data = self.recv_exact(sock, 4)
        if not length_data:
            return None
        length = struct.unpack('!I', length_data)[0]
        data = self.recv_exact(sock, length)
        return data.decode('utf-8') if data else None

    def recv_exact(self, sock, num_bytes):
        """Receive exactly num_bytes"""
        data = b''
        while len(data) < num_bytes:
            chunk = sock.recv(num_bytes - len(data))
            if not chunk:
                return None
            data += chunk
        return data


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 game_server.py <port>")
        sys.exit(1)

    port = int(sys.argv[1])
    server = TetrisServer(port)
    
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n[Server] Interrupted")
    except Exception as e:
        print(f"[Server] Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
