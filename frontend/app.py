#!/usr/bin/env python3
"""
Geez Go! — Space Race
Dev by Brian Nyarienya
Improved for responsiveness, stability, and button functionality.
"""

import pygame, sys, threading, requests, random, math, time
from pygame.locals import *

# -----------------------
# Config
# -----------------------
API_URL = "http://127.0.0.1:5000"  # backend
WIDTH, HEIGHT = 1280, 760
FPS = 60

# -----------------------
# Init
# -----------------------
pygame.init()
pygame.mixer.init()
pygame.font.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT), RESIZABLE)
pygame.display.set_caption("Geez Go! 🚀")
clock = pygame.time.Clock()

# -----------------------
# Sounds (safe load)
# -----------------------
class DummySound:
    def play(self, loops=0): pass
    def stop(self): pass
    def set_volume(self, volume): pass

def load_sound(path, volume=1.0):
    try:
        sound = pygame.mixer.Sound(path)
        sound.set_volume(volume)
        return sound
    except Exception as e:
        print(f"Warning: could not load sound {path} — {e}")
        return DummySound()

THRUST_SOUND = load_sound("assets/sounds/thrust.wav", 0.3)
SHOOT_SOUND = load_sound("assets/sounds/shoot.wav", 0.2)
EXPLOSION_SOUND = load_sound("assets/sounds/explosion.wav", 0.4)

def update_sound_volumes():
    vol = 1.0 if settings["sound"] else 0.0
    THRUST_SOUND.set_volume(0.3 * vol)
    SHOOT_SOUND.set_volume(0.2 * vol)
    EXPLOSION_SOUND.set_volume(0.4 * vol)

# -----------------------
# Fonts & Colors
# -----------------------
FONT_BIG = pygame.font.SysFont("Inter", 56)
FONT_MED = pygame.font.SysFont("Inter", 28)
FONT_SMALL = pygame.font.SysFont("Inter", 20)

WHITE = (240, 248, 255)
MID = (30, 40, 60)
ACCENT = (51, 214, 255)
PINK = (255, 125, 180)
GREEN = (100, 220, 120)
YELLOW = (255, 220, 80)
BLACK = (6, 8, 20)
RED = (255, 80, 80)
ORANGE = (255, 160, 60)

# -----------------------
# Game State
# -----------------------
state = "menu"  # menu, playing, gameover
score = 0
level = 1
running = True
sidebar_open = False
settings_menu_active = False
anim_time = 0.0

profile = {"username": "Guest", "balance": 1000, "plan": "Free"}
loading_profile = False
stars = []
nebula_offset = 0.0

# -----------------------
# Setup starfield
# -----------------------
for i in range(160):
    stars.append({"x": random.uniform(0, WIDTH),
                  "y": random.uniform(0, HEIGHT),
                  "z": random.uniform(0.2, 1.0)})

# -----------------------
# Settings & Upgrades
# -----------------------
settings = {
    "difficulty": 1,
    "sound": True,
    "ship_speed_upgrade": 0,
    "projectile_upgrade": 0
}
update_sound_volumes()

# -----------------------
# Buttons
# -----------------------
class AnimatedButton:
    def __init__(self, text, rect_func, base_color=ACCENT, hover_color=GREEN, callback=None):
        self.text = text
        self.rect_func = rect_func  # Function to get current rect
        self.base_color = base_color
        self.hover_color = hover_color
        self.callback = callback
        self.hover = False
        self.scale = 1.0
        self.target_scale = 1.0

    def get_rect(self):
        return pygame.Rect(self.rect_func())

    def draw(self, surf):
        global anim_time
        rect = self.get_rect()
        mx, my = pygame.mouse.get_pos()
        self.hover = rect.collidepoint(mx, my)
        self.target_scale = 1.06 if self.hover else 1.0
        self.scale += (self.target_scale - self.scale) * 0.18
        glow = (1 + 0.08 * math.sin(anim_time * 6)) if self.hover else 1.0
        color = tuple(min(255, int(c * glow)) for c in (self.hover_color if self.hover else self.base_color))
        w, h = rect.size
        sw, sh = int(w * self.scale), int(h * self.scale)
        sx = rect.centerx - sw // 2
        sy = rect.centery - sh // 2
        pygame.draw.rect(surf, BLACK, (sx-4, sy-4, sw+8, sh+8), border_radius=18)
        pygame.draw.rect(surf, color, (sx, sy, sw, sh), border_radius=14)
        label = FONT_MED.render(self.text, True, BLACK)
        lr = label.get_rect(center=rect.center)
        surf.blit(label, lr)

    def handle_event(self, event):
        if event.type == MOUSEBUTTONDOWN and event.button == 1:
            if self.get_rect().collidepoint(event.pos):
                if self.callback:
                    self.callback()

