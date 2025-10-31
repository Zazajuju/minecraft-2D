import sys
from typing import Optional, Sequence, Tuple

import pygame

from . import config

# Detecte si le jeu tourne dans un environnement web (via Pygbag/WASM)
IS_WEB = sys.platform in ("emscripten", "wasi")


def _resolve_target_size(size: Optional[Sequence[int]], auto_scale: bool) -> Optional[Tuple[int, int]]:
    if not auto_scale:
        return None
    if size is None:
        return (config.TILE_DISPLAY_SIZE, config.TILE_DISPLAY_SIZE)
    if isinstance(size, Sequence):
        if len(size) == 2:
            return (int(size[0]), int(size[1]))
        if len(size) == 1:
            return (int(size[0]), int(size[0]))
    return (int(size), int(size))  # type: ignore[arg-type]


def load_texture(
    name: str,
    size: Optional[Sequence[int]] = None,
    auto_scale: bool = True,
) -> pygame.Surface:
    """Load a texture, crop the opaque area, then optionally resize it."""
    path = config.ASSET_DIR / name
    surface = pygame.image.load(str(path)).convert_alpha()
    bounding_rect = surface.get_bounding_rect()
    if bounding_rect.width and bounding_rect.height:
        surface = surface.subsurface(bounding_rect).copy()

    target_size = _resolve_target_size(size, auto_scale)
    if target_size and surface.get_size() != target_size:
        surface = pygame.transform.smoothscale(surface, target_size)

    return surface
