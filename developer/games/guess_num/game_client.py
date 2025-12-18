#!/usr/bin/env python3
# blablabla
"""
Number Guessing Battle - Game Client
"""

import socket
import sys
import json

class GuessNumberClient:
    """Client for Number Guessing Battle"""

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
            print(f"[Client] Connected to {self.host}:{self.port}")

            # Receive welcome
            data = self.receive_message()
            if data:
                welcome = json.loads(data)
                if welcome['type'] == 'WELCOME':
                    self.player_id = welcome['player_id']
                    print(f"[Client] You are Player {self.player_id}")
                    print(f"[Client] {welcome['message']}")

            return True
        except Exception as e:
            print(f"[Client] Connection failed: {e}")
            return False

    def play(self):
        """Main game loop"""
        print(f"[Client] Starting Number Guessing Battle...")
        print()

        while self.running:
            try:
                data = self.receive_message()
                if not data:
                    break

                msg = json.loads(data)
                msg_type = msg.get('type')

                if msg_type == 'GAME_START':
                    print("[Client] ===== GAME STARTING =====")
                    print()

                elif msg_type == 'YOUR_TURN':
                    guess = input("[Client] Enter your guess (1-100): ")
                    try:
                        guess_num = int(guess)
                        guess_msg = json.dumps({'type': 'GUESS', 'guess': guess_num})
                        self.send_message(guess_msg)
                    except ValueError:
                        print("[Client] Invalid input!")

                elif msg_type == 'HINT':
                    hint = msg['hint']
                    if hint == 'TOO_LOW':
                        print("[Client] 📉 Too low! Try higher.")
                    elif hint == 'TOO_HIGH':
                        print("[Client] 📈 Too high! Try lower.")

                elif msg_type == 'GAME_OVER':
                    winner = msg['winner']
                    guesses = msg['guesses']
                    secret = msg['secret_number']
                    print("\n[Client] ===== GAME OVER =====")
                    print(f"[Client] Secret number was: {secret}")
                    if winner == self.player_id:
                        print(f"[Client] 🎉 You WON in {guesses} guesses!")
                    else:
                        print(f"[Client] You lost. Player {winner} won in {guesses} guesses.")
                    self.running = False

            except KeyboardInterrupt:
                print("\n[Client] Exiting...")
                break
            except Exception as e:
                print(f"[Client] Error: {e}")
                break

        self.socket.close()

    def send_message(self, message):
        """Send a length-prefixed message"""
        import struct
        data = message.encode('utf-8')
        length = struct.pack('!I', len(data))
        self.socket.sendall(length + data)

    def receive_message(self):
        """Receive a length-prefixed message"""
        import struct
        length_data = self.recv_exact(4)
        if not length_data:
            return None
        length = struct.unpack('!I', length_data)[0]
        data = self.recv_exact(length)
        return data.decode('utf-8') if data else None

    def recv_exact(self, num_bytes):
        """Receive exactly num_bytes"""
        data = b''
        while len(data) < num_bytes:
            chunk = self.socket.recv(num_bytes - len(data))
            if not chunk:
                return None
            data += chunk
        return data


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 game_client.py <host> <port>")
        sys.exit(1)

    host = sys.argv[1]
    port = int(sys.argv[2])

    client = GuessNumberClient(host, port)
    if client.connect():
        client.play()


if __name__ == "__main__":
    main()
