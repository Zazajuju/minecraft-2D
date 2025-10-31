import math
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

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
    drop_chance: Optional[float] = None

    def get_surface(self) -> pygame.Surface:
        if self.texture is None:
            self.texture = load_texture(self.texture_name)
        return self.texture

    def get_break_time(self, tool: str) -> float:
        if tool in self.break_times:
            return self.break_times[tool]
        alias = config.TOOL_ALIASES.get(tool)
        if alias and alias in self.break_times:
            return self.break_times[alias]
        return self.break_times.get("default", math.inf)


@dataclass
class Block:
    block_type: BlockType
    damage_progress: float = 0.0
    layer: str = "foreground"
    solid_override: Optional[bool] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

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
        """Prepare l'objet Block pour la sauvegarde (pickle)."""
        # Sauvegarder uniquement l'ID du BlockType, pas l'objet BlockType complet
        # car il contient des surfaces Pygame non-picklables.
        state = self.__dict__.copy()
        state['block_type_id'] = self.block_type.id
        del state['block_type']  # Supprimer l'objet BlockType reel
        return state

    def __setstate__(self, state: dict) -> None:
        """Restaure l'objet Block apres le chargement (unpickle)."""
        # Si block_type est deja un objet, la rehydratation a deja eu lieu.
        if 'block_type_id' not in state:
            if 'metadata' not in state:
                state['metadata'] = {}
            self.__dict__.update(state)
            return
        # Restaurer le BlockType a partir de BLOCK_LIBRARY en utilisant l'ID sauvegarde.
        self.block_type = BLOCK_LIBRARY[state['block_type_id']]
        del state['block_type_id']  # Nettoyer l'ID temporaire
        if 'metadata' not in state:
            state['metadata'] = {}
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
    "pousse-arbre": "sapling",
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
    "pioche_bois": "Pioche en bois",
    "pioche_pierre": "Pioche en pierre",
    "hache_bois": "Hache en bois",
    "hache_pierre": "Hache en pierre",
    "baton": "Baton",
    "pousse-arbre": "Pousse d'arbre",
    "bedrock": "Bedrock",
}

ITEM_TEXTURES = {
    "pioche_bois": "pioche-bois.png",
    "pioche_pierre": "pioche-pierre.png",
    "hache_bois": "hache-bois.png",
    "hache_pierre": "hache-pierre.png",
    "baton": "baton.png",
    "pousse-arbre": "pousse-arbre.png",
}

ICON_CACHE: Dict[str, pygame.Surface] = {}


def get_icon_surface(item_id: str) -> Optional[pygame.Surface]:
    if item_id in ICON_CACHE:
        return ICON_CACHE[item_id]

    if item_id in PLACEABLE_ITEMS:
        block_type_key = PLACEABLE_ITEMS[item_id]
        block_type = BLOCK_LIBRARY.get(block_type_key)
        if block_type:
            ICON_CACHE[item_id] = block_type.get_surface()
            return ICON_CACHE[item_id]

    texture_name = ITEM_TEXTURES.get(item_id)
    if texture_name:
        ICON_CACHE[item_id] = load_texture(texture_name)
        return ICON_CACHE[item_id]

    return None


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
                break_times={
                    "default": 4.0,
                    "pickaxe": 1.2,
                    "pioche_bois": 2.5,
                    "pioche_pierre": 1.2,
                },
                drop_tool="pickaxe",
                drop_item="bloc_de_pierre",
            ),
            "wood": BlockType(
                id="wood",
                texture_name="bois.png",
                break_times={"default": 2.5, "hache_bois": 1.4, "hache_pierre": 0.8},
                drop_tool=None,
                drop_item="bois",
            ),
            "leaf": BlockType(
                id="leaf",
                texture_name="feuille.png",
                break_times={"default": 1.0, "hache_bois": 0.6, "hache_pierre": 0.4},
                drop_tool=None,
                drop_item="pousse-arbre",
                solid=False,
                drop_chance=0.35,
            ),
            "sapling": BlockType(
                id="sapling",
                texture_name="pousse-arbre.png",
                break_times={"default": 0.5, "hand": 0.5, "hache_bois": 0.4, "hache_pierre": 0.3},
                drop_tool=None,
                drop_item="pousse-arbre",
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
            "bedrock": BlockType(
                id="bedrock",
                texture_name="bedrock.png",
                break_times={},
                drop_tool=None,
                drop_item=None,
            ),
        }
    )

    for block_type in BLOCK_LIBRARY.values():
        block_type.texture = load_texture(block_type.texture_name)

    return BLOCK_LIBRARY
