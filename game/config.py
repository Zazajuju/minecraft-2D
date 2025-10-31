import pygame
from pathlib import Path


# --- Configuration ---
TILE_SIZE = 128
SPRITE_SCALE = 1.0
TILE_DISPLAY_SIZE = int(TILE_SIZE * SPRITE_SCALE)
TILE_DRAW_OFFSET_X = (TILE_DISPLAY_SIZE - TILE_SIZE) / 2
TILE_DRAW_OFFSET_Y = TILE_DISPLAY_SIZE - TILE_SIZE
PLAYER_HEIGHT_BLOCKS = 1.8
PLAYER_DESIRED_HEIGHT = int(TILE_SIZE * PLAYER_HEIGHT_BLOCKS)
PLAYER_COLLISION_WIDTH_RATIO = 0.8

STATE_MENU = "menu"
STATE_PLAYING = "playing"
STATE_INVENTORY = "inventory"
STATE_CONFIRM_NEW_GAME = "confirm_new_game"

LAYER_BACKGROUND = 0
LAYER_FOREGROUND = 1

WORLD_WIDTH = 160  # number of tiles horizontally (5x larger)
SKY_ROWS = 8
SOIL_ROWS = 3
STONE_ROWS = 32
BEDROCK_ROWS = 2

WORLD_HEIGHT = SKY_ROWS + SOIL_ROWS + STONE_ROWS + BEDROCK_ROWS
WORLD_PIXEL_WIDTH = WORLD_WIDTH * TILE_SIZE
WORLD_PIXEL_HEIGHT = WORLD_HEIGHT * TILE_SIZE
SCREEN_WIDTH = min(1280, WORLD_PIXEL_WIDTH)
SCREEN_HEIGHT = min(720, WORLD_PIXEL_HEIGHT)
TARGET_FPS = 60


ASSET_DIR = Path(__file__).resolve().parent.parent / "texture"
DEFAULT_TOOL = "hand"
BLOCK_INTERACTION_RANGE = TILE_SIZE * 3
HOTBAR_SLOT_COUNT = 9
HOTBAR_SLOT_SIZE = 64
INVENTORY_ROWS = 3
INVENTORY_COLS = 9
HOTBAR_PADDING = 8
PLAYER_TOOL_ITEMS = {"hand", "shovel", "pickaxe", "pioche_bois", "pioche_pierre", "hache_bois", "hache_pierre"}
TOOL_ALIASES = {
    "pioche_bois": "pickaxe",
    "pioche_pierre": "pickaxe",
    "hache_bois": "axe",
    "hache_pierre": "axe",
}

DEBUG_LOGS = False
HOTBAR_SLOT_KEYS = {
    pygame.K_1: 0,
    pygame.K_2: 1,
    pygame.K_3: 2,
    pygame.K_4: 3,
    pygame.K_5: 4,
    pygame.K_6: 5,
    pygame.K_7: 6,
    pygame.K_8: 7,
    pygame.K_9: 8,
}

PLACE_MODE_BUTTON_POS = (20, 20)
PLACE_MODE_BUTTON_SIZE = (180, 44)

ITEM_ENTITY_SCALE = 0.3  # Rendered and collision size relative to a tile