# -----------------------
# Helpers
# -----------------------
def draw_text(surf, text, font, color, x, y, center=True):
    r = font.render(text, True, color)
    surf.blit(r, r.get_rect(center=(x, y)) if center else (x, y))

def resize_ui():
    global WIDTH, HEIGHT
    WIDTH, HEIGHT = screen.get_size()

# -----------------------
# Network (non-blocking)
# -----------------------
def fetch_profile_thread():
    global profile, loading_profile
    loading_profile = True
    try:
        r = requests.get(f"{API_URL}/auth/profile", timeout=3)
        if r.status_code == 200: profile = r.json()
        else: profile = {"username": "Guest", "balance":1000,"plan":"Free"}
    except: profile = {"username":"Offline","balance":1000,"plan":"Offline"}
    loading_profile = False

def simulate_subscription_upgrade():
    global profile
    if profile.get("plan")=="Free" and profile.get("balance", 0) >= 500:
        profile["plan"]="Premium"
        profile["balance"] -= 500
        threading.Thread(target=lambda: requests.post(f"{API_URL}/subscription/update", json={"username":profile.get("username"),"plan":profile.get("plan")}, timeout=2), daemon=True).start()
    elif profile.get("plan")=="Premium":
        profile["plan"]="Free"  # No refund for simplicity

# -----------------------
# Gameplay
# -----------------------
ship_x, ship_y = 140, HEIGHT//2
ship_vx, ship_vy = 100.0, 0.0  # px/sec
projectiles = []
enemies = []
barriers = []
spawn_timer = 0.0  # sec
enemy_speed = 150.0  # px/sec
thrusting = False
shoot_cooldown = 0.0  # sec

