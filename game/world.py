import random
import random
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING

import pygame

from . import config
from .blocks import Block, BlockType

if TYPE_CHECKING:
    from .player import Player

_SOLID_CACHE: List[pygame.Rect] = []
_SOLID_CACHE_DIRTY: bool = True


def mark_solid_cache_dirty() -> None:
    global _SOLID_CACHE_DIRTY
    _SOLID_CACHE_DIRTY = True


def _rebuild_solid_cache(tiles: List[List[Dict[str, Optional[Block]]]]) -> None:
    global _SOLID_CACHE, _SOLID_CACHE_DIRTY
    solids: List[pygame.Rect] = []
    for row_index, row in enumerate(tiles):
        for col_index, cell in enumerate(row):
            block = cell.get("foreground")
            if block is not None and block.is_solid:
                rect = pygame.Rect(
                    col_index * config.TILE_SIZE,
                    row_index * config.TILE_SIZE,
                    config.TILE_SIZE,
                    config.TILE_SIZE,
                )
                solids.append(rect)
    _SOLID_CACHE = solids
    _SOLID_CACHE_DIRTY = False


def generate_height_map(
    base_height: int = config.SKY_ROWS,
    variation: int = 4,
) -> List[int]:
    """Produce une carte de hauteur douce pour le terrain."""
    min_ground = max(1, base_height - variation)
    max_ground = min(config.WORLD_HEIGHT - config.SOIL_ROWS - config.STONE_ROWS - config.BEDROCK_ROWS, base_height + variation)
    height = base_height
    heights: List[int] = []

    for _ in range(config.WORLD_WIDTH):
        target = base_height + random.randint(-variation, variation)
        blended = 0.6 * height + 0.4 * target
        step = random.choice([-1, 0, 0, 1])
        height = blended + step
        height = max(min_ground, min(max_ground, int(round(height))))
        heights.append(height)

    for _ in range(2):
        smoothed = heights[:]
        for i in range(1, config.WORLD_WIDTH - 1):
            smoothed[i] = int(round((heights[i - 1] + heights[i] + heights[i + 1]) / 3))
        heights = [max(min_ground, min(max_ground, h)) for h in smoothed]

    return heights


def build_world(
    block_types: Dict[str, BlockType],
    height_map: Optional[List[int]] = None,
) -> List[List[Dict[str, Optional[Block]]]]:
    if height_map is None or len(height_map) == 0:
        ground_levels = [config.SKY_ROWS] * config.WORLD_WIDTH
    else:
        ground_levels = list(height_map[: config.WORLD_WIDTH])
        if len(ground_levels) < config.WORLD_WIDTH:
            ground_levels.extend([ground_levels[-1]] * (config.WORLD_WIDTH - len(ground_levels)))

    min_ground = max(1, config.SKY_ROWS - 3)
    max_ground = min(config.WORLD_HEIGHT - config.SOIL_ROWS - config.STONE_ROWS - config.BEDROCK_ROWS, config.SKY_ROWS + 6)
    ground_levels = [
        max(min_ground, min(max_ground, int(level)))
        for level in ground_levels
    ]

    tiles: List[List[Dict[str, Optional[Block]]]] = []
    for row in range(config.WORLD_HEIGHT):
        tile_row: List[Dict[str, Optional[Block]]] = []
        for col in range(config.WORLD_WIDTH):
            block_instance: Optional[Block] = None
            ground_row = ground_levels[col]
            if row >= ground_row:
                depth = row - ground_row
                if depth == 0:
                    block_instance = Block(block_types["grass"])
                elif depth < config.SOIL_ROWS:
                    block_instance = Block(block_types["dirt"])
                elif depth < config.SOIL_ROWS + config.STONE_ROWS:
                    block_instance = Block(block_types["stone"])
                elif depth < config.SOIL_ROWS + config.STONE_ROWS + config.BEDROCK_ROWS:
                    block_instance = Block(block_types["bedrock"])
                else:
                    block_instance = Block(block_types["bedrock"])
            tile_row.append({
                "background": None,
                "foreground": block_instance
            })
        tiles.append(tile_row)

    mark_solid_cache_dirty()
    return tiles


def compute_solid_rects(tiles: List[List[Dict[str, Optional[Block]]]]) -> List[pygame.Rect]:
    if _SOLID_CACHE_DIRTY:
        _rebuild_solid_cache(tiles)
    return _SOLID_CACHE


def tile_coords_from_world(world_pos: pygame.Vector2) -> Tuple[int, int]:
    return int(world_pos.x // config.TILE_SIZE), int(world_pos.y // config.TILE_SIZE)


def in_world_bounds(tile_x: int, tile_y: int) -> bool:
    return 0 <= tile_x < config.WORLD_WIDTH and 0 <= tile_y < config.WORLD_HEIGHT


def block_center(tile_x: int, tile_y: int) -> pygame.Vector2:
    return pygame.Vector2(
        tile_x * config.TILE_SIZE + config.TILE_SIZE / 2,
        tile_y * config.TILE_SIZE + config.TILE_SIZE / 2,
    )


def get_block(tiles: List[List[Dict[str, Optional[Block]]]], tile_x: int, tile_y: int, layer: str = "foreground") -> Optional[Block]:
    if not in_world_bounds(tile_x, tile_y):
        return None
    cell = tiles[tile_y][tile_x]
    return cell.get(layer)


def remove_block(tiles: List[List[Dict[str, Optional[Block]]]], tile_x: int, tile_y: int, layer: str = "foreground") -> Optional[Block]:
    if not in_world_bounds(tile_x, tile_y):
        return None
    cell = tiles[tile_y][tile_x]
    block = cell.get(layer)
    if block:
        cell[layer] = None
        if layer == "foreground" and block.is_solid:
            mark_solid_cache_dirty()
    return block


def clear_current_break_target(player: "Player", tiles: List[List[Dict[str, Optional[Block]]]]) -> None:
    if player.break_target:
        tile_x, tile_y = player.break_target
        # Reinitialiser les degats sur les blocs des deux layers
        for layer in ("foreground", "background"):
            current_block = get_block(tiles, tile_x, tile_y, layer)
            if current_block:
                current_block.reset_damage()
    player.reset_breaking()
