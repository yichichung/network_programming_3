#!/usr/bin/env python3
"""
Color Battle Arena - Game Client with Pygame
3-6 player territory control game
"""

import socket
import sys
import json
import threading
import pygame

# Game constants
GRID_SIZE = 15
CELL_SIZE = 35
INFO_WIDTH = 250
WINDOW_WIDTH = GRID_SIZE * CELL_SIZE + INFO_WIDTH
WINDOW_HEIGHT = GRID_SIZE * CELL_SIZE + 50

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (50, 50, 50)
LIGHT_GRAY = (200, 200, 200)
DARK_GRAY = (30, 30, 30)
YELLOW = (255, 255, 100)

PLAYER_COLORS = [
    (255, 100, 100),  # Red
    (100, 100, 255),  # Blue
    (100, 255, 100),  # Green
    (255, 255, 100),  # Yellow
    (200, 100, 255),  # Purple
    (255, 150, 100)   # Orange
]

COLOR_NAMES = ['Red', 'Blue', 'Green', 'Yellow', 'Purple', 'Orange']

class ColorBattleClient:
    """Client for Color Battle Arena with Pygame GUI"""

    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.socket = None
        self.player_id = None
        self.color_name = None
        self.running = True
        self.my_turn = False

        # Game state
        self.grid = [[0 for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]
        self.player_positions = {}
        self.scores = {}
        self.current_player = None
        self.turn_number = 0
        self.total_turns = 0
        self.game_over = False
        self.winner = None
        self.total_players = 0

        # Pygame
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Color Battle Arena")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 28)
        self.small_font = pygame.font.Font(None, 22)
        self.title_font = pygame.font.Font(None, 36)

        # Input handling
        self.pending_move = None
        self.move_lock = threading.Lock()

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
                    self.color_name = welcome['color_name']
                    print(f"[Client] You are {self.color_name} (Player {self.player_id})")

            return True
        except Exception as e:
            print(f"[Client] Connection failed: {e}")
            self.show_error(f"Connection failed: {e}")
            return False

    def show_error(self, message):
        """Show error message and wait for Enter"""
        self.screen.fill(BLACK)
        error_text = self.font.render("ERROR", True, (255, 100, 100))
        msg_text = self.small_font.render(message, True, WHITE)
        enter_text = self.small_font.render("Press ENTER to exit", True, LIGHT_GRAY)

        self.screen.blit(error_text, (WINDOW_WIDTH // 2 - error_text.get_width() // 2, 200))
        self.screen.blit(msg_text, (WINDOW_WIDTH // 2 - msg_text.get_width() // 2, 250))
        self.screen.blit(enter_text, (WINDOW_WIDTH // 2 - enter_text.get_width() // 2, 350))
        pygame.display.flip()

        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    waiting = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN or event.key == pygame.K_ESCAPE:
                        waiting = False

    def play(self):
        """Main game loop"""
        # Start listener thread
        listener = threading.Thread(target=self.listen_for_updates, daemon=True)
        listener.start()

        # Main pygame loop
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif self.game_over and event.key == pygame.K_RETURN:
                        # Exit on Enter after game over
                        self.running = False
                    elif self.my_turn and not self.game_over:
                        # Handle movement input
                        move = None
                        if event.key == pygame.K_w or event.key == pygame.K_UP:
                            move = 'W'
                        elif event.key == pygame.K_s or event.key == pygame.K_DOWN:
                            move = 'S'
                        elif event.key == pygame.K_a or event.key == pygame.K_LEFT:
                            move = 'A'
                        elif event.key == pygame.K_d or event.key == pygame.K_RIGHT:
                            move = 'D'

                        if move:
                            with self.move_lock:
                                if self.pending_move is None:
                                    self.pending_move = move
                                    self.send_move(move)
                                    self.my_turn = False

            # Draw everything
            self.draw()
            pygame.display.flip()
            self.clock.tick(30)

        # Cleanup
        if self.socket:
            self.socket.close()
        pygame.quit()

    def draw(self):
        """Draw game state"""
        self.screen.fill(DARK_GRAY)

        # Draw grid
        grid_x = 10
        grid_y = 40

        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                cell_x = grid_x + x * CELL_SIZE
                cell_y = grid_y + y * CELL_SIZE

                # Draw cell background
                cell_owner = self.grid[y][x]
                if cell_owner > 0:
                    color = PLAYER_COLORS[cell_owner - 1]
                else:
                    color = GRAY

                pygame.draw.rect(self.screen, color,
                               (cell_x, cell_y, CELL_SIZE - 2, CELL_SIZE - 2))

                # Draw player marker if present
                for pid, (px, py) in self.player_positions.items():
                    if px == x and py == y:
                        pygame.draw.circle(self.screen, WHITE,
                                         (cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2),
                                         CELL_SIZE // 3)
                        pygame.draw.circle(self.screen, PLAYER_COLORS[pid],
                                         (cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2),
                                         CELL_SIZE // 3 - 3)

        # Draw title
        title = self.title_font.render("Color Battle Arena", True, WHITE)
        self.screen.blit(title, (grid_x, 5))

        # Draw info panel
        info_x = grid_x + GRID_SIZE * CELL_SIZE + 20
        info_y = 50

        # Your color
        you_text = self.font.render(f"You: {self.color_name}", True, PLAYER_COLORS[self.player_id] if self.player_id is not None else WHITE)
        self.screen.blit(you_text, (info_x, info_y))
        info_y += 40

        # Turn info
        if not self.game_over:
            turn_text = self.small_font.render(f"Turn {self.turn_number}/{self.total_turns}", True, LIGHT_GRAY)
            self.screen.blit(turn_text, (info_x, info_y))
            info_y += 30

            if self.my_turn:
                status_text = self.font.render("YOUR TURN!", True, (100, 255, 100))
                self.screen.blit(status_text, (info_x, info_y))
                info_y += 30
                control_text = self.small_font.render("WASD to move", True, WHITE)
                self.screen.blit(control_text, (info_x, info_y))
            elif self.current_player:
                status_text = self.small_font.render(f"{self.current_player}'s turn", True, YELLOW)
                self.screen.blit(status_text, (info_x, info_y))
            info_y += 50

        # Scores
        scores_text = self.font.render("Scores:", True, WHITE)
        self.screen.blit(scores_text, (info_x, info_y))
        info_y += 35

        sorted_scores = sorted(self.scores.items(), key=lambda x: -x[1])
        for color_name, score in sorted_scores:
            # Find player id for this color
            pid = COLOR_NAMES.index(color_name) if color_name in COLOR_NAMES else 0
            color = PLAYER_COLORS[pid] if pid < len(PLAYER_COLORS) else WHITE

            marker = " ←" if color_name == self.color_name else ""
            score_text = self.small_font.render(f"{color_name}: {score}{marker}", True, color)
            self.screen.blit(score_text, (info_x, info_y))
            info_y += 25

        # Game over overlay
        if self.game_over:
            overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
            overlay.set_alpha(180)
            overlay.fill(BLACK)
            self.screen.blit(overlay, (0, 0))

            gameover_text = self.title_font.render("GAME OVER", True, (255, 200, 100))
            self.screen.blit(gameover_text, (WINDOW_WIDTH // 2 - gameover_text.get_width() // 2, 200))

            if self.winner:
                winner_text = self.font.render(f"Winner: {self.winner}!", True, (100, 255, 100))
                self.screen.blit(winner_text, (WINDOW_WIDTH // 2 - winner_text.get_width() // 2, 260))

            enter_text = self.small_font.render("Press ENTER to exit", True, WHITE)
            self.screen.blit(enter_text, (WINDOW_WIDTH // 2 - enter_text.get_width() // 2, 350))

    def listen_for_updates(self):
        """Listen for server updates"""
        while self.running:
            try:
                data = self.receive_message()
                if not data:
                    print("\n[Client] Connection lost")
                    self.running = False
                    break

                msg = json.loads(data)
                msg_type = msg.get('type')

                if msg_type == 'GAME_START':
                    self.total_players = msg['total_players']
                    self.total_turns = msg['max_turns'] * self.total_players
                    print(f"[Client] Game starting with {self.total_players} players")

                elif msg_type == 'GAME_STATE':
                    self.parse_game_state(msg)

                elif msg_type == 'GAME_OVER':
                    self.game_over = True
                    self.winner = msg['winner']
                    print(f"[Client] Game Over! Winner: {self.winner}")

            except Exception as e:
                print(f"[Client] Error: {e}")
                break

    def parse_game_state(self, msg):
        """Parse game state from server - Single Source of Truth"""
        self.scores = msg.get('scores', {})
        self.current_player = msg.get('current_player_name', '')
        self.turn_number = msg.get('turn_number', self.turn_number)

        # Sync turn state directly from server packet (single source of truth)
        self.my_turn = msg.get('is_my_turn', False)

        # Update grid from server
        if 'grid' in msg:
            self.grid = msg['grid']

        # Update player positions
        if 'positions' in msg:
            self.player_positions = {int(k): tuple(v) for k, v in msg['positions'].items()}

        # Reset pending move once the server confirms it's no longer your turn
        if not self.my_turn:
            with self.move_lock:
                self.pending_move = None

    def send_move(self, direction):
        """Send move to server"""
        try:
            response = json.dumps({'direction': direction})
            self.send_message(response)
        except Exception as e:
            print(f"[Client] Send error: {e}")

    def send_message(self, message):
        """Send a JSON message"""
        try:
            self.socket.sendall(message.encode('utf-8') + b'\n')
        except Exception as e:
            print(f"[Client] Send error: {e}")

    def receive_message(self):
        """Receive a JSON message"""
        try:
            data = b''
            while True:
                chunk = self.socket.recv(1024)
                if not chunk:
                    return None
                data += chunk
                if b'\n' in data:
                    break
            return data.decode('utf-8').strip()
        except Exception as e:
            return None


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python3 game_client.py <host> <port>")
        sys.exit(1)

    host = sys.argv[1]
    port = int(sys.argv[2])

    client = ColorBattleClient(host, port)
    if client.connect():
        client.play()