import math
from dataclasses import dataclass
from typing import Dict, Optional

import pygame

from . import config
from .assets import load_texture


@dataclass
class BlockType:
    id: str
    texture_name: str
    break_times: Dict[str, float]
    drop_tool: Optional[str]
    drop_item: Optional[str]
    solid: bool = True
    texture: Optional[pygame.Surface] = None

    def get_surface(self) -> pygame.Surface:
        if self.texture is None:
            self.texture = load_texture(self.texture_name)
        return self.texture

    def get_break_time(self, tool: str) -> float:
        return self.break_times.get(tool, self.break_times.get("default", math.inf))


@dataclass
class Block:
    block_type: BlockType
    damage_progress: float = 0.0
    layer: str = "foreground"
    solid_override: Optional[bool] = None

    @property
    def surface(self) -> pygame.Surface:
        return self.block_type.get_surface()

    @property
    def is_solid(self) -> bool:
        if self.solid_override is not None:
            return self.solid_override
        return self.layer == "foreground" and self.block_type.solid

    def reset_damage(self) -> None:
        self.damage_progress = 0.0

    def __getstate__(self) -> dict:
        """Prépare l'objet Block pour la sauvegarde (pickle)."""
        # Sauvegarder uniquement l'ID du BlockType, pas l'objet BlockType complet
        # car il contient des surfaces Pygame non-picklables.
        state = self.__dict__.copy()
        state['block_type_id'] = self.block_type.id
        del state['block_type']  # Supprimer l'objet BlockType réel
        return state

    def __setstate__(self, state: dict) -> None:
        """Restaure l'objet Block après le chargement (unpickle)."""
        # Si block_type est déjà un objet, la réhydratation a déjà eu lieu.
        if 'block_type_id' not in state:
            self.__dict__.update(state)
            return
        # Restaurer le BlockType à partir de BLOCK_LIBRARY en utilisant l'ID sauvegardé.
        self.block_type = BLOCK_LIBRARY[state['block_type_id']]
        del state['block_type_id']  # Nettoyer l'ID temporaire
        self.__dict__.update(state)



@dataclass
class InventorySlot:
    item_id: Optional[str] = None
    quantity: int = 0


BLOCK_LIBRARY: Dict[str, BlockType] = {}

PLACEABLE_ITEMS = {
    "bloc_de_terre": "dirt",
    "bloc_de_pierre": "stone",
    "bois": "wood",
    "feuille": "leaf",
    "planks": "planks",
    "table-de-craft": "crafting_table",
}

ITEM_LABELS = {
    "hand": "Main",
    "shovel": "Pelle",
    "pickaxe": "Pioche",
    "bloc_de_terre": "Terre",
    "bloc_de_pierre": "Pierre",
    "bois": "Bois",
    "feuille": "Feuille",
    "planks": "Planches",
    "table-de-craft": "Table de craft",
}

ICON_CACHE: Dict[str, pygame.Surface] = {}


def init_block_library() -> Dict[str, BlockType]:
    if BLOCK_LIBRARY:
        return BLOCK_LIBRARY

    BLOCK_LIBRARY.update(
        {
            "grass": BlockType(
                id="grass",
                texture_name="terre-herbe.png",
                break_times={"default": 1.6, "hand": 1.6, "shovel": 0.45},
                drop_tool=None,
                drop_item="bloc_de_terre",
            ),
            "dirt": BlockType(
                id="dirt",
                texture_name="terre.png",
                break_times={"default": 1.4, "hand": 1.4, "shovel": 0.4},
                drop_tool=None,
                drop_item="bloc_de_terre",
            ),
            "stone": BlockType(
                id="stone",
                texture_name="pierre.png",
                break_times={"default": 4.0, "pickaxe": 1.2},
                drop_tool="pickaxe",
                drop_item="bloc_de_pierre",
            ),
            "wood": BlockType(
                id="wood",
                texture_name="bois.png",
                break_times={"default": 2.5},
                drop_tool=None,
                drop_item="bois",
            ),
            "leaf": BlockType(
                id="leaf",
                texture_name="feuille.png",
                break_times={"default": 1.0},
                drop_tool=None,
                drop_item=None,
                solid=False,
            ),
            "planks": BlockType(
                id="planks",
                texture_name="planche.png",
                break_times={"default": 1.8},
                drop_tool=None,
                drop_item="planks",
            ),
            "crafting_table": BlockType(
                id="crafting_table",
                texture_name="table-de-craft.png",
                break_times={"default": 2.4},
                drop_tool=None,
                drop_item="table-de-craft",
            ),
        }
    )

    for block_type in BLOCK_LIBRARY.values():
        block_type.texture = load_texture(block_type.texture_name)

    return BLOCK_LIBRARY
