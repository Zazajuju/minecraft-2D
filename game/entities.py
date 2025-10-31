from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pygame

from . import config
from .world import in_world_bounds, get_block

_ITEM_COUNT_FONT: Optional[pygame.font.Font] = None
_SCALED_ICON_CACHE: Dict[Tuple[str, int, int], pygame.Surface] = {}


def _get_item_count_font() -> pygame.font.Font:
    global _ITEM_COUNT_FONT
    if _ITEM_COUNT_FONT is None:
        if not pygame.font.get_init():
            pygame.font.init()
        _ITEM_COUNT_FONT = pygame.font.Font(None, 22)
    return _ITEM_COUNT_FONT


def _get_scaled_icon_surface(item_id: str, base_surface: pygame.Surface, width: int, height: int) -> pygame.Surface:
    key = (item_id, width, height)
    cached = _SCALED_ICON_CACHE.get(key)
    if cached is None or cached.get_size() != (width, height):
        cached = pygame.transform.smoothscale(base_surface, (width, height))
        _SCALED_ICON_CACHE[key] = cached
    return cached

@dataclass
class ItemEntity:
    item_id: str
    quantity: int
    position: pygame.Vector2
    velocity: pygame.Vector2
    width: float = config.TILE_SIZE * config.ITEM_ENTITY_SCALE
    height: float = config.TILE_SIZE * config.ITEM_ENTITY_SCALE
    spawn_time: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position.x - self.width / 2), int(self.position.y - self.height / 2), int(self.width), int(self.height))


def spawn_item_entity(entities: List[ItemEntity], item_id: str, quantity: int, position: pygame.Vector2) -> None:
    velocity = pygame.Vector2(random.uniform(-60, 60), random.uniform(-180, -120))
    entity = ItemEntity(item_id=item_id, quantity=quantity, position=position.copy(), velocity=velocity)
    entity.spawn_time = pygame.time.get_ticks() / 1000.0
    entities.append(entity)


def _is_solid_tile(tiles, tile_x: int, tile_y: int) -> bool:
    if not in_world_bounds(tile_x, tile_y):
        return False
    block = get_block(tiles, tile_x, tile_y, "foreground")
    return block is not None and block.is_solid


def update_item_entities(entities: List[ItemEntity], dt: float, tiles, player_rect: pygame.Rect, player) -> None:
    gravity = 900.0
    now = pygame.time.get_ticks() / 1000.0
    for entity in entities[:]:
        entity.velocity.y += gravity * dt
        if entity.velocity.y > 600:
            entity.velocity.y = 600

        # Horizontal move
        entity.position.x += entity.velocity.x * dt
        if _entity_collides(entity, tiles):
            if entity.velocity.x > 0:
                entity.position.x = (entity.rect.right // config.TILE_SIZE) * config.TILE_SIZE - entity.width / 2
            else:
                entity.position.x = (entity.rect.left // config.TILE_SIZE + 1) * config.TILE_SIZE + entity.width / 2
            entity.velocity.x = -entity.velocity.x * 0.2

        # Vertical move
        entity.position.y += entity.velocity.y * dt
        if _entity_collides(entity, tiles):
            if entity.velocity.y > 0:
                entity.position.y = (entity.rect.bottom // config.TILE_SIZE) * config.TILE_SIZE - entity.height / 2
                entity.velocity.y = 0
                entity.velocity.x *= 0.75
            else:
                entity.position.y = (entity.rect.top // config.TILE_SIZE + 1) * config.TILE_SIZE + entity.height / 2
                entity.velocity.y = 0

        if entity.rect.colliderect(player_rect):
            before = player._count_item(entity.item_id)
            player.add_item(entity.item_id, entity.quantity)
            after = player._count_item(entity.item_id)
            if after > before:
                entities.remove(entity)
                continue

        if now - entity.spawn_time > 180:
            entities.remove(entity)


def _entity_collides(entity: ItemEntity, tiles) -> bool:
    rect = entity.rect
    tile_size = config.TILE_SIZE
    start_x = max(0, rect.left // tile_size)
    end_x = min(config.WORLD_WIDTH - 1, rect.right // tile_size)
    start_y = max(0, rect.top // tile_size)
    end_y = min(config.WORLD_HEIGHT - 1, rect.bottom // tile_size)
    for ty in range(start_y, end_y + 1):
        for tx in range(start_x, end_x + 1):
            if _is_solid_tile(tiles, tx, ty):
                tile_rect = pygame.Rect(tx * tile_size, ty * tile_size, tile_size, tile_size)
                if rect.colliderect(tile_rect):
                    return True
    return False


def draw_item_entities(surface: pygame.Surface, entities: List[ItemEntity], offset: pygame.Vector2, get_icon) -> None:
    cached_font: Optional[pygame.font.Font] = None
    for entity in entities:
        base_icon = get_icon(entity.item_id)
        if base_icon is None:
            continue
        target_width = max(12, int(round(entity.width)))
        target_height = max(12, int(round(entity.height)))
        icon = _get_scaled_icon_surface(entity.item_id, base_icon, target_width, target_height)
        draw_x = int(entity.position.x - offset.x - icon.get_width() / 2)
        draw_y = int(entity.position.y - offset.y - icon.get_height() / 2)
        surface.blit(icon, (draw_x, draw_y))
        if entity.quantity > 1:
            if cached_font is None:
                cached_font = _get_item_count_font()
            qty_surface = cached_font.render(str(entity.quantity), True, (255, 255, 255))
            surface.blit(qty_surface, (draw_x + icon.get_width() - qty_surface.get_width(), draw_y + icon.get_height() - qty_surface.get_height()))
