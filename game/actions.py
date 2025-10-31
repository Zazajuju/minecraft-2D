import math
import random
import time
from typing import Dict, List, Optional, Tuple
import pygame

from . import config
from .blocks import BLOCK_LIBRARY, Block, PLACEABLE_ITEMS
from .entities import spawn_item_entity
from .player import Player
from .trees import register_sapling, unregister_sapling

from .world import (
    block_center,
    clear_current_break_target,
    get_block,
    in_world_bounds,
    remove_block,
    tile_coords_from_world,
    mark_solid_cache_dirty,
)

def _debug(message: str) -> None:
    if config.DEBUG_LOGS:
        safe = message.encode("ascii", "replace").decode("ascii")
        print(safe)



def update_block_breaking(
    player: Player,
    tiles: List[List[Dict[str, Optional[Block]]]],
    item_entities,
    camera_offset: pygame.Vector2,
    dt: float,
    left_pressed: bool,
    right_pressed: bool,
    mouse_pos: Optional[Tuple[int, int]] = None,
    debug_messages: Optional[List[str]] = None,
) -> None:
    if not left_pressed:
        clear_current_break_target(player, tiles)
        return

    # Validate delta time
    if dt <= 0:
        if debug_messages is not None:
            debug_messages.append(f"[WARN] dt={dt:.6f} (invalid)")
        return
    
    if debug_messages is not None:
        debug_messages.append(f"[INFO] dt={dt:.4f}s left={left_pressed}")

    if mouse_pos is None:
        mouse_pos = pygame.mouse.get_pos()
    mouse_x, mouse_y = mouse_pos
    world_pos = pygame.Vector2(mouse_x + camera_offset.x, mouse_y + camera_offset.y)
    tile_x, tile_y = tile_coords_from_world(world_pos)
    # Casser le bloc du devant d'abord
    target_block = get_block(tiles, tile_x, tile_y, "foreground")
    if target_block is None:
        # Sinon, chercher le bloc du fond
        target_block = get_block(tiles, tile_x, tile_y, "background")
    player.break_layer = "foreground" if get_block(tiles, tile_x, tile_y, "foreground") else "background"

    if target_block is None:
        if debug_messages is not None:
            debug_messages.append(f"[X] NO_BLOCK @ ({tile_x},{tile_y})")
        clear_current_break_target(player, tiles)
        return

    distance = block_center(tile_x, tile_y).distance_to(pygame.Vector2(player.rect.center))
    if distance > config.BLOCK_INTERACTION_RANGE:
        if debug_messages is not None:
            debug_messages.append(f"[X] TOO_FAR: {distance:.1f}m")
        clear_current_break_target(player, tiles)
        return

    tool_id = getattr(player, "current_tool_item", player.current_tool)
    break_time = target_block.block_type.get_break_time(tool_id)
    if math.isinf(break_time) or break_time <= 0:
        if debug_messages is not None:
            debug_messages.append(f"[X] BAD_TOOL: {player.current_tool}")
        clear_current_break_target(player, tiles)
        return

    if player.break_target != (tile_x, tile_y):
        # Mark the newly targeted block
        clear_current_break_target(player, tiles)
        player.break_target = (tile_x, tile_y)
        player.break_required_time = break_time
        player.break_progress = 0.0
        target_block.reset_damage()
        if debug_messages is not None:
            debug_messages.append(f"[NEW] {target_block.block_type.id} ({break_time:.2f}s)")
        print(f"[DEBUG] NEW TARGET: {target_block.block_type.id} @ ({tile_x},{tile_y}), break_time={break_time:.2f}s")
    else:
        # Block already in breaking state
        player.break_required_time = break_time
        if debug_messages is not None:
            debug_messages.append(f"^ +{dt:.3f}s -> {player.break_progress+dt:.2f}/{break_time:.2f}s")

    # Accumulate breaking progress
    player.break_progress += dt
    progress_ratio = min(1.0, player.break_progress / break_time)
    target_block.damage_progress = progress_ratio

    # Check if the block is broken
    if player.break_progress >= break_time:
        if debug_messages is not None:
            debug_messages.append(f"[BREAK] Block broken: {target_block.block_type.id}!")
        print(f"[DEBUG] BLOCK BROKEN: {target_block.block_type.id}!")
        removed_block = remove_block(tiles, tile_x, tile_y, player.break_layer)
        if removed_block:
            drop_item = removed_block.block_type.drop_item
            required_tool = removed_block.block_type.drop_tool
            drop_chance = removed_block.block_type.drop_chance
            if drop_item and (required_tool is None or required_tool == player.current_tool):
                chance = drop_chance if drop_chance is not None else 1.0
                if random.random() <= chance:
                    spawn_item_entity(
                        item_entities,
                        drop_item,
                        1,
                        pygame.Vector2((tile_x + 0.5) * config.TILE_SIZE, (tile_y + 0.5) * config.TILE_SIZE),
                    )
            elif drop_item and required_tool is not None:
                _debug(f"Wrong tool: {required_tool} required for {drop_item}")
            if removed_block.block_type.id == "sapling":
                unregister_sapling(tile_y, tile_x, player.break_layer)
        player.reset_breaking()


