import os
import sys

import pygame


# --- Configuration ---
TILE_SIZE = 96
WORLD_WIDTH = 32  # number of tiles horizontally
SKY_ROWS = 8
SOIL_ROWS = 3
STONE_ROWS = 10

WORLD_HEIGHT = SKY_ROWS + SOIL_ROWS + STONE_ROWS
SCREEN_WIDTH = WORLD_WIDTH * TILE_SIZE
SCREEN_HEIGHT = WORLD_HEIGHT * TILE_SIZE
TARGET_FPS = 60


ASSET_DIR = os.path.join(os.path.dirname(__file__), "texture")


def load_texture(name: str) -> pygame.Surface:
    """Load a texture from the texture directory and scale it to TILE_SIZE."""
    path = os.path.join(ASSET_DIR, name)
    surface = pygame.image.load(path).convert_alpha()
    return pygame.transform.smoothscale(surface, (TILE_SIZE, TILE_SIZE))


def build_world():
    """Create the tile map and a list of solid rects for collisions."""
    tiles = []
    solids = []

    texture_map = {
        "grass": load_texture("terre-herbe.png"),
        "dirt": load_texture("terre.png"),
        "stone": load_texture("pierre.png"),
    }

    for row in range(WORLD_HEIGHT):
        tile_row = []
        for col in range(WORLD_WIDTH):
            texture = None
            if row >= SKY_ROWS:
                depth = row - SKY_ROWS
                if depth == 0:
                    texture = texture_map["grass"]
                elif depth < SOIL_ROWS:
                    texture = texture_map["dirt"]
                elif depth < SOIL_ROWS + STONE_ROWS:
                    texture = texture_map["stone"]

            tile_row.append(texture)
            if texture:
                rect = pygame.Rect(col * TILE_SIZE, row * TILE_SIZE, TILE_SIZE, TILE_SIZE)
                solids.append(rect)

        tiles.append(tile_row)

    return tiles, solids


class Player:
    def __init__(self):
        player_image = load_texture("joueur.png")
        self.image = player_image
        self.rect = self.image.get_rect()
        ground_y = SKY_ROWS * TILE_SIZE
        self.rect.midbottom = (SCREEN_WIDTH // 2, ground_y)
        self.velocity = pygame.Vector2(0, 0)
        self.move_speed = 6
        self.jump_speed = -18
        self.gravity = 0.9
        self.on_ground = False

    def handle_input(self):
        keys = pygame.key.get_pressed()
        self.velocity.x = 0

        if keys[pygame.K_LEFT] or keys[pygame.K_q]:
            self.velocity.x = -self.move_speed
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.velocity.x = self.move_speed
        if (keys[pygame.K_UP] or keys[pygame.K_z] or keys[pygame.K_SPACE]) and self.on_ground:
            self.velocity.y = self.jump_speed

    def apply_gravity(self):
        self.velocity.y += self.gravity
        if self.velocity.y > 20:
            self.velocity.y = 20

    def move(self, solids):
        # Horizontal move
        self.rect.x += int(self.velocity.x)
        for solid in solids:
            if self.rect.colliderect(solid):
                if self.velocity.x > 0:
                    self.rect.right = solid.left
                elif self.velocity.x < 0:
                    self.rect.left = solid.right

        # Vertical move
        self.rect.y += int(self.velocity.y)
        self.on_ground = False
        for solid in solids:
            if self.rect.colliderect(solid):
                if self.velocity.y > 0:
                    self.rect.bottom = solid.top
                    self.velocity.y = 0
                    self.on_ground = True
                elif self.velocity.y < 0:
                    self.rect.top = solid.bottom
                    self.velocity.y = 0

        # Keep the player inside the level bounds
        if self.rect.left < 0:
            self.rect.left = 0
        if self.rect.right > SCREEN_WIDTH:
            self.rect.right = SCREEN_WIDTH


def draw_world(surface, tiles):
    for row_index, row in enumerate(tiles):
        for col_index, texture in enumerate(row):
            if texture:
                surface.blit(texture, (col_index * TILE_SIZE, row_index * TILE_SIZE))


def main():
    pygame.init()
    pygame.display.set_caption("Minecraft 2D")
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    clock = pygame.time.Clock()

    tiles, solids = build_world()
    player = Player()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

        player.handle_input()
        player.apply_gravity()
        player.move(solids)

        screen.fill((135, 206, 235))  # simple sky blue background
        draw_world(screen, tiles)
        screen.blit(player.image, player.rect)

        pygame.display.flip()
        clock.tick(TARGET_FPS)


if __name__ == "__main__":
    main()
