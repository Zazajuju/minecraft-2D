from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .blocks import BlockType, Block
from .player import Player
from .trees import place_trees, rebuild_sapling_index
from .world import build_world, generate_height_map


def start_new_game(block_library: Dict[str, BlockType]) -> Tuple[Player, List[List[Optional[Block]]]]:
    height_map = generate_height_map()
    tiles = build_world(block_library, height_map)
    place_trees(tiles, block_library)
    rebuild_sapling_index(tiles)
    player = Player()
    return player, tiles

