from __future__ import annotations

from typing import List, Optional, Tuple

import pygame

from . import config
from .assets import load_texture
from .blocks import InventorySlot, PLACEABLE_ITEMS


def _debug(message: str) -> None:
    if config.DEBUG_LOGS:
        safe = message.encode("ascii", "replace").decode("ascii")
        print(safe)



class Player:
    def __init__(self):
        self.facing_right = True
        self.rect = pygame.Rect(0, 0, 1, 1)
        self._reinit_surfaces(adjust_rect=True)  # Initialise les images et offsets
        ground_y = config.SKY_ROWS * config.TILE_SIZE
        self.rect.midbottom = (config.WORLD_PIXEL_WIDTH // 2, ground_y)
        self.velocity = pygame.Vector2(0, 0)
        self.move_speed = 6
        self.jump_speed = -18
        self.gravity = 0.9
        self.on_ground = False
        self.current_tool: str = config.DEFAULT_TOOL
        self.current_tool_item: str = config.DEFAULT_TOOL
        self.hotbar: List[InventorySlot] = [InventorySlot() for _ in range(config.HOTBAR_SLOT_COUNT)]
        self.inventory: List[InventorySlot] = [
            InventorySlot() for _ in range(config.INVENTORY_ROWS * config.INVENTORY_COLS)
        ]
        self.selected_slot: int = 0
        self.break_target: Optional[Tuple[int, int]] = None
        self.break_progress: float = 0.0
        self.break_required_time: float = 0.0
        self.break_layer: str = "foreground"
        self.right_click_held: bool = False
        self.place_in_background: bool = False
        self.reset_breaking()
        self.update_tool_from_selection()

    def _reinit_surfaces(self, adjust_rect: bool = False) -> None:
        """Recharge les surfaces Pygame qui ne sont pas sauvegardees."""
        raw_image = load_texture("joueur.png", auto_scale=False)
        if raw_image.get_width() == 0:
            raise ValueError("joueur.png ne contient pas de pixels opaques.")
        aspect_ratio = raw_image.get_height() / raw_image.get_width()
        display_height = max(1, int(round(config.PLAYER_DESIRED_HEIGHT)))
        display_width = max(1, int(round(display_height / aspect_ratio)))
        self.image_right = pygame.transform.smoothscale(raw_image, (display_width, display_height))
        self.image_left = pygame.transform.flip(self.image_right, True, False)
        self.update_image()
        if adjust_rect:
            new_width, new_height = self.image.get_size()
            if isinstance(getattr(self, "rect", None), pygame.Rect):
                midbottom = self.rect.midbottom
                self.rect.width = new_width
                self.rect.height = new_height
                self.rect.midbottom = midbottom
            else:
                self.rect = pygame.Rect(0, 0, new_width, new_height)
        extra_width = self.image.get_width() - self.rect.width
        extra_height = self.image.get_height() - self.rect.height
        self.draw_offset = pygame.Vector2(extra_width / 2, extra_height)

    def update_image(self) -> None:
        self.image = self.image_right if self.facing_right else self.image_left

    def reset_breaking(self) -> None:
        self.break_target = None
        self.break_progress = 0.0
        self.break_required_time = 0.0

    def handle_input(self) -> None:
        keys = pygame.key.get_pressed()
        self.velocity.x = 0

        if keys[pygame.K_LEFT] or keys[pygame.K_q]:
            self.velocity.x = -self.move_speed
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.velocity.x = self.move_speed
        if self.velocity.x > 0:
            self.facing_right = True
        elif self.velocity.x < 0:
            self.facing_right = False
        if (keys[pygame.K_UP] or keys[pygame.K_z] or keys[pygame.K_SPACE]) and self.on_ground:
            self.velocity.y = self.jump_speed
        self.update_image()

    def set_tool(self, tool_name: str) -> None:
        if tool_name not in config.PLAYER_TOOL_ITEMS:
            return
        effective_tool = config.TOOL_ALIASES.get(tool_name, tool_name)
        if effective_tool != self.current_tool or tool_name != self.current_tool_item:
            self.current_tool = effective_tool
            self.current_tool_item = tool_name
            _debug(f"Outil actuel: {tool_name}")

    def select_slot(self, index: int) -> None:
        if 0 <= index < config.HOTBAR_SLOT_COUNT:
            if index != self.selected_slot:
                self.selected_slot = index
                _debug(f"Slot selectionne: {index + 1}")
            self.update_tool_from_selection()

    def toggle_place_mode(self) -> None:
        self.place_in_background = not self.place_in_background
        mode = "arriere-plan" if self.place_in_background else "avant-plan"
        _debug(f"Mode de pose: {mode}")

    def update_tool_from_selection(self) -> None:
        selected_item = self.get_selected_item_id()
        if selected_item in config.PLAYER_TOOL_ITEMS:
            self.set_tool(selected_item)
        elif selected_item is None and self.current_tool != config.DEFAULT_TOOL:
            self.set_tool(config.DEFAULT_TOOL)

    def get_selected_slot(self) -> InventorySlot:
        return self.hotbar[self.selected_slot]

    def get_selected_item_id(self) -> Optional[str]:
        slot = self.get_selected_slot()
        if slot.quantity <= 0:
            return None
        return slot.item_id

    def add_item(self, item_id: str, amount: int = 1) -> None:
        added = 0
        for _ in range(amount):
            slot = self._find_slot_for_item(item_id)
            if slot is None:
                _debug(f"Inventaire plein, impossible d'ajouter {item_id}.")
                break
            if slot.item_id is None:
                slot.item_id = item_id
                slot.quantity = 1
            else:
                slot.quantity += 1
            added += 1
        if added:
            total = self._count_item(item_id)
            _debug(f"Inventaire: {item_id} x{total}")

    def _find_slot_for_item(self, item_id: str) -> Optional[InventorySlot]:
        # Priorite 1: Stacker sur un slot existant (hotbar puis inventaire)
        for slot in self.hotbar:
            if slot.item_id == item_id:
                return slot
        for slot in self.inventory:
            if slot.item_id == item_id:
                return slot

        # Priorite 2: Trouver un slot vide (hotbar puis inventaire)
        for slot in self.hotbar:
            if slot.item_id is None or slot.quantity == 0:
                return slot
        for slot in self.inventory:
            if slot.item_id is None or slot.quantity == 0:
                return slot
        return None

    def _count_item(self, item_id: str) -> int:
        hotbar_count = sum(s.quantity for s in self.hotbar if s.item_id == item_id)
        inventory_count = sum(s.quantity for s in self.inventory if s.item_id == item_id)
        return hotbar_count + inventory_count

    def consume_selected_item(self, amount: int = 1) -> bool:
        slot = self.get_selected_slot()
        if slot.item_id in config.PLAYER_TOOL_ITEMS:
            return False
        if slot.quantity < amount:
            return False
        slot.quantity -= amount
        if slot.quantity == 0:
            slot.item_id = None
            self.update_tool_from_selection()
        return True

    def get_placeable_item(self) -> Optional[str]:
        item_id = self.get_selected_item_id()
        if item_id in PLACEABLE_ITEMS and item_id not in config.PLAYER_TOOL_ITEMS:
            return item_id
        return None

    def apply_gravity(self) -> None:
        self.velocity.y += self.gravity
        if self.velocity.y > 20:
            self.velocity.y = 20

    def move(self, solids: List[pygame.Rect]) -> None:
        # Horizontal move
        self.rect.x += int(self.velocity.x)
        for solid in solids:
            if self.rect.colliderect(solid):
                if self.velocity.x > 0:
                    self.rect.right = solid.left
                elif self.velocity.x < 0:
                    self.rect.left = solid.right

        # Vertical move
        self.rect.y += int(self.velocity.y)
        self.on_ground = False
        for solid in solids:
            if self.rect.colliderect(solid):
                if self.velocity.y > 0:
                    self.rect.bottom = solid.top
                    self.velocity.y = 0
                    self.on_ground = True
                elif self.velocity.y < 0:
                    self.rect.top = solid.bottom
                    self.velocity.y = 0

        # Keep the player inside the level bounds
        if self.rect.left < 0:
            self.rect.left = 0
        if self.rect.right > config.WORLD_PIXEL_WIDTH:
            self.rect.right = config.WORLD_PIXEL_WIDTH
        if self.rect.bottom > config.WORLD_PIXEL_HEIGHT:
            self.rect.bottom = config.WORLD_PIXEL_HEIGHT

    def __getstate__(self) -> dict:
        """Prepare l'objet Player pour la sauvegarde."""
        state = self.__dict__.copy()
        # Supprimer les attributs qui sont des surfaces Pygame
        # Ils seront recrees au chargement
        del state["image"]
        del state["image_right"]
        del state["image_left"]
        del state["draw_offset"]
        return state

    def __setstate__(self, state: dict) -> None:
        """Restaure l'objet Player apres le chargement."""
        # Restaurer les attributs sauvegardes
        self.__dict__.update(state)
        # Recreer les surfaces Pygame manquantes
        self._reinit_surfaces(adjust_rect=True)
