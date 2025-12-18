#!/usr/bin/env python3
"""
Number Guessing Battle - Game Server
"""

import socket
import sys
import json
import random

class GuessNumberServer:
    """Server for Number Guessing Battle"""

    def __init__(self, port):
        self.port = port
        self.players = []
        self.max_players = 2
        self.secret_number = random.randint(1, 100)

    def start(self):
        """Start the game server"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind(('0.0.0.0', self.port))
        server_socket.listen(self.max_players)

        print(f"[Server] Number Guessing Server listening on port {self.port}")
        print(f"[Server] Secret number: {self.secret_number}")

        # Wait for all players to connect
        while len(self.players) < self.max_players:
            client_socket, addr = server_socket.accept()
            player_id = len(self.players)
            self.players.append({
                'id': player_id,
                'socket': client_socket,
                'addr': addr,
                'guesses': 0
            })
            print(f"[Server] Player {player_id} connected from {addr}")

            # Send welcome
            welcome_msg = json.dumps({
                'type': 'WELCOME',
                'player_id': player_id,
                'message': 'Guess a number between 1-100!'
            })
            self.send_message(client_socket, welcome_msg)

        print(f"[Server] All players connected. Starting game...")

        # Game loop
        self.game_loop()

        # Cleanup
        for player in self.players:
            player['socket'].close()
        server_socket.close()

    def game_loop(self):
        """Main game logic"""
        # Send game start
        start_msg = json.dumps({'type': 'GAME_START'})
        self.broadcast_message(start_msg)

        winner = None
        while winner is None:
            for player in self.players:
                # Ask for guess
                prompt_msg = json.dumps({'type': 'YOUR_TURN'})
                self.send_message(player['socket'], prompt_msg)

                # Receive guess
                data = self.receive_message(player['socket'])
                if not data:
                    continue

                try:
                    guess_data = json.loads(data)
                    guess = int(guess_data.get('guess', 0))
                    player['guesses'] += 1

                    print(f"[Server] Player {player['id']} guessed {guess}")

                    if guess == self.secret_number:
                        # Winner!
                        winner = player
                        break
                    elif guess < self.secret_number:
                        hint = 'TOO_LOW'
                    else:
                        hint = 'TOO_HIGH'

                    # Send hint
                    hint_msg = json.dumps({'type': 'HINT', 'hint': hint})
                    self.send_message(player['socket'], hint_msg)

                except Exception as e:
                    print(f"[Server] Error processing guess: {e}")

        # Game over
        result_msg = json.dumps({
            'type': 'GAME_OVER',
            'winner': winner['id'],
            'guesses': winner['guesses'],
            'secret_number': self.secret_number
        })
        self.broadcast_message(result_msg)
        print(f"[Server] Game over! Player {winner['id']} won in {winner['guesses']} guesses")

    def broadcast_message(self, message):
        """Send message to all players"""
        for player in self.players:
            try:
                self.send_message(player['socket'], message)
            except Exception as e:
                print(f"[Server] Error sending to player {player['id']}: {e}")

    def send_message(self, sock, message):
        """Send a length-prefixed message"""
        import struct
        data = message.encode('utf-8')
        length = struct.pack('!I', len(data))
        sock.sendall(length + data)

    def receive_message(self, sock):
        """Receive a length-prefixed message"""
        import struct
        length_data = self.recv_exact(sock, 4)
        if not length_data:
            return None
        length = struct.unpack('!I', length_data)[0]
        return self.recv_exact(sock, length).decode('utf-8')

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
    server = GuessNumberServer(port)
    server.start()


if __name__ == "__main__":
    main()
