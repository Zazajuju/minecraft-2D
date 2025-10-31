from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple, TYPE_CHECKING

import pygame

from . import config
from .blocks import BLOCK_LIBRARY, ICON_CACHE, ITEM_LABELS, PLACEABLE_ITEMS

if TYPE_CHECKING:
    from .player import Player


@dataclass
class Button:
    label: str
    rect: pygame.Rect
    enabled: bool = True


_PLACE_MODE_BUTTON_RECT = pygame.Rect(
    config.PLACE_MODE_BUTTON_POS,
    config.PLACE_MODE_BUTTON_SIZE,
)


def get_place_mode_button_rect() -> pygame.Rect:
    return _PLACE_MODE_BUTTON_RECT.copy()


def get_inventory_icon(item_id: Optional[str]) -> Optional[pygame.Surface]:
    if not item_id:
        return None
    if item_id in ICON_CACHE:
        return ICON_CACHE[item_id]
    if item_id in PLACEABLE_ITEMS:
        block_type_key = PLACEABLE_ITEMS[item_id]
        block_type = BLOCK_LIBRARY.get(block_type_key)
        if block_type:
            ICON_CACHE[item_id] = block_type.get_surface()
            return ICON_CACHE[item_id]
    return None


def draw_world(surface: pygame.Surface, tiles, offset: pygame.Vector2) -> None:
    for row_index, row in enumerate(tiles):
        for col_index, cell in enumerate(row):
            # Dessiner le bloc du fond d'abord
            background_block = cell.get("background")
            if background_block:
                texture = background_block.surface.copy()
                # Appliquer la semi-transparence (204/255 = 80%)
                texture.set_alpha(204)
                
                draw_x = int(col_index * config.TILE_SIZE - offset.x - config.TILE_DRAW_OFFSET_X)
                draw_y = int(row_index * config.TILE_SIZE - offset.y - config.TILE_DRAW_OFFSET_Y)
                surface.blit(texture, (draw_x, draw_y))
                
                if background_block.damage_progress > 0:
                    alpha = int(200 * min(1.0, background_block.damage_progress))
                    if alpha > 0:
                        overlay = pygame.Surface((config.TILE_SIZE, config.TILE_SIZE), pygame.SRCALPHA)
                        overlay.fill((0, 0, 0, alpha))
                        overlay_x = int(col_index * config.TILE_SIZE - offset.x)
                        overlay_y = int(row_index * config.TILE_SIZE - offset.y)
                        surface.blit(overlay, (overlay_x, overlay_y))
            
            # Puis dessiner le bloc du devant
            foreground_block = cell.get("foreground")
            if foreground_block:
                texture = foreground_block.surface
                
                draw_x = int(col_index * config.TILE_SIZE - offset.x - config.TILE_DRAW_OFFSET_X)
                draw_y = int(row_index * config.TILE_SIZE - offset.y - config.TILE_DRAW_OFFSET_Y)
                surface.blit(texture, (draw_x, draw_y))
                
                if foreground_block.damage_progress > 0:
                    alpha = int(200 * min(1.0, foreground_block.damage_progress))
                    if alpha > 0:
                        overlay = pygame.Surface((config.TILE_SIZE, config.TILE_SIZE), pygame.SRCALPHA)
                        overlay.fill((0, 0, 0, alpha))
                        overlay_x = int(col_index * config.TILE_SIZE - offset.x)
                        overlay_y = int(row_index * config.TILE_SIZE - offset.y)
                        surface.blit(overlay, (overlay_x, overlay_y))


def _draw_inventory_grid(
    surface: pygame.Surface,
    slots: List[InventorySlot],
    origin: Tuple[int, int],
    rows: int,
    cols: int,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    selected_index: Optional[int] = None,
) -> List[pygame.Rect]:
    """Helper pour dessiner une grille d'inventaire (hotbar ou principale)."""
    origin_x, origin_y = origin
    slot_rects = []
    icon_target_size = config.HOTBAR_SLOT_SIZE - 18

    for i in range(rows * cols):
        row, col = divmod(i, cols)
        slot_rect = pygame.Rect(
            origin_x + col * (config.HOTBAR_SLOT_SIZE + config.HOTBAR_PADDING),
            origin_y + row * (config.HOTBAR_SLOT_SIZE + config.HOTBAR_PADDING),
            config.HOTBAR_SLOT_SIZE,
            config.HOTBAR_SLOT_SIZE,
        )
        slot_rects.append(slot_rect)

        is_selected = i == selected_index
        base_color = (140, 140, 170) if is_selected else (90, 90, 110)
        pygame.draw.rect(surface, base_color, slot_rect, border_radius=6)
        pygame.draw.rect(
            surface,
            (220, 220, 240),
            slot_rect,
            width=2 if is_selected else 1,
            border_radius=6,
        )

        slot = slots[i]
        if slot.item_id and slot.quantity > 0:
            icon_surface = get_inventory_icon(slot.item_id)
            if icon_surface:
                scaled_icon = pygame.transform.smoothscale(icon_surface, (icon_target_size, icon_target_size))
                icon_pos = (
                    slot_rect.centerx - scaled_icon.get_width() // 2,
                    slot_rect.centery - scaled_icon.get_height() // 2,
                )
                surface.blit(scaled_icon, icon_pos)
            else:
                label = ITEM_LABELS.get(slot.item_id, slot.item_id)
                text_surface = font.render(label, True, (240, 240, 240))
                text_rect = text_surface.get_rect(center=slot_rect.center)
                surface.blit(text_surface, text_rect)

            if slot.item_id not in config.PLAYER_TOOL_ITEMS and slot.quantity > 1:
                qty_surface = small_font.render(str(slot.quantity), True, (240, 240, 240))
                qty_rect = qty_surface.get_rect(bottomright=(slot_rect.right - 6, slot_rect.bottom - 4))
                surface.blit(qty_surface, qty_rect)

    return slot_rects


