from __future__ import annotations

import random
import time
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

_ACTIVE_SAPLINGS: Dict[Tuple[int, int, str], float] = {}


def register_sapling(row: int, col: int, layer: str, ready_at: float) -> None:
    _ACTIVE_SAPLINGS[(row, col, layer)] = ready_at


def unregister_sapling(row: int, col: int, layer: str) -> None:
    _ACTIVE_SAPLINGS.pop((row, col, layer), None)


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


def grow_tree_at(tiles, block_types: Dict[str, BlockType], base_col: int, base_row: int) -> bool:
    if not in_world_bounds(base_col, base_row):
        return False
    ground_row = base_row + 1
    if in_world_bounds(base_col, ground_row):
        ground_cell = tiles[ground_row][base_col]
        if ground_cell.get("foreground") is None and ground_cell.get("background") is None:
            return False
    prefab = random.choice(TREE_PREFABS)
    placements = _can_place_prefab(tiles, prefab, base_col, base_row, block_types)
    if not placements:
        return False
    for target_col, target_row, block in placements:
        tiles[target_row][target_col]["background"] = block
    return True


def update_saplings(tiles, block_types: Dict[str, BlockType], now: float) -> None:
    for (row_index, col_index, layer), stored_ready in list(_ACTIVE_SAPLINGS.items()):
        if not in_world_bounds(col_index, row_index):
            unregister_sapling(row_index, col_index, layer)
            continue
        cell = tiles[row_index][col_index]
        block = cell.get(layer)
        if not block or block.block_type.id != "sapling":
            unregister_sapling(row_index, col_index, layer)
            continue
        ready_at = block.metadata.get("sapling_ready_at", stored_ready)
        if ready_at is None:
            ready_at = now + 60.0
            block.metadata["sapling_ready_at"] = ready_at
            _ACTIVE_SAPLINGS[(row_index, col_index, layer)] = ready_at
            continue
        if now < ready_at:
            _ACTIVE_SAPLINGS[(row_index, col_index, layer)] = ready_at
            continue
        current_block = cell[layer]
        cell[layer] = None
        if grow_tree_at(tiles, block_types, col_index, row_index):
            if config.DEBUG_LOGS:
                print("Tree grew from sapling at", col_index, row_index)
            unregister_sapling(row_index, col_index, layer)
        else:
            cell[layer] = current_block
            new_ready = now + 10.0
            block.metadata["sapling_ready_at"] = new_ready
            _ACTIVE_SAPLINGS[(row_index, col_index, layer)] = new_ready


def rebuild_sapling_index(tiles, default_delay: float = 60.0) -> None:
    _ACTIVE_SAPLINGS.clear()
    current_time = time.time()
    for row_index, row in enumerate(tiles):
        for col_index, cell in enumerate(row):
            for layer in ("foreground", "background"):
                block = cell.get(layer)
                if block and block.block_type.id == "sapling":
                    ready_at = block.metadata.get("sapling_ready_at", current_time + default_delay)
                    block.metadata["sapling_ready_at"] = ready_at
                    register_sapling(row_index, col_index, layer, ready_at)
