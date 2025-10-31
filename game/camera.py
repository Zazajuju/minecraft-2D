from __future__ import annotations

from typing import Tuple

import pygame

from . import config


def get_camera_offset(
    target_rect: pygame.Rect,
    draw_offset: pygame.Vector2,
    sprite_size: Tuple[int, int],
) -> pygame.Vector2:
    sprite_width, sprite_height = sprite_size
    visual_center_x = target_rect.left - draw_offset.x + sprite_width / 2
    visual_center_y = target_rect.top - draw_offset.y + sprite_height / 2

    offset_x = visual_center_x - config.SCREEN_WIDTH / 2
    offset_y = visual_center_y - config.SCREEN_HEIGHT / 2

    extra_left = max(config.TILE_DRAW_OFFSET_X, draw_offset.x)
    extra_right = max(config.TILE_DRAW_OFFSET_X, sprite_width - config.TILE_SIZE - draw_offset.x)
    min_offset_x = -extra_left
    max_offset_x = max(min_offset_x, config.WORLD_PIXEL_WIDTH - config.SCREEN_WIDTH + extra_right)

    extra_top = max(config.TILE_DRAW_OFFSET_Y, draw_offset.y)
    extra_bottom = max(
        config.TILE_DRAW_OFFSET_Y,
        max(0.0, sprite_height - config.TILE_SIZE - draw_offset.y),
    )
    min_offset_y = -extra_top
    max_offset_y = max(min_offset_y, config.WORLD_PIXEL_HEIGHT - config.SCREEN_HEIGHT + extra_bottom)

    offset_x = max(min_offset_x, min(offset_x, max_offset_x))
    offset_y = max(min_offset_y, min(offset_y, max_offset_y))

    return pygame.Vector2(offset_x, offset_y)