def draw_inventory_screen(
    surface: pygame.Surface,
    player: "Player",
    font: pygame.font.Font,
    small_font: pygame.font.Font,
) -> Button:
    """Dessine l'écran d'inventaire complet."""
    # Fond semi-transparent
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))
    surface.blit(overlay, (0, 0))

    # Calcul des dimensions et positions
    slot_area_width = (
        config.INVENTORY_COLS * config.HOTBAR_SLOT_SIZE
        + (config.INVENTORY_COLS - 1) * config.HOTBAR_PADDING
    )
    origin_x = (surface.get_width() - slot_area_width) // 2

    # Dessiner l'inventaire principal
    inv_rows = config.INVENTORY_ROWS
    inv_height = inv_rows * config.HOTBAR_SLOT_SIZE + (inv_rows - 1) * config.HOTBAR_PADDING
    inv_origin_y = (surface.get_height() - inv_height - config.HOTBAR_SLOT_SIZE - 50) // 2
    _draw_inventory_grid(surface, player.inventory, (origin_x, inv_origin_y), inv_rows, config.INVENTORY_COLS, font, small_font)

    # Dessiner la hotbar
    hotbar_origin_y = inv_origin_y + inv_height + 20
    _draw_inventory_grid(surface, player.hotbar, (origin_x, hotbar_origin_y), 1, config.HOTBAR_SLOT_COUNT, font, small_font, player.selected_slot)

    # Bouton Sauvegarder
    save_button_rect = pygame.Rect(0, 0, 200, 50)
    save_button_rect.centerx = surface.get_width() // 2
    save_button_rect.top = hotbar_origin_y + config.HOTBAR_SLOT_SIZE + 30
    pygame.draw.rect(surface, (56, 74, 110), save_button_rect, border_radius=10)
    pygame.draw.rect(surface, (180, 180, 190), save_button_rect, width=2, border_radius=10)
    save_label = font.render("Sauvegarder", True, (245, 245, 245))
    surface.blit(save_label, save_label.get_rect(center=save_button_rect.center))
    return Button("Sauvegarder", save_button_rect, True)

def draw_hotbar(
    surface: pygame.Surface,
    player: "Player",
    font: pygame.font.Font,
    small_font: pygame.font.Font,
) -> None:
    width, height = surface.get_size()
    slot_area_width = (
        config.HOTBAR_SLOT_COUNT * config.HOTBAR_SLOT_SIZE
        + (config.HOTBAR_SLOT_COUNT - 1) * config.HOTBAR_PADDING
    )
    origin_x = (width - slot_area_width) // 2
    origin_y = height - config.HOTBAR_SLOT_SIZE - config.HOTBAR_PADDING * 2

    background_rect = pygame.Rect(
        origin_x - config.HOTBAR_PADDING,
        origin_y - config.HOTBAR_PADDING,
        slot_area_width + config.HOTBAR_PADDING * 2,
        config.HOTBAR_SLOT_SIZE + config.HOTBAR_PADDING * 2,
    )
    bg_surface = pygame.Surface(background_rect.size, pygame.SRCALPHA)
    bg_surface.fill((0, 0, 0, 160))
    surface.blit(bg_surface, background_rect.topleft)

    _draw_inventory_grid(surface, player.hotbar, (origin_x, origin_y), 1, config.HOTBAR_SLOT_COUNT, font, small_font, player.selected_slot)



