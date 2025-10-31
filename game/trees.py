from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from . import config
from .blocks import Block, BlockType
from .world import in_world_bounds, get_block


@dataclass(frozen=True)
class TreePrefab:
    blocks: Sequence[Tuple[int, int, str]]


TREE_PREFABS: List[TreePrefab] = [
    TreePrefab(
        blocks=(
            (0, 0, "wood"),
            (0, -1, "wood"),
            (0, -2, "wood"),
            (-1, -3, "leaf"),
            (0, -3, "leaf"),
            (1, -3, "leaf"),
            (-1, -2, "leaf"),
            (0, -2, "leaf"),
            (1, -2, "leaf"),
            (0, -4, "leaf"),
        )
    ),
    TreePrefab(
        blocks=(
            (0, 0, "wood"),
            (0, -1, "wood"),
            (0, -2, "wood"),
            (0, -3, "wood"),
            (-1, -4, "leaf"),
            (0, -4, "leaf"),
            (1, -4, "leaf"),
            (-2, -3, "leaf"),
            (-1, -3, "leaf"),
            (0, -3, "leaf"),
            (1, -3, "leaf"),
            (2, -3, "leaf"),
            (0, -5, "leaf"),
        )
    ),
]


def _find_ground_row(tiles, column: int) -> Optional[int]:
    for row in range(config.WORLD_HEIGHT):
        cell = tiles[row][column]
        if cell.get("foreground") is not None:
            return row
    return None


def _can_place_prefab(
    tiles,
    prefab: TreePrefab,
    base_col: int,
    base_row: int,
    block_types: Dict[str, BlockType],
) -> Optional[List[Tuple[int, int, Block]]]:
    placed: List[Tuple[int, int, Block]] = []
    for dx, dy, block_id in prefab.blocks:
        target_col = base_col + dx
        target_row = base_row + dy
        if not in_world_bounds(target_col, target_row):
            return None
        if get_block(tiles, target_col, target_row, "background") is not None:
            return None
        block_type = block_types.get(block_id)
        if block_type is None:
            return None
        placed.append((target_col, target_row, Block(block_type, layer=config.LAYER_BACKGROUND, solid_override=False)))
    return placed


def place_trees(
    tiles,
    block_types: Dict[str, BlockType],
    density: float = 0.2,
) -> None:
    for col in range(2, config.WORLD_WIDTH - 2):
        if random.random() > density:
            continue
        ground_row = _find_ground_row(tiles, col)
        if ground_row is None:
            continue
        base_row = ground_row - 1
        if base_row <= 0:
            continue
        prefab = random.choice(TREE_PREFABS)
        placements = _can_place_prefab(tiles, prefab, col, base_row, block_types)
        if not placements:
            continue
        for target_col, target_row, block in placements:
            tiles[target_row][target_col]["background"] = block
