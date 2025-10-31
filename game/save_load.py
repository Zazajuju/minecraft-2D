import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import base64

from .assets import IS_WEB
from .blocks import Block, BlockType, BLOCK_LIBRARY
from .player import Player

if IS_WEB:
    # Importe les fonctions spécifiques au navigateur pour accéder au localStorage
    from platform import window

SAVE_DIR = Path(__file__).resolve().parent.parent / "save"
SAVE_FILE_PATH = SAVE_DIR / "world.dat"


def ensure_save_dir_exists():
    """Crée le dossier de sauvegarde s'il n'existe pas."""
    SAVE_DIR.mkdir(exist_ok=True)


async def save_game_web(player: Player, tiles: List[List[Dict]]):
    """Sauvegarde l'état du jeu dans le localStorage du navigateur."""
    game_data = {"player": player, "tiles": tiles}
    try:
        data_bytes = pickle.dumps(game_data)
        data_str = base64.b64encode(data_bytes).decode("utf-8")
        window.localStorage.setItem("minecraft2D_save", data_str)
        print("Partie sauvegardée dans le navigateur !")
    except Exception as e:
        print(f"Erreur lors de la sauvegarde web: {e}")


async def save_game(player: Player, tiles: List[List[Dict]]):
    """Sauvegarde l'état du joueur et du monde dans un fichier."""
    if IS_WEB:
        await save_game_web(player, tiles)
        return

    ensure_save_dir_exists()
    game_data = {"player": player, "tiles": tiles}
    try:
        with open(SAVE_FILE_PATH, "wb") as f:
            pickle.dump(game_data, f)
        print(f"Partie sauvegardée dans le fichier {SAVE_FILE_PATH}")
    except Exception as e:
        print(f"Erreur lors de la sauvegarde de la partie: {e}")


async def load_game_web() -> Optional[Tuple[Player, List[List[Dict]]]]:
    """Charge l'état du jeu depuis le localStorage du navigateur."""
    try:
        data_str = window.localStorage.getItem("minecraft2D_save")
        if not data_str:
            print("Aucune sauvegarde web trouvée.")
            return None
        data_bytes = base64.b64decode(data_str)
        game_data = pickle.loads(data_bytes)

        # Réhydratation des objets pour la version web
        player: Player = game_data["player"]
        player.__setstate__(player.__getstate__())
        tiles: List[List[Dict]] = game_data["tiles"]
        for row in tiles:
            for cell in row:
                for block in [cell.get("foreground"), cell.get("background")]:
                    if block:
                        block.__setstate__(block.__getstate__())
        print("Partie chargée depuis le navigateur !")
        return game_data["player"], game_data["tiles"]
    except Exception as e:
        print(f"Erreur lors du chargement web: {e}")
        return None


async def load_game(
    block_library: Dict[str, BlockType]
) -> Optional[Tuple[Player, List[List[Dict]]]]:
    """Charge l'état du joueur et du monde depuis un fichier."""
    if IS_WEB:
        return await load_game_web()  # La block_library est globale et déjà initialisée

    if not SAVE_FILE_PATH.exists():
        print("Aucune sauvegarde trouvée.")
        return None

    try:
        with open(SAVE_FILE_PATH, "rb") as f:
            game_data = pickle.load(f)
        
        # Réhydratation des objets pour la version locale
        player: Player = game_data["player"]
        player.__setstate__(player.__getstate__())
        tiles: List[List[Dict]] = game_data["tiles"]
        for row in tiles:
            for cell in row:
                for block in [cell.get("foreground"), cell.get("background")]:
                    if block:
                        block.__setstate__(block.__getstate__())
        print(f"Partie chargée depuis {SAVE_FILE_PATH}")
        return game_data["player"], game_data["tiles"]
    except Exception as e:
        print(f"Erreur lors du chargement de la partie: {e}")
        return None
