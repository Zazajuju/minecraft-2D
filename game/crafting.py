import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

from .blocks import InventorySlot


@dataclass
class CraftingRecipe:
    id: str
    output_item: str
    output_quantity: int
    grid: List[List[Optional[str]]]  # 2x2 grid of item IDs or None
    description: str


CRAFTING_RECIPES: List[CraftingRecipe] = []


def load_crafting_recipes() -> None:
    """Charge les recettes de craft depuis le fichier JSON."""
    global CRAFTING_RECIPES
    
    recipe_file = Path(__file__).resolve().parent / "crafting_recipes.json"
    
    try:
        with open(recipe_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        CRAFTING_RECIPES = []
        for recipe_data in data.get("recipes", []):
            recipe = CraftingRecipe(
                id=recipe_data["id"],
                output_item=recipe_data["output"]["item_id"],
                output_quantity=recipe_data["output"]["quantity"],
                grid=recipe_data["grid"],
                description=recipe_data["description"],
            )
            CRAFTING_RECIPES.append(recipe)
        
        print(f"✅ {len(CRAFTING_RECIPES)} recettes de craft chargées")
    except Exception as e:
        print(f"❌ Erreur lors du chargement des recettes: {e}")


def check_recipe_match(
    grid: List[List[Optional[InventorySlot]]],
    recipe: CraftingRecipe
) -> bool:
    """
    Vérifie si le contenu du grid de craft correspond à une recette.
    
    Args:
        grid: Grid 2x2 du crafting (InventorySlot objects)
        recipe: Recette à vérifier
    
    Returns:
        True si la recette correspond, False sinon
    """
    # Normalize recipe grid to 2x2
    recipe_grid_2x2 = [
        [recipe.grid[i][j] if j < len(recipe.grid[i]) else None for j in range(2)]
        for i in range(2)
    ]
    
    # Vérifier chaque slot du grid de craft
    for i in range(2):
        for j in range(2):
            craft_slot = grid[i][j]
            recipe_item = recipe_grid_2x2[i][j]
            
            if recipe_item is None:
                # La recette n'a rien ici, donc le slot doit être vide
                if craft_slot.item_id is not None and craft_slot.quantity > 0:
                    return False
            else:
                # La recette a quelque chose ici
                if craft_slot.item_id != recipe_item or craft_slot.quantity < 1:
                    return False
    
    return True


def find_matching_recipe(
    grid: List[List[Optional[InventorySlot]]]
) -> Optional[CraftingRecipe]:
    """
    Trouve la recette correspondant au grid de craft.
    
    Args:
        grid: Grid 2x2 du crafting
    
    Returns:
        La recette trouvée ou None
    """
    for recipe in CRAFTING_RECIPES:
        if check_recipe_match(grid, recipe):
            return recipe
    
    return None



def craft_item(
    player,
    grid: List[List[Optional[InventorySlot]]]
) -> bool:
    """
    Essaie de crafter un item basé sur le grid actuel.
    
    Args:
        player: L'objet Player
        grid: Grid 2x2 du crafting
    
    Returns:
        True si le craft a réussi, False sinon
    """
    recipe = find_matching_recipe(grid)
    
    if recipe is None:
        print("❌ Aucune recette ne correspond à cette combinaison")
        return False
    
    # Consommer les items
    for i in range(2):
        for j in range(2):
            slot = grid[i][j]
            recipe_item = recipe.grid[i][j] if i < len(recipe.grid) and j < len(recipe.grid[i]) else None
            
            if recipe_item is not None:
                slot.quantity -= 1
                if slot.quantity <= 0:
                    slot.item_id = None
    
    # Ajouter le résultat à l'inventaire
    player.add_item(recipe.output_item, recipe.output_quantity)
    
    print(f"✅ Craft réussi: {recipe.description}")
    return True