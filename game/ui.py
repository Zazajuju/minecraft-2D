from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING
import pygame
from . import config
from .blocks import BLOCK_LIBRARY, ITEM_LABELS, InventorySlot, get_icon_surface


def _debug(message: str) -> None:
    if config.DEBUG_LOGS:
        safe = message.encode("ascii", "replace").decode("ascii")
        print(safe)

from .crafting import load_crafting_recipes, craft_item, find_matching_recipe
if TYPE_CHECKING:
    from .player import Player
@dataclass
class Button:
    label: str
    rect: pygame.Rect
    enabled: bool = True
@dataclass
class CraftingGrid:
    """Represente une grille de craft de taille variable (2x2 ou 3x3)."""

    max_size: int
    size: int
    slots: List[List[InventorySlot]]
    rects: List[List[Optional[pygame.Rect]]]
    craft_button_rect: pygame.Rect

    def __init__(self) -> None:
        self.max_size = 3
        self.size = 2
        self.slots = [[InventorySlot() for _ in range(self.max_size)] for _ in range(self.max_size)]
        self.rects = [[None for _ in range(self.max_size)] for _ in range(self.max_size)]
        self.craft_button_rect = pygame.Rect(0, 0, 0, 0)

    def set_size(self, size: int, player: Optional["Player"] = None) -> None:
        size = max(2, min(self.max_size, size))
        if size == self.size:
            return
        blocked = False
        if size < self.size and player is not None:
            for row_index in range(self.max_size):
                for col_index in range(self.max_size):
                    if row_index < size and col_index < size:
                        continue
                    slot = self.slots[row_index][col_index]
                    if slot.item_id and slot.quantity > 0:
                        qty_to_move = slot.quantity
                        before = player._count_item(slot.item_id)
                        player.add_item(slot.item_id, qty_to_move)
                        after = player._count_item(slot.item_id)
                        moved = max(0, after - before)
                        remaining = qty_to_move - moved
                        if remaining <= 0:
                            slot.item_id = None
                            slot.quantity = 0
                        else:
                            slot.quantity = remaining
                            blocked = True
            if blocked:
                print('[crafting] Inventory full, cannot shrink crafting grid.')
                return
        self.size = size

    def clear(self) -> None:
        for row in self.slots:
            for slot in row:
                slot.item_id = None
                slot.quantity = 0
CRAFTING_GRID = CraftingGrid()
_PLACE_MODE_BUTTON_RECT = pygame.Rect(
    config.PLACE_MODE_BUTTON_POS,
    config.PLACE_MODE_BUTTON_SIZE,
)
def get_place_mode_button_rect() -> pygame.Rect:
    return _PLACE_MODE_BUTTON_RECT.copy()
def get_inventory_icon(item_id: Optional[str]) -> Optional[pygame.Surface]:
    if not item_id:
        return None
    return get_icon_surface(item_id)