def draw_place_mode_button(surface: pygame.Surface, player: "Player", font: pygame.font.Font) -> pygame.Rect:
    rect = get_place_mode_button_rect()
    bg_surface = pygame.Surface(rect.size, pygame.SRCALPHA)
    bg_surface.fill((0, 0, 0, 180))
    surface.blit(bg_surface, rect.topleft)

    inner_rect = pygame.Rect(0, 0, rect.width - 6, rect.height - 6)
    inner_rect.center = rect.center
    base_color = (90, 120, 210) if player.place_in_background else (110, 110, 120)
    pygame.draw.rect(surface, base_color, inner_rect, border_radius=6)
    pygame.draw.rect(surface, (240, 240, 255), rect, width=2, border_radius=8)

    label = "Pose 2e plan"
    state = "[X]" if player.place_in_background else "[ ]"
    text_surface = font.render(f"{state} {label}", True, (250, 250, 250))
    text_rect = text_surface.get_rect(center=rect.center)
    surface.blit(text_surface, text_rect)
    return rect


def draw_menu(
    surface: pygame.Surface,
    title_font: pygame.font.Font,
    button_font: pygame.font.Font,
    buttons: List[Button],
    hovered_index: Optional[int],
) -> None:
    surface.fill((18, 22, 32))

    title_surface = title_font.render("Minecraft 2D", True, (240, 240, 240))
    title_rect = title_surface.get_rect(center=(config.SCREEN_WIDTH // 2, config.SCREEN_HEIGHT // 3))
    surface.blit(title_surface, title_rect)

    for index, button in enumerate(buttons):
        hovered = index == hovered_index
        base_color = (70, 110, 200) if hovered and button.enabled else (56, 74, 110)
        if not button.enabled:
            base_color = (40, 40, 40)
        pygame.draw.rect(surface, base_color, button.rect, border_radius=10)
        border_color = (230, 230, 240) if hovered else (180, 180, 190)
        pygame.draw.rect(surface, border_color, button.rect, width=2, border_radius=10)

        label_color = (245, 245, 245) if button.enabled else (160, 160, 160)
        label_surface = button_font.render(button.label, True, label_color)
        label_rect = label_surface.get_rect(center=button.rect.center)
        surface.blit(label_surface, label_rect)


def draw_confirmation_dialog(
    surface: pygame.Surface,
    title_font: pygame.font.Font,
    button_font: pygame.font.Font,
    confirm_button: Button,
    cancel_button: Button,
    hovered_index: Optional[int],
) -> Tuple[Button, Button]:
    """Dessine une boîte de confirmation avec deux boutons."""
    # Overlay semi-transparent
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 200))
    surface.blit(overlay, (0, 0))

    # Fond de la boîte de dialogue
    dialog_width = 500
    dialog_height = 250
    dialog_rect = pygame.Rect(0, 0, dialog_width, dialog_height)
    dialog_rect.center = (config.SCREEN_WIDTH // 2, config.SCREEN_HEIGHT // 2)
    pygame.draw.rect(surface, (40, 50, 80), dialog_rect, border_radius=15)
    pygame.draw.rect(surface, (200, 200, 220), dialog_rect, width=3, border_radius=15)

    # Titre
    title_surface = title_font.render("Nouvelle partie", True, (240, 240, 240))
    title_rect = title_surface.get_rect(center=(dialog_rect.centerx, dialog_rect.top + 40))
    surface.blit(title_surface, title_rect)

    # Message
    message_font = pygame.font.Font(None, 28)
    message_text = "Êtes-vous sûr ? Cela supprimera"
    message_surface = message_font.render(message_text, True, (220, 220, 220))
    message_rect = message_surface.get_rect(center=(dialog_rect.centerx, dialog_rect.centery - 30))
    surface.blit(message_surface, message_rect)

    message_text2 = "la sauvegarde actuelle."
    message_surface2 = message_font.render(message_text2, True, (220, 220, 220))
    message_rect2 = message_surface2.get_rect(center=(dialog_rect.centerx, dialog_rect.centery + 10))
    surface.blit(message_surface2, message_rect2)

    # Bouton Confirmer
    confirm_hovered = hovered_index == 0
    confirm_color = (120, 180, 100) if confirm_hovered else (80, 140, 60)
    pygame.draw.rect(surface, confirm_color, confirm_button.rect, border_radius=8)
    border_color = (220, 255, 200) if confirm_hovered else (150, 200, 120)
    pygame.draw.rect(surface, border_color, confirm_button.rect, width=2, border_radius=8)
    confirm_label = button_font.render(confirm_button.label, True, (245, 245, 245))
    surface.blit(confirm_label, confirm_label.get_rect(center=confirm_button.rect.center))

    # Bouton Annuler
    cancel_hovered = hovered_index == 1
    cancel_color = (180, 100, 100) if cancel_hovered else (140, 60, 60)
    pygame.draw.rect(surface, cancel_color, cancel_button.rect, border_radius=8)
    border_color = (255, 200, 200) if cancel_hovered else (200, 120, 120)
    pygame.draw.rect(surface, border_color, cancel_button.rect, width=2, border_radius=8)
    cancel_label = button_font.render(cancel_button.label, True, (245, 245, 245))
    surface.blit(cancel_label, cancel_label.get_rect(center=cancel_button.rect.center))

    return confirm_button, cancel_button
