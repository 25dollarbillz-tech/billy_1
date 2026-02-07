import json
import math
import os
import sys
from dataclasses import dataclass

import pygame


# ----------------------------
# Config
# ----------------------------
WIDTH = 900
HEIGHT = 600
FPS = 60

PADDLE_W = 120
PADDLE_H = 18
PADDLE_SPEED = 7

BALL_RADIUS = 8
BALL_SPEED_BASE = 5

LIVES_START = 3

COLORS = {
    "bg": (20, 24, 33),
    "panel": (30, 36, 48),
    "text": (235, 240, 245),
    "muted": (155, 165, 175),
    "paddle": (90, 200, 240),
    "ball": (245, 245, 245),
    "target1": (120, 210, 120),
    "target2": (240, 200, 90),
    "target3": (235, 110, 110),
}

LEADERBOARD_FILE = os.path.join(os.path.dirname(__file__), "leaderboard.json")
DEFAULT_NAME = "Player"


# ----------------------------
# Data Structures
# ----------------------------
@dataclass
class Target:
    rect: pygame.Rect
    hp: int


class Paddle:
    def __init__(self):
        self.rect = pygame.Rect(
            (WIDTH - PADDLE_W) // 2, HEIGHT - 50, PADDLE_W, PADDLE_H
        )

    def move(self, dx: int):
        self.rect.x += dx
        self.rect.x = max(0, min(WIDTH - self.rect.width, self.rect.x))

    def draw(self, screen):
        pygame.draw.rect(screen, COLORS["paddle"], self.rect, border_radius=6)


class Ball:
    def __init__(self):
        self.reset()

    def reset(self, speed_scale=1.0):
        self.x = WIDTH // 2
        self.y = HEIGHT // 2
        angle = math.radians(-60)
        self.speed = BALL_SPEED_BASE * speed_scale
        self.vx = self.speed * math.cos(angle)
        self.vy = self.speed * math.sin(angle)

    def update(self):
        self.x += self.vx
        self.y += self.vy

    def bounce_x(self):
        self.vx = -self.vx

    def bounce_y(self):
        self.vy = -self.vy

    def rect(self):
        return pygame.Rect(
            int(self.x - BALL_RADIUS),
            int(self.y - BALL_RADIUS),
            BALL_RADIUS * 2,
            BALL_RADIUS * 2,
        )

    def draw(self, screen):
        pygame.draw.circle(screen, COLORS["ball"], (int(self.x), int(self.y)), BALL_RADIUS)


# ----------------------------
# Level Definitions
# ----------------------------
def build_levels():
    # Each level: list of rows with hp values
    levels = [
        # Level 1
        {
            "speed": 1.0,
            "rows": [
                [1, 1, 1, 1, 1, 1],
                [0, 0, 1, 1, 0, 0],
            ],
        },
        # Level 2
        {
            "speed": 1.1,
            "rows": [
                [1, 2, 1, 2, 1, 2],
                [0, 2, 2, 2, 2, 0],
            ],
        },
        # Level 3
        {
            "speed": 1.2,
            "rows": [
                [2, 2, 2, 2, 2, 2],
                [1, 1, 1, 1, 1, 1],
                [0, 0, 3, 3, 0, 0],
            ],
        },
        # Level 4
        {
            "speed": 1.3,
            "rows": [
                [3, 2, 3, 2, 3, 2],
                [2, 3, 2, 3, 2, 3],
                [1, 1, 1, 1, 1, 1],
            ],
        },
        # Level 5
        {
            "speed": 1.45,
            "rows": [
                [3, 3, 3, 3, 3, 3],
                [2, 2, 2, 2, 2, 2],
                [1, 1, 1, 1, 1, 1],
                [0, 1, 2, 2, 1, 0],
            ],
        },
    ]
    return levels


def build_targets(level_data):
    rows = level_data["rows"]
    targets = []
    padding = 10
    cols = len(rows[0])
    total_w = WIDTH - padding * 2
    target_w = total_w // cols - 4
    target_h = 28
    start_y = 80

    for r, row in enumerate(rows):
        for c, hp in enumerate(row):
            if hp <= 0:
                continue
            x = padding + c * (target_w + 4)
            y = start_y + r * (target_h + 8)
            rect = pygame.Rect(x, y, target_w, target_h)
            targets.append(Target(rect=rect, hp=hp))
    return targets