def attempt_place_block(
    player: Player,
    tiles: List[List[Dict[str, Optional[Block]]]],
    camera_offset: pygame.Vector2,
    mouse_pos: Optional[Tuple[int, int]] = None,
) -> None:
    clear_current_break_target(player, tiles)
    item_id = player.get_placeable_item()
    if not item_id:
        return

    if mouse_pos is None:
        mouse_pos = pygame.mouse.get_pos()
    mouse_x, mouse_y = mouse_pos
    world_pos = pygame.Vector2(mouse_x + camera_offset.x, mouse_y + camera_offset.y)
    tile_x, tile_y = tile_coords_from_world(world_pos)
    if not in_world_bounds(tile_x, tile_y):
        return

    target_x, target_y = tile_x, tile_y
    layer = "background" if player.place_in_background else "foreground"
    
    # Check if the target layer is empty
    if get_block(tiles, target_x, target_y, layer) is None:
        # On peut placer ici directement
        pass
    else:
        # Target layer occupied; search for adjacent empty tile
        existing_block = get_block(tiles, target_x, target_y, layer)
        if existing_block is not None:
            tile_origin_x = target_x * config.TILE_SIZE
            tile_origin_y = target_y * config.TILE_SIZE
            local_x = max(0.0, min(config.TILE_SIZE, world_pos.x - tile_origin_x))
            local_y = max(0.0, min(config.TILE_SIZE, world_pos.y - tile_origin_y))

            face_distances = [
                (local_x, (-1, 0)),  # left face
                (config.TILE_SIZE - local_x, (1, 0)),  # right face
                (local_y, (0, -1)),  # top face
                (config.TILE_SIZE - local_y, (0, 1)),  # bottom face
            ]
            face_distances.sort(key=lambda entry: entry[0])

            found = False
            for _, (dx, dy) in face_distances:
                candidate_x = target_x + dx
                candidate_y = target_y + dy
                if not in_world_bounds(candidate_x, candidate_y):
                    continue
                if get_block(tiles, candidate_x, candidate_y, layer) is None:
                    target_x, target_y = candidate_x, candidate_y
                    found = True
                    break
            
            if not found:
                return

    # Ensure foreground placement does not collide with the player
    if layer == "foreground":
        tile_rect = pygame.Rect(
            target_x * config.TILE_SIZE,
            target_y * config.TILE_SIZE,
            config.TILE_SIZE,
            config.TILE_SIZE,
        )
        if tile_rect.colliderect(player.rect):
            return

    block_type_key = PLACEABLE_ITEMS.get(item_id)
    block_type = BLOCK_LIBRARY.get(block_type_key)
    if block_type is None:
        return

    if not player.consume_selected_item():
        return

    solid_override = False if layer == "background" else None
    new_block = Block(block_type, layer=layer, solid_override=solid_override)
    if block_type.id == "sapling":
        ready_at = time.time() + 60.0
        new_block.metadata["sapling_ready_at"] = ready_at
        register_sapling(target_y, target_x, layer, ready_at)
    tiles[target_y][target_x][layer] = new_block
    if layer == "foreground" and new_block.is_solid:
        mark_solid_cache_dirty()
    _debug(f"Placement: {item_id} en {layer}")
    player.right_click_held = True
