#!/usr/bin/env python3
# 貓咪咪咪u
"""
2-Player Competitive Tetris - Game Client with Pygame
Real Tetris with visual interface
"""

import socket
import sys
import json
import threading
import random
import pygame

# Tetris constants
BOARD_WIDTH = 10
BOARD_HEIGHT = 20
BLOCK_SIZE = 30

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (128, 128, 128)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 100, 255)
CYAN = (0, 255, 255)
YELLOW = (255, 255, 0)
MAGENTA = (255, 0, 255)
ORANGE = (255, 165, 0)

# Tetris pieces
PIECES = {
    'I': {'shape': [[1,1,1,1]], 'color': CYAN},
    'O': {'shape': [[1,1],[1,1]], 'color': YELLOW},
    'T': {'shape': [[0,1,0],[1,1,1]], 'color': MAGENTA},
    'S': {'shape': [[0,1,1],[1,1,0]], 'color': GREEN},
    'Z': {'shape': [[1,1,0],[0,1,1]], 'color': RED},
    'J': {'shape': [[1,0,0],[1,1,1]], 'color': BLUE},
    'L': {'shape': [[0,0,1],[1,1,1]], 'color': ORANGE}
}

class TetrisGame:
    """Tetris game logic"""
    
    def __init__(self, seed):
        self.board = [[0 for _ in range(BOARD_WIDTH)] for _ in range(BOARD_HEIGHT)]
        self.score = 0
        self.lines_cleared = 0
        self.game_over = False
        
        random.seed(seed)
        self.piece_sequence = list(PIECES.keys()) * 100
        random.shuffle(self.piece_sequence)
        self.piece_index = 0
        
        self.current_piece = None
        self.current_x = 0
        self.current_y = 0
        self.current_rotation = 0
        self.spawn_piece()

    def spawn_piece(self):
        """Spawn a new piece"""
        piece_type = self.piece_sequence[self.piece_index]
        self.piece_index += 1
        self.current_piece = PIECES[piece_type]
        self.current_rotation = 0
        self.current_x = BOARD_WIDTH // 2 - len(self.current_piece['shape'][0]) // 2
        self.current_y = 0
        
        # Check if can spawn (game over if not)
        if self.check_collision(self.current_x, self.current_y):
            self.game_over = True

    def get_rotated_shape(self):
        """Get current piece shape with rotation"""
        shape = self.current_piece['shape']
        for _ in range(self.current_rotation):
            shape = [[shape[j][i] for j in range(len(shape)-1, -1, -1)] 
                     for i in range(len(shape[0]))]
        return shape

    def check_collision(self, x, y, shape=None):
        """Check if piece collides with board"""
        if shape is None:
            shape = self.get_rotated_shape()
        
        for row_idx, row in enumerate(shape):
            for col_idx, cell in enumerate(row):
                if cell:
                    board_x = x + col_idx
                    board_y = y + row_idx
                    if (board_x < 0 or board_x >= BOARD_WIDTH or 
                        board_y >= BOARD_HEIGHT or
                        (board_y >= 0 and self.board[board_y][board_x])):
                        return True
        return False

    def lock_piece(self):
        """Lock current piece to board"""
        shape = self.get_rotated_shape()
        color = self.current_piece['color']
        
        for row_idx, row in enumerate(shape):
            for col_idx, cell in enumerate(row):
                if cell:
                    board_y = self.current_y + row_idx
                    board_x = self.current_x + col_idx
                    if board_y >= 0:
                        self.board[board_y][board_x] = color
        
        self.clear_lines()
        self.spawn_piece()

    def clear_lines(self):
        """Clear completed lines"""
        lines_to_clear = []
        for y in range(BOARD_HEIGHT):
            if all(self.board[y]):
                lines_to_clear.append(y)
        
        for y in lines_to_clear:
            del self.board[y]
            self.board.insert(0, [0 for _ in range(BOARD_WIDTH)])
        
        self.lines_cleared += len(lines_to_clear)
        self.score += len(lines_to_clear) * 100

    def move(self, dx, dy):
        """Try to move piece"""
        new_x = self.current_x + dx
        new_y = self.current_y + dy
        if not self.check_collision(new_x, new_y):
            self.current_x = new_x
            self.current_y = new_y
            return True
        return False

    def rotate(self):
        """Try to rotate piece"""
        old_rotation = self.current_rotation
        self.current_rotation = (self.current_rotation + 1) % 4
        
        # Try rotation, if collision try wall kicks
        shape = self.get_rotated_shape()
        if self.check_collision(self.current_x, self.current_y, shape):
            # Try wall kicks
            for dx in [0, -1, 1, -2, 2]:
                if not self.check_collision(self.current_x + dx, self.current_y, shape):
                    self.current_x += dx
                    return
            # Couldn't rotate
            self.current_rotation = old_rotation

    def drop(self):
        """Drop piece down"""
        if not self.move(0, 1):
            self.lock_piece()