def draw_gameplay(surf, dt_ms):
    global ship_x, ship_y, ship_vx, ship_vy, score, projectiles, enemies, barriers, spawn_timer, level, thrusting, shoot_cooldown, state

    dt = dt_ms / 1000.0  # sec
    keys = pygame.key.get_pressed()

    # -------------------
    # Ship movement
    # -------------------
    accel = 300.0 + settings["ship_speed_upgrade"] * 30.0  # px/sec^2
    if keys[K_RIGHT]:
        ship_vx += accel * dt
    ship_vx *= 0.98 ** (dt * FPS)  # Approximate friction
    ship_x += ship_vx * dt
    ship_x = max(20, min(WIDTH - 20, ship_x))

    vert_accel = 200.0 + settings["ship_speed_upgrade"] * 20.0
    if keys[K_UP]:
        ship_vy -= vert_accel * dt
    if keys[K_DOWN]:
        ship_vy += vert_accel * dt
    ship_vy *= 0.98 ** (dt * FPS)
    ship_y += ship_vy * dt
    ship_y = max(20, min(HEIGHT - 20, ship_y))

    if keys[K_UP] or keys[K_DOWN] or keys[K_RIGHT]:
        if not thrusting:
            THRUST_SOUND.play(-1)
            thrusting = True
    else:
        if thrusting:
            THRUST_SOUND.stop()
            thrusting = False

    # -------------------
    # Shooting
    # -------------------
    shoot_cooldown -= dt
    if keys[K_SPACE] and shoot_cooldown <= 0 and len(projectiles) < 5 + settings["projectile_upgrade"]:
        projectiles.append({"x": ship_x + 20, "y": ship_y, "speed": 400.0 + settings["projectile_upgrade"] * 40.0})
        SHOOT_SOUND.play()
        shoot_cooldown = 0.2 - settings["projectile_upgrade"] * 0.01  # Faster fire rate with upgrade

    # -------------------
    # Spawn enemies/barriers
    # -------------------
    spawn_timer += dt
    interval = max(0.5, 1.5 - 0.2 * settings["difficulty"])
    if spawn_timer > interval:
        spawn_timer = 0
        enemies.append({"x": WIDTH + 50, "y": random.randint(50, HEIGHT - 50), "w": 40, "h": 40})
        barriers.append({"x": WIDTH + 100, "y": random.randint(50, HEIGHT - 50), "w": 20, "h": random.randint(40, 100)})

    # -------------------
    # Move projectiles
    # -------------------
    for p in projectiles[:]:
        p["x"] += p["speed"] * dt
        if p["x"] > WIDTH:
            projectiles.remove(p)

    # -------------------
    # Move enemies/barriers
    # -------------------
    curr_enemy_speed = enemy_speed + 20.0 * level
    for e in enemies[:]:
        e["x"] -= curr_enemy_speed * dt
        if e["x"] < -50:
            enemies.remove(e)
    for b in barriers[:]:
        b["x"] -= curr_enemy_speed * dt
        if b["x"] < -50:
            barriers.remove(b)

    # -------------------
    # Collision detection
    # -------------------
    ship_rect = pygame.Rect(ship_x - 20, ship_y - 12, 40, 24)  # Adjusted width for better hitbox
    for e in enemies[:]:
        e_rect = pygame.Rect(e["x"], e["y"], e["w"], e["h"])
        if ship_rect.colliderect(e_rect):
            EXPLOSION_SOUND.play()
            THRUST_SOUND.stop()
            return "gameover"
        for p in projectiles[:]:
            p_rect = pygame.Rect(p["x"], p["y"], 5, 5)
            if p_rect.colliderect(e_rect):
                projectiles.remove(p)
                enemies.remove(e)
                score += 10
                level = 1 + score // 50
                EXPLOSION_SOUND.play()
                break
    for b in barriers[:]:
        b_rect = pygame.Rect(b["x"], b["y"], b["w"], b["h"])
        if ship_rect.colliderect(b_rect):
            EXPLOSION_SOUND.play()
            THRUST_SOUND.stop()
            return "gameover"

    # -------------------
    # Draw everything
    # -------------------
    draw_text(surf, f"Score: {score}  Level: {level}", FONT_SMALL, WHITE, 110, 28, center=False)
    # Ship
    pygame.draw.polygon(surf, ACCENT, [(ship_x, ship_y), (ship_x - 20, ship_y + 12), (ship_x - 20, ship_y - 12)])
    # Projectiles
    for p in projectiles:
        pygame.draw.rect(surf, ORANGE, (p["x"], p["y"], 5, 5))
    # Enemies
    for e in enemies:
        pygame.draw.rect(surf, RED, (e["x"], e["y"], e["w"], e["h"]))
    # Barriers
    for b in barriers:
        pygame.draw.rect(surf, YELLOW, (b["x"], b["y"], b["w"], b["h"]))

    return "playing"

