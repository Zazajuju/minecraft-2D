import json
from dataclasses import dataclass
from pathlib import Path

from . import config
from typing import Dict, List, Optional, Tuple

from .blocks import InventorySlot


@dataclass
class CraftingRecipe:
    id: str
    output_item: str
    output_quantity: int
    grid: List[List[Optional[str]]]  # always 3x3 after normalisation
    description: str


CRAFTING_RECIPES: List[CraftingRecipe] = []

def _debug(message: str) -> None:
    if config.DEBUG_LOGS:
        safe = message.encode("ascii", "replace").decode("ascii")
        print(safe)



def _normalize_recipe_grid(raw_grid: List[List[Optional[str]]]) -> List[List[Optional[str]]]:
    """Ensure the recipe grid is exactly 3x3, padding with None if required."""
    normalized: List[List[Optional[str]]] = []
    for row in raw_grid[:3]:
        padded = list(row[:3]) + [None] * (3 - len(row))
        normalized.append(padded[:3])
    while len(normalized) < 3:
        normalized.append([None, None, None])
    return normalized


def load_crafting_recipes() -> None:
    """Charge les recettes de craft depuis le fichier JSON."""
    global CRAFTING_RECIPES

    recipe_file = Path(__file__).resolve().parent / "crafting_recipes.json"

    try:
        with recipe_file.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:
        _debug(f"[crafting] Erreur lors du chargement des recettes: {exc}")
        CRAFTING_RECIPES = []
        return

    CRAFTING_RECIPES = []
    for recipe_data in data.get("recipes", []):
        recipe = CraftingRecipe(
            id=recipe_data["id"],
            output_item=recipe_data["output"]["item_id"],
            output_quantity=recipe_data["output"]["quantity"],
            grid=_normalize_recipe_grid(recipe_data.get("grid", [])),
            description=recipe_data.get("description", recipe_data["id"]),
        )
        CRAFTING_RECIPES.append(recipe)

    _debug(f"[crafting] {len(CRAFTING_RECIPES)} recettes de craft chargees")


def _recipe_alignment(
    grid: List[List[InventorySlot]],
    recipe: CraftingRecipe,
    size: int,
) -> Optional[Dict[Tuple[int, int], str]]:
    """Retourne un mapping craft (row,col) -> item si la recette correspond avec translation."""
    positions = [
        (row, col, item)
        for row in range(3)
        for col in range(3)
        if (item := recipe.grid[row][col]) is not None
    ]
    if not positions:
        return None

    min_row = min(row for row, _col, _item in positions)
    max_row = max(row for row, _col, _item in positions)
    min_col = min(col for _row, col, _item in positions)
    max_col = max(col for _row, col, _item in positions)

    relative: Dict[Tuple[int, int], str] = {
        (row - min_row, col - min_col): item for row, col, item in positions
    }
    height = max(r for r, _ in relative.keys()) + 1
    width = max(c for _r, c in relative.keys()) + 1

    if height > size or width > size:
        return None

    variations: List[Dict[Tuple[int, int], str]] = [relative]
    if width > 1:
        mirrored = {
            (rel_row, width - 1 - rel_col): item for (rel_row, rel_col), item in relative.items()
        }
        if mirrored != relative:
            variations.append(mirrored)

    for offset_row in range(size - height + 1):
        for offset_col in range(size - width + 1):
            for variant in variations:
                success = True
                for row in range(size):
                    for col in range(size):
                        slot = grid[row][col]
                        rel_row = row - offset_row
                        rel_col = col - offset_col
                        expected = variant.get((rel_row, rel_col))
                        if expected is None:
                            if slot.item_id is not None and slot.quantity > 0:
                                success = False
                                break
                        else:
                            if slot.item_id != expected or slot.quantity < 1:
                                success = False
                                break
                    if not success:
                        break
                if success:
                    return {
                        (offset_row + rel_row, offset_col + rel_col): item
                        for (rel_row, rel_col), item in variant.items()
                    }
    return None


def find_matching_recipe(
    grid: List[List[InventorySlot]],
    size: int,
) -> Optional[Tuple[CraftingRecipe, Dict[Tuple[int, int], str]]]:
    """Retourne la recette et le mapping des emplacements qui correspondent."""
    for recipe in CRAFTING_RECIPES:
        mapping = _recipe_alignment(grid, recipe, size)
        if mapping is not None:
            return recipe, mapping
    return None


def craft_item(
    player,
    grid: List[List[InventorySlot]],
    size: int,
) -> bool:
    """Essaie de crafter un item sur la base de la grille actuelle."""
    match = find_matching_recipe(grid, size)
    if match is None:
        _debug("[crafting] Aucune recette ne correspond a cette combinaison")
        return False

    recipe, mapping = match

    # Consommer les ingredients
    for (row, col), _ in mapping.items():
        slot = grid[row][col]
        slot.quantity -= 1
        if slot.quantity <= 0:
            slot.item_id = None

    # Ajouter le resultat
    player.add_item(recipe.output_item, recipe.output_quantity)
    _debug(f"[crafting] Craft reussi: {recipe.description}")
    return True