def draw_world(surface: pygame.Surface, tiles, offset: pygame.Vector2) -> None:
    screen_width, screen_height = surface.get_size()
    tile_size = config.TILE_SIZE
    start_col = max(0, int((offset.x - tile_size) // tile_size))
    end_col = min(config.WORLD_WIDTH, int((offset.x + screen_width + tile_size) // tile_size))
    start_row = max(0, int((offset.y - tile_size) // tile_size))
    end_row = min(config.WORLD_HEIGHT, int((offset.y + screen_height + tile_size) // tile_size))

    for row_index in range(start_row, end_row):
        row = tiles[row_index]
        for col_index in range(start_col, end_col):
            cell = row[col_index]
            # Dessiner le bloc du fond d'abord
            background_block = cell.get("background")
            if background_block:
                texture = background_block.surface.copy()
                texture.set_alpha(204)
                draw_x = int(col_index * tile_size - offset.x - config.TILE_DRAW_OFFSET_X)
                draw_y = int(row_index * tile_size - offset.y - config.TILE_DRAW_OFFSET_Y)
                surface.blit(texture, (draw_x, draw_y))
                if background_block.damage_progress > 0:
                    alpha = int(200 * min(1.0, background_block.damage_progress))
                    if alpha > 0:
                        overlay = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
                        overlay.fill((0, 0, 0, alpha))
                        overlay_x = int(col_index * tile_size - offset.x)
                        overlay_y = int(row_index * tile_size - offset.y)
                        surface.blit(overlay, (overlay_x, overlay_y))
            # Puis dessiner le bloc du devant
            foreground_block = cell.get("foreground")
            if foreground_block:
                texture = foreground_block.surface
                draw_x = int(col_index * tile_size - offset.x - config.TILE_DRAW_OFFSET_X)
                draw_y = int(row_index * tile_size - offset.y - config.TILE_DRAW_OFFSET_Y)
                surface.blit(texture, (draw_x, draw_y))
                if foreground_block.damage_progress > 0:
                    alpha = int(200 * min(1.0, foreground_block.damage_progress))
                    if alpha > 0:
                        overlay = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
                        overlay.fill((0, 0, 0, alpha))
                        overlay_x = int(col_index * tile_size - offset.x)
                        overlay_y = int(row_index * tile_size - offset.y)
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
    show_add_buttons: bool = False,
) -> Tuple[List[pygame.Rect], Dict[int, pygame.Rect]]:
    """
    Helper pour dessiner une grille d'inventaire (hotbar ou principale).
    Returns:
        (slot_rects, add_button_rects_dict)
    """
    origin_x, origin_y = origin
    slot_rects = []
    add_button_rects = {}
    icon_target_size = config.HOTBAR_SLOT_SIZE - 18
    button_size = 24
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
            # Bouton "+" pour ajouter au craft (coins en haut a droite)
            if show_add_buttons:
                add_btn_rect = pygame.Rect(
                    slot_rect.right - button_size - 2,
                    slot_rect.top + 2,
                    button_size,
                    button_size
                )
                add_button_rects[i] = add_btn_rect
                pygame.draw.rect(surface, (80, 140, 80), add_btn_rect, border_radius=4)
                pygame.draw.rect(surface, (180, 220, 180), add_btn_rect, width=1, border_radius=4)
                plus_text = small_font.render("+", True, (245, 245, 245))
                surface.blit(plus_text, plus_text.get_rect(center=add_btn_rect.center))
    return slot_rects, add_button_rects
def draw_crafting_interface(
    surface: pygame.Surface,
    origin: Tuple[int, int],
    font: pygame.font.Font,
    small_font: pygame.font.Font,
) -> Dict[Tuple[int, int], pygame.Rect]:
    """
    Dessine l'interface de craft 3x3 ou 2x2.
    Returns:
        Dictionnaire {(row, col): remove_button_rect}
    """
    global CRAFTING_GRID
    origin_x, origin_y = origin
    slot_size = config.HOTBAR_SLOT_SIZE
    padding = config.HOTBAR_PADDING
    icon_target_size = slot_size - 18
    button_size = 24
    remove_button_rects = {}
    size = CRAFTING_GRID.size
    grid_width = slot_size * size + padding * (size + 1)
    grid_height = slot_size * size + padding * (size + 1)
    for row in range(CRAFTING_GRID.max_size):
        for col in range(CRAFTING_GRID.max_size):
            CRAFTING_GRID.rects[row][col] = None
    # Fond semi-transparent pour la zone de craft
    craft_bg = pygame.Rect(
        origin_x - padding,
        origin_y - padding,
        grid_width,
        grid_height + slot_size + 20,
    )
    bg_surface = pygame.Surface(craft_bg.size, pygame.SRCALPHA)
    bg_surface.fill((20, 20, 40, 200))
    surface.blit(bg_surface, craft_bg.topleft)
    pygame.draw.rect(surface, (120, 140, 180), craft_bg, width=2, border_radius=8)
    # Titre
    title = font.render("Craft", True, (200, 200, 220))
    surface.blit(title, (origin_x, origin_y - 30))
    # Grille
    for i in range(size):
        for j in range(size):
            slot_rect = pygame.Rect(
                origin_x + j * (slot_size + padding),
                origin_y + i * (slot_size + padding),
                slot_size,
                slot_size,
            )
            CRAFTING_GRID.rects[i][j] = slot_rect
            # Dessin du slot
            pygame.draw.rect(surface, (60, 60, 90), slot_rect, border_radius=6)
            pygame.draw.rect(surface, (150, 150, 180), slot_rect, width=1, border_radius=6)
            # Item
            slot = CRAFTING_GRID.slots[i][j]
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
                if slot.quantity > 1:
                    qty_surface = small_font.render(str(slot.quantity), True, (240, 240, 240))
                    qty_rect = qty_surface.get_rect(bottomright=(slot_rect.right - 6, slot_rect.bottom - 4))
                    surface.blit(qty_surface, qty_rect)
                # Bouton "-" pour retirer du craft (coin en haut a droite)
                remove_btn_rect = pygame.Rect(
                    slot_rect.right - button_size - 2,
                    slot_rect.top + 2,
                    button_size,
                    button_size
                )
                remove_button_rects[(i, j)] = remove_btn_rect
                pygame.draw.rect(surface, (140, 80, 80), remove_btn_rect, border_radius=4)
                pygame.draw.rect(surface, (220, 180, 180), remove_btn_rect, width=1, border_radius=4)
                minus_text = small_font.render("-", True, (245, 245, 245))
                surface.blit(minus_text, minus_text.get_rect(center=remove_btn_rect.center))
    # Bouton Craft
    craft_button_y = origin_y + slot_size * size + padding * size + 10
    craft_button_width = slot_size * size + padding * (size - 1)
    craft_button = pygame.Rect(origin_x, craft_button_y, craft_button_width, slot_size // 2 + 10)
    CRAFTING_GRID.craft_button_rect = craft_button
    match = find_matching_recipe(CRAFTING_GRID.slots, CRAFTING_GRID.size)
    recipe = match[0] if match else None
    button_color = (80, 140, 80) if recipe else (80, 80, 100)
    pygame.draw.rect(surface, button_color, craft_button, border_radius=6)
    pygame.draw.rect(surface, (180, 200, 180) if recipe else (140, 140, 160), craft_button, width=2, border_radius=6)
    craft_label = small_font.render("Crafter", True, (245, 245, 245))
    surface.blit(craft_label, craft_label.get_rect(center=craft_button.center))
    # Afficher la recette
    if recipe:
        recipe_text = small_font.render(recipe.description, True, (180, 220, 180))
        surface.blit(recipe_text, (origin_x, craft_button_y + craft_button.height + 10))
    return remove_button_rects
def draw_inventory_screen(
    surface: pygame.Surface,
    player: "Player",
    font: pygame.font.Font,
    small_font: pygame.font.Font,
) -> Tuple[
    Button,
    Dict[int, pygame.Rect],
    Dict[Tuple[int, int], pygame.Rect],
    Dict[int, pygame.Rect],
    Dict[int, pygame.Rect],
]:
    """
    Dessine l'ecran d'inventaire complet.
    Returns:
        (save_button, inventory_add_buttons_dict, crafting_remove_buttons_dict, inventory_slot_rects, hotbar_slot_rects)
        - inventory_add_buttons_dict: {slot_index: button_rect}
        - crafting_remove_buttons_dict: {(row, col): button_rect}
        - inventory_slot_rects: {slot_index: slot_rect}
        - hotbar_slot_rects: {slot_index: slot_rect}
    """
    # Fond semi-transparent
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))
    surface.blit(overlay, (0, 0))
    # Calcul des dimensions et positions
    slot_area_width = (
        config.INVENTORY_COLS * config.HOTBAR_SLOT_SIZE
        + (config.INVENTORY_COLS - 1) * config.HOTBAR_PADDING
    )
    # Ajouter de l'espace pour la zone de craft a gauche
    craft_size = CRAFTING_GRID.size
    craft_area_width = (
        config.HOTBAR_SLOT_SIZE * craft_size
        + config.HOTBAR_PADDING * (craft_size + 1)
        + 20
    )
    total_width = slot_area_width + craft_area_width + 30
    start_x = (surface.get_width() - total_width) // 2
    # Zone de craft a gauche
    craft_origin_x = start_x
    inv_rows = config.INVENTORY_ROWS
    inv_height = inv_rows * config.HOTBAR_SLOT_SIZE + (inv_rows - 1) * config.HOTBAR_PADDING
    craft_origin_y = (surface.get_height() - inv_height - config.HOTBAR_SLOT_SIZE - 50) // 2
    remove_buttons = draw_crafting_interface(surface, (craft_origin_x, craft_origin_y), font, small_font)
    # Inventaire principal a droite
    origin_x = craft_origin_x + craft_area_width + 10
    inv_origin_y = craft_origin_y
    inv_slot_rects_list, inv_add_buttons = _draw_inventory_grid(
        surface,
        player.inventory,
        (origin_x, inv_origin_y),
        inv_rows,
        config.INVENTORY_COLS,
        font,
        small_font,
        show_add_buttons=True,
    )
    inventory_slot_rects = {idx: rect for idx, rect in enumerate(inv_slot_rects_list)}
    # Dessiner la hotbar
    hotbar_origin_y = inv_origin_y + inv_height + 20
    hotbar_rects_list, hotbar_add_buttons = _draw_inventory_grid(
        surface,
        player.hotbar,
        (origin_x, hotbar_origin_y),
        1,
        config.HOTBAR_SLOT_COUNT,
        font,
        small_font,
        player.selected_slot,
        show_add_buttons=True,
    )
    hotbar_slot_rects = {idx: rect for idx, rect in enumerate(hotbar_rects_list)}
    # Fusionner les boutons + de l'inventaire et hotbar
    # Decaler les indices hotbar pour eviter les collisions
    all_inventory_add_buttons = inv_add_buttons.copy()
    for hotbar_idx, rect in hotbar_add_buttons.items():
        all_inventory_add_buttons[config.INVENTORY_ROWS * config.INVENTORY_COLS + hotbar_idx] = rect
    # Bouton Sauvegarder
    save_button_rect = pygame.Rect(0, 0, 200, 50)
    save_button_rect.centerx = surface.get_width() // 2
    save_button_rect.top = hotbar_origin_y + config.HOTBAR_SLOT_SIZE + 30
    pygame.draw.rect(surface, (56, 74, 110), save_button_rect, border_radius=10)
    pygame.draw.rect(surface, (180, 180, 190), save_button_rect, width=2, border_radius=10)
    save_label = font.render("Sauvegarder", True, (245, 245, 245))
    surface.blit(save_label, save_label.get_rect(center=save_button_rect.center))
    save_button = Button("Sauvegarder", save_button_rect, True)
    return (save_button, all_inventory_add_buttons, remove_buttons, inventory_slot_rects, hotbar_slot_rects)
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
    _, _ = _draw_inventory_grid(surface, player.hotbar, (origin_x, origin_y), 1, config.HOTBAR_SLOT_COUNT, font, small_font, player.selected_slot)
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
    """Dessine une boite de confirmation avec deux boutons."""
    # Overlay semi-transparent
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 200))
    surface.blit(overlay, (0, 0))
    # Fond de la boite de dialogue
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
    message_text = "Etes-vous sur ? Cela supprimera"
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