# -----------------------
# Background
# -----------------------
def draw_background(surf, dt_ms):
    global nebula_offset
    dt = dt_ms / 1000.0
    nebula_offset = (nebula_offset + 20.0 * dt) % WIDTH  # 20 px/sec
    for i in range(3):
        radius = int(600 * (0.6 + 0.6 * math.sin(time.time() * (0.2 + i * 0.07))))
        color = (20 + i * 20, 10 + i * 30, 40 + i * 60)
        gfx = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(gfx, (*color, 18), (radius, radius), radius)
        surf.blit(gfx, (int((-nebula_offset * (0.2 + i * 0.1)) % WIDTH) - radius, HEIGHT // 2 - radius), special_flags=pygame.BLEND_RGBA_ADD)
    for s in stars:
        s["x"] -= 36.0 * s["z"] * dt  # Approx 36 px/sec for z=1
        if s["x"] < 0:
            s["x"] = WIDTH
            s["y"] = random.uniform(0, HEIGHT)
            s["z"] = random.uniform(0.2, 1.0)
        size = max(1, int(3 * (1 - s["z"])))
        pygame.draw.circle(surf, WHITE, (int(s["x"]), int(s["y"])), size)

# -----------------------
# UI Panels (Sidebar & Settings)
# -----------------------
def close_sidebar():
    global sidebar_open, settings_menu_active
    sidebar_open = False
    settings_menu_active = False

def get_profile_buttons():
    target_w = 360
    return [
        AnimatedButton("Toggle Subscription", lambda: (20, 560, target_w - 40, 56), (120, 180, 240), ACCENT, simulate_subscription_upgrade),
        AnimatedButton("Go Back", lambda: (20, 640, target_w - 40, 56), PINK, ACCENT, close_sidebar)
    ]

def draw_sidebar(surf):
    target_w = 360
    panel_x = WIDTH - target_w
    panel = pygame.Surface((target_w, HEIGHT), pygame.SRCALPHA)
    pygame.draw.rect(panel, (10, 14, 20, 230), (0, 0, target_w, HEIGHT), border_radius=12)
    draw_text(panel, "Profile", FONT_MED, ACCENT, target_w // 2, 40)
    draw_text(panel, f"User: {profile.get('username', 'Guest')}", FONT_SMALL, WHITE, 20, 100, center=False)
    draw_text(panel, f"Plan: {profile.get('plan', 'Free')}", FONT_SMALL, GREEN if profile.get('plan') == 'Premium' else YELLOW, 20, 130, center=False)
    draw_text(panel, f"Balance: ${profile.get('balance', 0) / 100:.2f}", FONT_SMALL, WHITE, 20, 160, center=False)
    surf.blit(panel, (panel_x, 0))

def get_settings_buttons():
    target_w = 360
    def inc_diff():
        settings["difficulty"] = min(3, settings["difficulty"] + 1)
    def dec_diff():
        settings["difficulty"] = max(1, settings["difficulty"] - 1)
    def upgrade_speed():
        cost = 100
        if profile.get("balance", 0) >= cost:
            settings["ship_speed_upgrade"] += 1
            profile["balance"] -= cost
    def upgrade_proj():
        cost = 100
        if profile.get("balance", 0) >= cost:
            settings["projectile_upgrade"] += 1
            profile["balance"] -= cost
    def toggle_sound():
        settings["sound"] = not settings["sound"]
        update_sound_volumes()
    return [
        AnimatedButton("+", lambda: (200, 90, 40, 36), ACCENT, GREEN, inc_diff),
        AnimatedButton("-", lambda: (250, 90, 40, 36), PINK, ACCENT, dec_diff),
        AnimatedButton("Upgrade", lambda: (200, 140, 90, 36), ACCENT, GREEN, upgrade_speed),
        AnimatedButton("Upgrade", lambda: (200, 190, 90, 36), ACCENT, GREEN, upgrade_proj),
        AnimatedButton("Toggle", lambda: (200, 240, 90, 36), ACCENT, GREEN, toggle_sound),
        AnimatedButton("Go Back", lambda: (20, 600, target_w - 40, 56), PINK, ACCENT, close_sidebar)
    ]

def draw_settings_panel(surf):
    target_w = 360
    panel_x = WIDTH - target_w
    panel = pygame.Surface((target_w, HEIGHT), pygame.SRCALPHA)
    pygame.draw.rect(panel, (15, 20, 35, 230), (0, 0, target_w, HEIGHT), border_radius=12)
    draw_text(panel, "Settings", FONT_MED, ACCENT, target_w // 2, 40)
    draw_text(panel, f"Difficulty: {settings['difficulty']}", FONT_SMALL, WHITE, 20, 100, center=False)
    draw_text(panel, f"Ship Speed: {settings['ship_speed_upgrade']} (Cost: $1.00)", FONT_SMALL, WHITE, 20, 150, center=False)
    draw_text(panel, f"Projectile Power: {settings['projectile_upgrade']} (Cost: $1.00)", FONT_SMALL, WHITE, 20, 200, center=False)
    draw_text(panel, f"Sound: {'ON' if settings['sound'] else 'OFF'}", FONT_SMALL, WHITE, 20, 250, center=False)
    surf.blit(panel, (panel_x, 0))

# -----------------------
# Menu buttons
# -----------------------
def start_game(): 
    global state, score, level, ship_x, ship_y, ship_vx, ship_vy, projectiles, enemies, barriers, spawn_timer, thrusting, shoot_cooldown
    state = "playing"
    score = 0
    level = 1
    ship_x = 140
    ship_y = HEIGHT // 2
    ship_vx = 100.0
    ship_vy = 0.0
    projectiles = []
    enemies = []
    barriers = []
    spawn_timer = 0.0
    thrusting = False
    shoot_cooldown = 0.0

def open_profile():
    global sidebar_open
    if profile.get("username") in ("Guest", "Offline"):
        threading.Thread(target=fetch_profile_thread, daemon=True).start()
    sidebar_open = True

def open_settings():
    global sidebar_open, settings_menu_active
    sidebar_open = True
    settings_menu_active = True

def quit_game():
    global running
    running = False

def get_menu_buttons():
    w, h = 260, 64
    cx = WIDTH // 2
    base_y = HEIGHT // 2 - 60
    return [
        AnimatedButton("Start Race", lambda: (cx - w // 2, base_y, w, h), ACCENT, GREEN, start_game),
        AnimatedButton("Profile", lambda: (cx - w // 2, base_y + 86, w, h), (80, 130, 200), ACCENT, open_profile),
        AnimatedButton("Settings", lambda: (cx - w // 2, base_y + 172, w, h), (200, 140, 50), ACCENT, open_settings),
        AnimatedButton("Quit", lambda: (cx - w // 2, base_y + 258, w, h), (200, 80, 100), (255, 120, 160), quit_game)
    ]

# -----------------------
# Main Loop
# -----------------------
def main_loop():
    global running, anim_time, state, WIDTH, HEIGHT, screen
    last = time.time()
    while running:
        now = time.time()
        dt = now - last
        dt_ms = dt * 1000.0
        last = now
        anim_time += dt

        events = pygame.event.get()
        for event in events:
            if event.type == QUIT:
                running = False
            elif event.type == VIDEORESIZE:
                WIDTH, HEIGHT = event.size
                screen = pygame.display.set_mode((WIDTH, HEIGHT), RESIZABLE)

        # Collect buttons
        buttons = []
        if state == "menu":
            buttons += get_menu_buttons()
        if sidebar_open:
            if settings_menu_active:
                buttons += get_settings_buttons()
            else:
                buttons += get_profile_buttons()

        # Handle button events
        for event in events:
            for b in buttons:
                b.handle_event(event)

        # Handle key events for game states
        for event in events:
            if event.type == KEYDOWN:
                if state == "gameover" and event.key == K_RETURN:
                    state = "menu"
                elif state == "playing" and event.key == K_ESCAPE:
                    state = "menu"
                    THRUST_SOUND.stop()

        # Draw
        screen.fill(BLACK)
        draw_background(screen, dt_ms)

        if state == "menu":
            draw_text(screen, "Geez Go! Space Shift", FONT_BIG, WHITE, WIDTH // 2, 110)
            draw_text(screen, "Dev by Brian Nyarienya", FONT_SMALL, (200, 220, 240), WIDTH // 2, 170)
            for b in buttons:
                b.draw(screen)
        elif state == "playing":
            state = draw_gameplay(screen, dt_ms)
        elif state == "gameover":
            draw_text(screen, "Race Finished!", FONT_BIG, PINK, WIDTH // 2, HEIGHT // 2 - 60)
            draw_text(screen, f"Final Score: {score}", FONT_MED, WHITE, WIDTH // 2, HEIGHT // 2)
            draw_text(screen, "Press ENTER to return to menu", FONT_SMALL, (200, 255, 200), WIDTH // 2, HEIGHT // 2 + 60)

        if sidebar_open:
            if settings_menu_active:
                draw_settings_panel(screen)
            else:
                draw_sidebar(screen)
            sidebar_buttons = buttons[-len(get_settings_buttons()) if settings_menu_active else -len(get_profile_buttons()):]
            for b in sidebar_buttons:
                b.draw(screen)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main_loop()