class TetrisClient:
    """Client with pygame interface"""

    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.socket = None
        self.player_id = None
        self.game = None
        self.running = True
        self.opponent_lines = 0
        self.winner_id = None

        # Turn-based game state
        self.my_turn = False
        self.current_player_id = None
        self.turn_number = 0
        self.total_turns = 0
        self.scores = {}

        pygame.init()
        self.screen = pygame.display.set_mode((BOARD_WIDTH * BLOCK_SIZE + 200, BOARD_HEIGHT * BLOCK_SIZE))
        pygame.display.set_caption("Tetris Battle")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 24)

        self.drop_time = 0
        self.drop_speed = 500  # ms
        self.game_started = False
        self.turn_active = False
        self.move_lock = threading.Lock()

    def connect(self):
        """Connect to server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            self.socket.settimeout(0.01)

            # Get welcome
            data = self.receive_message()
            if data:
                welcome = json.loads(data)
                self.player_id = welcome['player_id']
                seed = welcome['seed']
                self.game = TetrisGame(seed + self.player_id)  # Different sequence per player
                print(f"Connected as Player {self.player_id}")

            # Start receiver thread
            receiver = threading.Thread(target=self.receive_loop)
            receiver.daemon = True
            receiver.start()

            return True
        except Exception as e:
            print(f"Connection failed: {e}")
            return False

    def receive_loop(self):
        """Receive messages from server"""
        while self.running:
            try:
                data = self.receive_message()
                if not data:
                    continue

                msg = json.loads(data)
                msg_type = msg.get('type')

                if msg_type == 'GAME_START':
                    total_players = msg.get('total_players', 2)
                    max_turns = msg.get('max_turns', 50)
                    self.total_turns = total_players * max_turns
                    self.game_started = True
                    print(f"[Client] Game starting with {total_players} players")

                elif msg_type == 'GAME_STATE':
                    self.parse_game_state(msg)

                elif msg_type == 'GAME_OVER':
                    self.winner_id = msg.get('winner_id')
                    self.scores = msg.get('final_scores', {})
                    print(f"[Client] Game Over! Winner: Player {self.winner_id}")

            except Exception as e:
                print(f"[Client] Receive error: {e}")
                continue

    def parse_game_state(self, msg):
        """Parse game state from server - Single Source of Truth"""
        self.current_player_id = msg.get('current_player_id')
        self.turn_number = msg.get('turn_number', self.turn_number)
        self.scores = msg.get('scores', {})

        # Sync turn state directly from server (single source of truth)
        old_turn = self.my_turn
        self.my_turn = msg.get('is_my_turn', False)

        # If it just became our turn, activate gameplay
        if self.my_turn and not old_turn:
            with self.move_lock:
                self.turn_active = True
                self.drop_time = pygame.time.get_ticks()
                print(f"[Client] Your turn! Turn {self.turn_number}")

    def send_update(self):
        """Send game state to server"""
        try:
            update = json.dumps({
                'type': 'UPDATE',
                'lines': self.game.lines_cleared
            })
            self.send_message(update)
        except:
            pass

    def send_game_over(self):
        """Notify server of game over"""
        try:
            msg = json.dumps({'type': 'GAME_OVER'})
            self.send_message(msg)
        except:
            pass

    def draw_board(self):
        """Draw the game board"""
        self.screen.fill(BLACK)
        
        # Draw board
        for y in range(BOARD_HEIGHT):
            for x in range(BOARD_WIDTH):
                color = self.game.board[y][x] if self.game.board[y][x] else GRAY
                pygame.draw.rect(self.screen, color,
                               (x * BLOCK_SIZE, y * BLOCK_SIZE, BLOCK_SIZE-1, BLOCK_SIZE-1))
        
        # Draw current piece
        if not self.game.game_over:
            shape = self.game.get_rotated_shape()
            color = self.game.current_piece['color']
            for row_idx, row in enumerate(shape):
                for col_idx, cell in enumerate(row):
                    if cell:
                        x = (self.game.current_x + col_idx) * BLOCK_SIZE
                        y = (self.game.current_y + row_idx) * BLOCK_SIZE
                        pygame.draw.rect(self.screen, color, (x, y, BLOCK_SIZE-1, BLOCK_SIZE-1))
        
        # Draw info
        info_x = BOARD_WIDTH * BLOCK_SIZE + 10
        info_y = 20

        # Turn info
        if self.game_started and self.winner_id is None:
            turn_text = self.small_font.render(f'Turn: {self.turn_number}/{self.total_turns}', True, WHITE)
            self.screen.blit(turn_text, (info_x, info_y))
            info_y += 30

            if self.my_turn:
                status_text = self.font.render('YOUR TURN!', True, GREEN)
                self.screen.blit(status_text, (info_x, info_y))
                info_y += 35

                # Show controls
                ctrl_text = self.small_font.render('Arrows: Move', True, WHITE)
                self.screen.blit(ctrl_text, (info_x, info_y))
                info_y += 20
                rot_text = self.small_font.render('Space: Rotate', True, WHITE)
                self.screen.blit(rot_text, (info_x, info_y))
                info_y += 20
                drop_text = self.small_font.render('Z: Hard drop', True, WHITE)
                self.screen.blit(drop_text, (info_x, info_y))
                info_y += 20
                end_text = self.small_font.render('Enter: End turn', True, YELLOW)
                self.screen.blit(end_text, (info_x, info_y))
                info_y += 30
            else:
                wait_text = self.small_font.render(f"Player {self.current_player_id}'s turn", True, YELLOW)
                self.screen.blit(wait_text, (info_x, info_y))
                info_y += 35
                waiting_text = self.small_font.render('Waiting...', True, GRAY)
                self.screen.blit(waiting_text, (info_x, info_y))
                info_y += 30

        lines_text = self.font.render(f'Lines: {self.game.lines_cleared}', True, WHITE)
        self.screen.blit(lines_text, (info_x, info_y))
        info_y += 40

        # Show all player scores
        scores_text = self.small_font.render('Scores:', True, WHITE)
        self.screen.blit(scores_text, (info_x, info_y))
        info_y += 25

        for player_name, score in self.scores.items():
            marker = " ←" if player_name == f"Player {self.player_id}" else ""
            score_text = self.small_font.render(f'{player_name}: {score}{marker}', True, CYAN)
            self.screen.blit(score_text, (info_x, info_y))
            info_y += 25
        
        # Show game over
        if self.game.game_over or self.winner_id is not None:
            overlay = pygame.Surface((BOARD_WIDTH * BLOCK_SIZE, BOARD_HEIGHT * BLOCK_SIZE))
            overlay.set_alpha(128)
            overlay.fill(BLACK)
            self.screen.blit(overlay, (0, 0))
            
            if self.winner_id == self.player_id:
                text = self.font.render('YOU WIN!', True, GREEN)
            else:
                text = self.font.render('YOU LOSE', True, RED)
            
            rect = text.get_rect(center=(BOARD_WIDTH * BLOCK_SIZE // 2, BOARD_HEIGHT * BLOCK_SIZE // 2))
            self.screen.blit(text, rect)
            
            esc_text = self.small_font.render('Press ESC to close', True, WHITE)
            esc_rect = esc_text.get_rect(center=(BOARD_WIDTH * BLOCK_SIZE // 2, BOARD_HEIGHT * BLOCK_SIZE // 2 + 50))
            self.screen.blit(esc_text, esc_rect)

    def play(self):
        """Main game loop - turn-based version"""
        # Wait for game to start
        while not self.game_started and self.running:
            # Handle quit events during waiting
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.running = False

            # Draw waiting screen
            self.screen.fill(BLACK)
            wait_text = self.font.render('Waiting for players...', True, WHITE)
            wait_rect = wait_text.get_rect(center=(BOARD_WIDTH * BLOCK_SIZE // 2, BOARD_HEIGHT * BLOCK_SIZE // 2))
            self.screen.blit(wait_text, wait_rect)
            pygame.display.flip()
            self.clock.tick(60)

        if not self.running:
            pygame.quit()
            try:
                self.socket.close()
            except:
                pass
            return

        print("[Client] Game started!")
        last_lines = 0

        while self.running:
            current_time = pygame.time.get_ticks()

            # Handle events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif self.my_turn and self.turn_active and not self.game.game_over and self.winner_id is None:
                        # Only allow input during your turn
                        if event.key == pygame.K_LEFT:
                            self.game.move(-1, 0)
                        elif event.key == pygame.K_RIGHT:
                            self.game.move(1, 0)
                        elif event.key == pygame.K_DOWN:
                            self.game.move(0, 1)
                        elif event.key == pygame.K_UP or event.key == pygame.K_SPACE:
                            self.game.rotate()
                        elif event.key == pygame.K_z:
                            # Hard drop
                            while self.game.move(0, 1):
                                pass
                        elif event.key == pygame.K_RETURN:
                            # End turn manually
                            with self.move_lock:
                                self.end_turn()

            # Auto drop only during your turn
            if self.my_turn and self.turn_active and not self.game.game_over and self.winner_id is None:
                if current_time - self.drop_time > self.drop_speed:
                    self.game.drop()
                    self.drop_time = current_time

                # Send update if lines changed
                if self.game.lines_cleared != last_lines:
                    self.send_update()
                    last_lines = self.game.lines_cleared

                # Check if game over during turn
                if self.game.game_over:
                    self.send_game_over()
                    with self.move_lock:
                        self.turn_active = False
                        self.my_turn = False

            # Draw
            self.draw_board()
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()
        try:
            self.socket.close()
        except:
            pass

    def end_turn(self):
        """End the current turn and send update to server"""
        if self.turn_active:
            self.send_update()
            self.turn_active = False
            self.my_turn = False
            print("[Client] Turn ended")

    def send_message(self, message):
        """Send length-prefixed message"""
        import struct
        data = message.encode('utf-8')
        length = struct.pack('!I', len(data))
        self.socket.sendall(length + data)

    def receive_message(self):
        """Receive length-prefixed message"""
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

    client = TetrisClient(host, port)
    if client.connect():
        client.play()


if __name__ == "__main__":
    main()
