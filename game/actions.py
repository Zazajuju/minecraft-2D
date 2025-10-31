import math
from typing import Dict, List, Optional, Tuple

import pygame

from . import config
from .blocks import BLOCK_LIBRARY, Block, PLACEABLE_ITEMS
from .player import Player
from .world import (
    block_center,
    clear_current_break_target,
    get_block,
    in_world_bounds,
    remove_block,
    tile_coords_from_world,
)


def update_block_breaking(
    player: Player,
    tiles: List[List[Dict[str, Optional[Block]]]],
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

    # ✅ Valider dt
    if dt <= 0:
        if debug_messages is not None:
            debug_messages.append(f"⚠️ dt={dt:.6f} (invalide!)")
        return
    
    if debug_messages is not None:
        debug_messages.append(f"▶ dt={dt:.4f}s left={left_pressed}")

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
            debug_messages.append(f"❌ NO_BLOCK @ ({tile_x},{tile_y})")
        clear_current_break_target(player, tiles)
        return

    distance = block_center(tile_x, tile_y).distance_to(pygame.Vector2(player.rect.center))
    if distance > config.BLOCK_INTERACTION_RANGE:
        if debug_messages is not None:
            debug_messages.append(f"❌ TOO_FAR: {distance:.1f}m")
        clear_current_break_target(player, tiles)
        return

    break_time = target_block.block_type.get_break_time(player.current_tool)
    if math.isinf(break_time) or break_time <= 0:
        if debug_messages is not None:
            debug_messages.append(f"❌ BAD_TOOL: {player.current_tool}")
        clear_current_break_target(player, tiles)
        return

    if player.break_target != (tile_x, tile_y):
        # ✅ Nouveau bloc ciblé
        clear_current_break_target(player, tiles)
        player.break_target = (tile_x, tile_y)
        player.break_required_time = break_time
        player.break_progress = 0.0
        target_block.reset_damage()
        if debug_messages is not None:
            debug_messages.append(f"🆕 {target_block.block_type.id} ({break_time:.2f}s)")
        print(f"✓ NEW TARGET: {target_block.block_type.id} @ ({tile_x},{tile_y}), break_time={break_time:.2f}s")
    else:
        # ✅ Bloc déjà en cours de cassage
        player.break_required_time = break_time
        if debug_messages is not None:
            debug_messages.append(f"⬆ +{dt:.3f}s → {player.break_progress+dt:.2f}/{break_time:.2f}s")

    # ✅ Accumuler le progrès
    player.break_progress += dt
    progress_ratio = min(1.0, player.break_progress / break_time)
    target_block.damage_progress = progress_ratio

    # ✅ Vérifier si cassé
    if player.break_progress >= break_time:
        if debug_messages is not None:
            debug_messages.append(f"💥 CASSÉ: {target_block.block_type.id}!")
        print(f"✓ BLOCK BROKEN: {target_block.block_type.id}!")
        removed_block = remove_block(tiles, tile_x, tile_y, player.break_layer)
        if removed_block:
            drop_item = removed_block.block_type.drop_item
            required_tool = removed_block.block_type.drop_tool
            if drop_item and (required_tool is None or required_tool == player.current_tool):
                player.add_item(drop_item)
            elif drop_item and required_tool is not None:
                print(
                    f"⚠️ Wrong tool: {required_tool} required for {drop_item}"
                )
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
    
    # Vérifier si le layer cible est vide
    if get_block(tiles, target_x, target_y, layer) is None:
        # On peut placer ici directement
        pass
    else:
        # Layer occupé, on cherche un bloc adjacent avec ce layer vide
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

    # Vérifier collision avec le joueur si c'est l'avant-plan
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
    tiles[target_y][target_x][layer] = Block(block_type, layer=layer, solid_override=solid_override)
    print(f"Placement: {item_id} en {layer}")
    player.right_click_held = True