# ----------------------------
# Leaderboard
# ----------------------------
def load_leaderboard():
    if not os.path.exists(LEADERBOARD_FILE):
        return {}
    try:
        with open(LEADERBOARD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_leaderboard(data):
    with open(LEADERBOARD_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def add_leaderboard_entry(data, level_num, name, clear_time, score):
    level_key = str(level_num)
    entry = {
        "name": name,
        "time": clear_time,
        "score": score,
    }
    data.setdefault(level_key, [])
    data[level_key].append(entry)
    data[level_key].sort(key=lambda x: (-x["score"], x["time"]))
    data[level_key] = data[level_key][:10]


# ----------------------------
# Scoring
# ----------------------------
TARGET_SCORE = {1: 10, 2: 25, 3: 50}
COMBO_BONUS = {5: 50, 10: 150, 20: 300}


# ----------------------------
# Game
# ----------------------------
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Paddle Ball")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 22)
        self.big_font = pygame.font.SysFont("arial", 36, bold=True)

        self.levels = build_levels()
        self.state = "MENU"
        self.menu_index = 0
        self.level_select = 1

        self.reset_run()

    def reset_run(self):
        self.level = 1
        self.lives = LIVES_START
        self.score = 0
        self.combo_hits = 0
        self.level_start_ticks = pygame.time.get_ticks()
        self.paddle = Paddle()
        self.ball = Ball()
        self.targets = build_targets(self.levels[self.level - 1])

    def reset_level(self):
        self.combo_hits = 0
        self.level_start_ticks = pygame.time.get_ticks()
        self.paddle = Paddle()
        speed = self.levels[self.level - 1]["speed"]
        self.ball.reset(speed_scale=speed)
        self.targets = build_targets(self.levels[self.level - 1])

    def level_clear_time(self):
        elapsed_ms = pygame.time.get_ticks() - self.level_start_ticks
        return max(1, elapsed_ms // 1000)

    def handle_menu_input(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.menu_index = (self.menu_index - 1) % 3
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.menu_index = (self.menu_index + 1) % 3
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.menu_index == 0:
                    self.reset_run()
                    self.state = "PLAY"
                elif self.menu_index == 1:
                    self.state = "LEADERBOARD"
                elif self.menu_index == 2:
                    pygame.quit()
                    sys.exit()

    def handle_leaderboard_input(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.level_select = max(1, self.level_select - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.level_select = min(len(self.levels), self.level_select + 1)
            elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self.state = "MENU"

    def handle_prompt_input(self, event):
        if event.type == pygame.KEYDOWN:
            if self.state == "LEVEL_CLEARED":
                if self.level < len(self.levels):
                    self.level += 1
                    self.reset_level()
                    self.state = "PLAY"
                else:
                    self.state = "MENU"
            elif self.state == "GAME_OVER":
                self.state = "MENU"

    def update_play(self):
        keys = pygame.key.get_pressed()
        dx = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx -= PADDLE_SPEED
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx += PADDLE_SPEED
        self.paddle.move(dx)

        self.ball.update()

        # Wall collisions
        if self.ball.x - BALL_RADIUS <= 0 or self.ball.x + BALL_RADIUS >= WIDTH:
            self.ball.bounce_x()
        if self.ball.y - BALL_RADIUS <= 0:
            self.ball.bounce_y()

        # Paddle collision
        if self.ball.rect().colliderect(self.paddle.rect) and self.ball.vy > 0:
            hit_pos = (self.ball.x - self.paddle.rect.x) / self.paddle.rect.width
            angle = math.radians(150 * (hit_pos - 0.5))
            speed = self.ball.speed
            self.ball.vx = speed * math.sin(angle)
            self.ball.vy = -abs(speed * math.cos(angle))

        # Target collisions
        ball_rect = self.ball.rect()
        for target in self.targets:
            if ball_rect.colliderect(target.rect):
                target.hp -= 1
                if target.hp <= 0:
                    self.score += TARGET_SCORE.get(max(1, min(3, target.hp + 1)), 10)
                    self.combo_hits += 1
                    if self.combo_hits in COMBO_BONUS:
                        self.score += COMBO_BONUS[self.combo_hits]
                    self.targets.remove(target)
                self.ball.bounce_y()
                break

        # Ball lost
        if self.ball.y - BALL_RADIUS > HEIGHT:
            self.lives -= 1
            self.combo_hits = 0
            if self.lives <= 0:
                self.state = "GAME_OVER"
            else:
                pygame.time.delay(500)
                speed = self.levels[self.level - 1]["speed"]
                self.ball.reset(speed_scale=speed)

        # Level clear
        if not self.targets:
            clear_time = self.level_clear_time()
            lb = load_leaderboard()
            add_leaderboard_entry(lb, self.level, DEFAULT_NAME, clear_time, self.score)
            save_leaderboard(lb)
            self.state = "LEVEL_CLEARED"

    def draw_text(self, text, x, y, color=None, center=False, big=False):
        font = self.big_font if big else self.font
        color = color or COLORS["text"]
        surface = font.render(text, True, color)
        rect = surface.get_rect()
        if center:
            rect.center = (x, y)
        else:
            rect.topleft = (x, y)
        self.screen.blit(surface, rect)

    def draw_hud(self):
        pygame.draw.rect(self.screen, COLORS["panel"], (0, 0, WIDTH, 40))
        self.draw_text(f"Score: {self.score}", 14, 8)
        self.draw_text(f"Lives: {self.lives}", 160, 8)
        self.draw_text(f"Level: {self.level}", 280, 8)
        self.draw_text(f"Combo: {self.combo_hits}", 390, 8, COLORS["muted"])

    def draw_targets(self):
        for t in self.targets:
            if t.hp == 1:
                color = COLORS["target1"]
            elif t.hp == 2:
                color = COLORS["target2"]
            else:
                color = COLORS["target3"]
            pygame.draw.rect(self.screen, color, t.rect, border_radius=4)

    def draw_menu(self):
        self.screen.fill(COLORS["bg"])
        self.draw_text("Paddle Ball", WIDTH // 2, 120, center=True, big=True)
        options = ["Start Game", "Leaderboard", "Exit"]
        for i, label in enumerate(options):
            color = COLORS["text"] if i == self.menu_index else COLORS["muted"]
            self.draw_text(label, WIDTH // 2, 220 + i * 40, color=color, center=True)
        self.draw_text("Use Arrow Keys / WASD, Enter to Select", WIDTH // 2, 420, COLORS["muted"], center=True)

    def draw_leaderboard(self):
        self.screen.fill(COLORS["bg"])
        self.draw_text("Leaderboard", WIDTH // 2, 70, center=True, big=True)
        self.draw_text(f"Level {self.level_select}", WIDTH // 2, 120, center=True)
        lb = load_leaderboard()
        entries = lb.get(str(self.level_select), [])
        y = 170
        if not entries:
            self.draw_text("No records yet", WIDTH // 2, y, COLORS["muted"], center=True)
        else:
            for idx, e in enumerate(entries, start=1):
                mm = e["time"] // 60
                ss = e["time"] % 60
                line = f"{idx:>2}. {e['name']:<8}  {mm:02d}:{ss:02d}  Score {e['score']}"
                self.draw_text(line, WIDTH // 2, y, center=True)
                y += 26
        self.draw_text("Left/Right to change level, Esc to return", WIDTH // 2, HEIGHT - 40, COLORS["muted"], center=True)

    def draw_level_cleared(self):
        self.screen.fill(COLORS["bg"])
        self.draw_text("Level Cleared!", WIDTH // 2, HEIGHT // 2 - 40, center=True, big=True)
        self.draw_text("Press any key to continue", WIDTH // 2, HEIGHT // 2 + 20, COLORS["muted"], center=True)

    def draw_game_over(self):
        self.screen.fill(COLORS["bg"])
        self.draw_text("Game Over", WIDTH // 2, HEIGHT // 2 - 40, center=True, big=True)
        self.draw_text("Press any key to return to menu", WIDTH // 2, HEIGHT // 2 + 20, COLORS["muted"], center=True)

    def draw_play(self):
        self.screen.fill(COLORS["bg"])
        self.draw_hud()
        self.draw_targets()
        self.paddle.draw(self.screen)
        self.ball.draw(self.screen)

    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                if self.state == "MENU":
                    self.handle_menu_input(event)
                elif self.state == "LEADERBOARD":
                    self.handle_leaderboard_input(event)
                elif self.state in ("LEVEL_CLEARED", "GAME_OVER"):
                    self.handle_prompt_input(event)

            if self.state == "PLAY":
                self.update_play()
                self.draw_play()
            elif self.state == "MENU":
                self.draw_menu()
            elif self.state == "LEADERBOARD":
                self.draw_leaderboard()
            elif self.state == "LEVEL_CLEARED":
                self.draw_level_cleared()
            elif self.state == "GAME_OVER":
                self.draw_game_over()

            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()


if __name__ == "__main__":
    Game().run()
