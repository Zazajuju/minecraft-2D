from __future__ import annotations
import sys
import asyncio
import time
from typing import Dict, List, Optional, Tuple
import pygame
from game import config
from game.actions import attempt_place_block, update_block_breaking
from game.assets import IS_WEB
from game.blocks import Block, init_block_library, InventorySlot
from game.save_load import load_game, save_game
from game.entities import ItemEntity, update_item_entities, draw_item_entities
from game.camera import get_camera_offset
from game.game_state import start_new_game
from game.player import Player
from game.ui import (
    Button,
    draw_hotbar,
    draw_menu,
    draw_inventory_screen,
    draw_place_mode_button,
    draw_world,
    draw_confirmation_dialog,
    get_place_mode_button_rect,
    CRAFTING_GRID,
    get_inventory_icon,
)
from game.world import compute_solid_rects, get_block, tile_coords_from_world
from game.crafting import load_crafting_recipes, craft_item
from game.trees import update_saplings

def debug_log(message: str) -> None:
    if config.DEBUG_LOGS:
        safe = message.encode("ascii", "replace").decode("ascii")
        print(safe)



def is_near_crafting_table(player: Player, tiles: List[List[Dict[str, Optional[Block]]]]) -> bool:
    center = pygame.Vector2(player.rect.centerx, player.rect.centery)
    tile_x, tile_y = tile_coords_from_world(center)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            tx = tile_x + dx
            ty = tile_y + dy
            for layer in ("foreground", "background"):
                block = get_block(tiles, tx, ty, layer)
                if block and block.block_type.id == "crafting_table":
                    return True
    return False
def build_menu_buttons() -> List[Button]:
    button_width = 320
    button_height = 70
    button_x = (config.SCREEN_WIDTH - button_width) // 2
    start_y = config.SCREEN_HEIGHT // 2
    return [
        Button("Nouvelle partie", pygame.Rect(button_x, start_y, button_width, button_height), True),
        Button(
            "Charger partie",
            pygame.Rect(button_x, start_y + button_height + 20, button_width, button_height),
            True,
        ),
    ]
async def main() -> None:
    pygame.init()
    pygame.display.set_caption("Minecraft 2D")
    screen = pygame.display.set_mode((config.SCREEN_WIDTH, config.SCREEN_HEIGHT))
    clock = pygame.time.Clock()
    pygame.font.init()
    hotbar_font = pygame.font.Font(None, 28)
    hotbar_small_font = pygame.font.Font(None, 22)
    menu_title_font = pygame.font.Font(None, 84)
    menu_button_font = pygame.font.Font(None, 42)
    debug_font = pygame.font.Font(None, 20)
    block_library = init_block_library()
    load_crafting_recipes()  # Initialiser les recettes
    buttons = build_menu_buttons()
    player: Optional[Player] = None
    tiles: Optional[List[List[Dict[str, Optional[Block]]]]] = None
    game_state = config.STATE_MENU
    held_item = InventorySlot()
    item_entities: List[ItemEntity] = []
    # Suivi manuel de l'etat de la souris pour la compatibilite web
    left_mouse_pressed = False
    right_mouse_pressed = False
    current_mouse_pos = (0, 0)
    left_click_just_released = False  # [OK] Pour detecter le moment du relachement
    # Debug messages pour affichage a l'ecran
    debug_messages = []
    # Boutons de confirmation pour nouvelle partie
    confirm_new_game_button = Button("Oui", pygame.Rect(0, 0, 120, 60), True)
    cancel_new_game_button = Button("Non", pygame.Rect(0, 0, 120, 60), True)
    confirm_new_game_button.rect.center = (config.SCREEN_WIDTH // 2 - 100, config.SCREEN_HEIGHT // 2 + 100)
    cancel_new_game_button.rect.center = (config.SCREEN_WIDTH // 2 + 100, config.SCREEN_HEIGHT // 2 + 100)
    while True:
        if IS_WEB:
            dt = clock.get_time() / 1000.0
            if dt <= 0:  # [WARN]  Sur web, dt peut etre 0, on force un minimum
                dt = 1.0 / config.TARGET_FPS
        else:
            dt = clock.tick(config.TARGET_FPS) / 1000.0
        dt = min(0.1, dt)
        if player and tiles and game_state in (config.STATE_PLAYING, config.STATE_INVENTORY):
            update_item_entities(item_entities, dt, tiles, player.rect, player)
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                if player and tiles:
                    await save_game(player, tiles)
                pygame.quit()
                sys.exit()
            # Mettre a jour la position de la souris en fonction des evenements pour meilleure compatibilite web
            if hasattr(event, 'pos'):
                current_mouse_pos = event.pos
            # Mettre a jour l'etat de la souris en fonction des evenements
            if event.type == pygame.MOUSEBUTTONDOWN:
                current_mouse_pos = event.pos
                if event.button == 1:
                    left_mouse_pressed = True
                    left_click_just_released = False
                    debug_log(f"[OK] MOUSEBUTTONDOWN LEFT @ {event.pos}")
                if event.button == 3:
                    right_mouse_pressed = True
                    debug_log(f"[OK] MOUSEBUTTONDOWN RIGHT @ {event.pos}")
            elif event.type == pygame.MOUSEBUTTONUP:
                current_mouse_pos = event.pos
                if event.button == 1:
                    left_mouse_pressed = False
                    left_click_just_released = True
                    debug_log(f"[OK] MOUSEBUTTONUP LEFT @ {event.pos}")
                if event.button == 3:
                    right_mouse_pressed = False
                    debug_log(f"[OK] MOUSEBUTTONUP RIGHT @ {event.pos}")
                    if player:
                        player.right_click_held = False
            # --- Gestion des entrees par etat ---
            if game_state == config.STATE_MENU:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_pos = pygame.mouse.get_pos()
                    for idx, button in enumerate(buttons):
                        if button.rect.collidepoint(mouse_pos) and button.enabled:
                            if idx == 0:  # Nouvelle partie
                                game_state = config.STATE_CONFIRM_NEW_GAME
                            elif idx == 1:  # Charger partie
                                loaded_data = await load_game(block_library)
                                if loaded_data:
                                    player, tiles = loaded_data
                                    item_entities.clear()
                                    held_item.item_id = None
                                    held_item.quantity = 0
                                    CRAFTING_GRID.clear()
                                    CRAFTING_GRID.set_size(2, player)
                                    game_state = config.STATE_PLAYING
                            break  # Sortir de la boucle des boutons
            elif game_state == config.STATE_CONFIRM_NEW_GAME:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_pos = pygame.mouse.get_pos()
                    if confirm_new_game_button.rect.collidepoint(mouse_pos):
                        # Confirmer = creer nouvelle partie
                        player, tiles = start_new_game(block_library)
                        item_entities.clear()
                        held_item.item_id = None
                        held_item.quantity = 0
                        CRAFTING_GRID.clear()
                        CRAFTING_GRID.set_size(2, player)
                        game_state = config.STATE_PLAYING
                    elif cancel_new_game_button.rect.collidepoint(mouse_pos):
                        # Annuler = revenir au menu
                        game_state = config.STATE_MENU
            elif game_state == config.STATE_PLAYING and player:
                if event.type == pygame.KEYDOWN:
                    if event.key in config.HOTBAR_SLOT_KEYS:
                        player.select_slot(config.HOTBAR_SLOT_KEYS[event.key])
                    elif event.key == pygame.K_e:
                        desired_size = 3 if tiles and is_near_crafting_table(player, tiles) else 2
                        CRAFTING_GRID.set_size(desired_size, player)
                        game_state = config.STATE_INVENTORY
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    place_button_rect = get_place_mode_button_rect()
                    if place_button_rect.collidepoint(event.pos):
                        player.toggle_place_mode()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                    camera_offset = get_camera_offset(player.rect, player.draw_offset, player.image.get_size())
                    attempt_place_block(player, tiles, camera_offset, event.pos)
            elif game_state == config.STATE_INVENTORY and player:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_e:
                    if held_item.item_id and held_item.quantity > 0:
                        before = player._count_item(held_item.item_id)
                        player.add_item(held_item.item_id, held_item.quantity)
                        after = player._count_item(held_item.item_id)
                        moved = after - before
                        if moved >= held_item.quantity:
                            held_item.item_id = None
                            held_item.quantity = 0
                            player.update_tool_from_selection()
                        else:
                            held_item.quantity -= moved
                            debug_log("[WARN]  Inventaire plein : liberez un emplacement avant de quitter.")
                            continue
                    game_state = config.STATE_PLAYING
                # La logique de clic sur le bouton de sauvegarde est deplacee apres le rendu
                # pour utiliser le rect du bouton qui vient d'etre dessine.
                # L'evenement sera reutilise la-bas.
        if game_state == config.STATE_MENU:
            # --- Rendu (Menu) ---
            current_mouse_pos = pygame.mouse.get_pos()
            mouse_pos = current_mouse_pos
            hovered_button: Optional[int] = None
            for idx, button in enumerate(buttons):
                if button.rect.collidepoint(mouse_pos):
                    hovered_button = idx
                    break
            draw_menu(screen, menu_title_font, menu_button_font, buttons, hovered_button)
        elif game_state == config.STATE_CONFIRM_NEW_GAME:
            # --- Rendu (Confirmation Nouvelle Partie) ---
            draw_menu(screen, menu_title_font, menu_button_font, buttons, None)
            # Determiner quel bouton est survole
            current_mouse_pos = pygame.mouse.get_pos()
            hovered_confirm: Optional[int] = None
            if confirm_new_game_button.rect.collidepoint(current_mouse_pos):
                hovered_confirm = 0
            elif cancel_new_game_button.rect.collidepoint(current_mouse_pos):
                hovered_confirm = 1
            draw_confirmation_dialog(screen, menu_title_font, menu_button_font, confirm_new_game_button, cancel_new_game_button, hovered_confirm)
        elif game_state == config.STATE_PLAYING and player and tiles:
            # --- Logique de mise a jour (Jeu) ---
            # On verifie que l'etat n'a pas change apres la gestion des entrees
            if game_state != config.STATE_PLAYING:
                continue
            # Mettre a jour la position de la souris pour chaque frame
            current_mouse_pos = pygame.mouse.get_pos()
            player.handle_input()
            player.apply_gravity()
            solids = compute_solid_rects(tiles)
            player.move(solids)
            update_saplings(tiles, block_library, time.time())
            camera_offset = get_camera_offset(player.rect, player.draw_offset, player.image.get_size())
            # [OK] Sur web, COMPLEMENTER les evenements avec get_pressed() 
            # (au lieu de les override)
            if IS_WEB:
                mouse_buttons = pygame.mouse.get_pressed(3)  # Retourne (left, middle, right)
                # Si get_pressed() dit que c'est pas presse ET qu'on a pas recu d'evenement UP recemment,
                # c'est un probleme - on force la mise a jour
                if not mouse_buttons[0] and left_mouse_pressed and not left_click_just_released:
                    debug_log("[WARN]  CORRECTION WEB: get_pressed dit pas presse mais etat dit presse")
                    left_mouse_pressed = mouse_buttons[0]
            # [OK] Creer une nouvelle liste de debug POUR CETTE FRAME
            frame_debug = []
            # Etat du clic
            if left_mouse_pressed:
                frame_debug.append(f"LEFT_HELD (progress: {player.break_progress:.2f}s), dt={dt:.4f}")
            else:
                if left_click_just_released:
                    frame_debug.append("LEFT_RELEASED (just now)")
                    left_click_just_released = False
                else:
                    frame_debug.append("LEFT_RELEASED")
            # Appeler le breaking avec les nouveaux messages
            update_block_breaking(player, tiles, item_entities, camera_offset, dt, left_mouse_pressed, right_mouse_pressed, current_mouse_pos, frame_debug)
            # Garder la liste courte (max 8 messages)
            debug_messages = frame_debug[-8:]
            # --- Rendu (Jeu) ---
            screen.fill((135, 206, 235))
            draw_world(screen, tiles, camera_offset)
            draw_item_entities(screen, item_entities, camera_offset, get_inventory_icon)
            draw_place_mode_button(screen, player, hotbar_small_font)
            player_pos_x = player.rect.x - camera_offset.x - player.draw_offset.x
            player_pos_y = player.rect.y - camera_offset.y - player.draw_offset.y
            screen.blit(player.image, (int(player_pos_x), int(player_pos_y)))
            draw_hotbar(screen, player, hotbar_font, hotbar_small_font)
        elif game_state == config.STATE_INVENTORY and player and tiles:
            # --- Rendu (Inventaire) et logique de clic UI ---
            camera_offset = get_camera_offset(player.rect, player.draw_offset, player.image.get_size())
            screen.fill((135, 206, 235))
            draw_world(screen, tiles, camera_offset)
            player_pos_x = player.rect.x - camera_offset.x - player.draw_offset.x
            player_pos_y = player.rect.y - camera_offset.y - player.draw_offset.y
            screen.blit(player.image, (int(player_pos_x), int(player_pos_y)))
            (
                save_button,
                inv_add_buttons,
                craft_remove_buttons,
                inventory_slot_rects,
                hotbar_slot_rects,
            ) = draw_inventory_screen(screen, player, hotbar_font, hotbar_small_font)

            if held_item.item_id and held_item.quantity > 0:
                icon_surface = get_inventory_icon(held_item.item_id)
                mouse_x, mouse_y = pygame.mouse.get_pos()
                if icon_surface:
                    icon_pos = (
                        mouse_x - icon_surface.get_width() // 2,
                        mouse_y - icon_surface.get_height() // 2,
                    )
                    screen.blit(icon_surface, icon_pos)
                    qty_anchor = (
                        icon_pos[0] + icon_surface.get_width(),
                        icon_pos[1] + icon_surface.get_height(),
                    )
                else:
                    qty_anchor = (mouse_x + 12, mouse_y + 12)
                qty_surface = hotbar_small_font.render(str(held_item.quantity), True, (255, 255, 255))
                qty_rect = qty_surface.get_rect(bottomright=qty_anchor)
                screen.blit(qty_surface, qty_rect)
            # On re-utilise la liste d'evenements pour verifier les clics sur l'UI qui vient d'etre dessinee.
            # C'est la seule exception ou l'on parcourt les evenements une seconde fois,
            # car la position du bouton n'est connue qu'apres le rendu.

            def handle_inventory_slot_click(slot: InventorySlot, is_hotbar: bool) -> None:
                nonlocal held_item
                if held_item.item_id is None or held_item.quantity <= 0:
                    if slot.item_id and slot.quantity > 0:
                        held_item.item_id = slot.item_id
                        held_item.quantity = slot.quantity
                        slot.item_id = None
                        slot.quantity = 0
                        debug_log("[OK] Objet pris en main.")
                        if is_hotbar:
                            player.update_tool_from_selection()
                else:
                    if slot.item_id is None or slot.quantity == 0:
                        slot.item_id = held_item.item_id
                        slot.quantity = held_item.quantity
                        held_item.item_id = None
                        held_item.quantity = 0
                        debug_log("[OK] Objet depose.")
                    elif (
                        slot.item_id == held_item.item_id
                        and slot.item_id not in config.PLAYER_TOOL_ITEMS
                    ):
                        slot.quantity += held_item.quantity
                        held_item.item_id = None
                        held_item.quantity = 0
                        debug_log("[OK] Pile d'objets fusionnee.")
                    else:
                        slot.item_id, held_item.item_id = held_item.item_id, slot.item_id
                        slot.quantity, held_item.quantity = held_item.quantity, slot.quantity
                        debug_log("[SWAP] Objets echanges.")
                    if is_hotbar:
                        player.update_tool_from_selection()

            def handle_crafting_slot_click(i: int, j: int) -> None:
                nonlocal held_item
                slot = CRAFTING_GRID.slots[i][j]
                if held_item.item_id is None or held_item.quantity <= 0:
                    if slot.item_id and slot.quantity > 0:
                        held_item.item_id = slot.item_id
                        held_item.quantity = slot.quantity
                        slot.item_id = None
                        slot.quantity = 0
                        debug_log("[OK] Objet pris depuis la table de craft.")
                else:
                    if slot.item_id is None or slot.quantity == 0:
                        slot.item_id = held_item.item_id
                        slot.quantity = held_item.quantity
                        held_item.item_id = None
                        held_item.quantity = 0
                        debug_log("[OK] Objet pose dans la table de craft.")
                    elif (
                        slot.item_id == held_item.item_id
                        and slot.item_id not in config.PLAYER_TOOL_ITEMS
                    ):
                        slot.quantity += held_item.quantity
                        held_item.item_id = None
                        held_item.quantity = 0
                        debug_log("[OK] Pile fusionnee sur la table de craft.")
                    else:
                        slot.item_id, held_item.item_id = held_item.item_id, slot.item_id
                        slot.quantity, held_item.quantity = held_item.quantity, slot.quantity
                        debug_log("[SWAP] Objets echanges dans la table de craft.")

            for event in events:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    # Clic sur les boutons "+" de l'inventaire (ajouter au craft)
                    button_clicked = False
                    for slot_idx, plus_button in inv_add_buttons.items():
                        if plus_button.collidepoint(event.pos):
                            # Determiner si c'est un slot d'inventaire ou hotbar
                            inv_size = config.INVENTORY_ROWS * config.INVENTORY_COLS
                            if slot_idx < inv_size:
                                # Slot d'inventaire
                                source_slot = player.inventory[slot_idx]
                            else:
                                # Hotbar
                                hotbar_idx = slot_idx - inv_size
                                source_slot = player.hotbar[hotbar_idx]
                            # Si la source a un item, trouver le premier slot vide du craft
                            if source_slot.item_id and source_slot.quantity > 0:
                                found_empty_slot = False
                                for i in range(CRAFTING_GRID.size):
                                    for j in range(CRAFTING_GRID.size):
                                        craft_slot = CRAFTING_GRID.slots[i][j]
                                        if craft_slot.item_id is None or craft_slot.quantity == 0:
                                            craft_slot.item_id = source_slot.item_id
                                            craft_slot.quantity = 1
                                            source_slot.quantity -= 1
                                            if source_slot.quantity <= 0:
                                                source_slot.item_id = None
                                            debug_log(f"[OK] Item ajoute au craft!")
                                            found_empty_slot = True
                                            break
                                    if found_empty_slot:
                                        break
                                if not found_empty_slot:
                                    debug_log("[X] Aucun slot vide dans la grille de craft!")
                            button_clicked = True
                            break
                    if not button_clicked:
                        # Clic sur les boutons "-" du craft (retirer du craft)
                        for (craft_i, craft_j), minus_button in craft_remove_buttons.items():
                            if minus_button.collidepoint(event.pos):
                                craft_slot = CRAFTING_GRID.slots[craft_i][craft_j]
                                if craft_slot.item_id and craft_slot.quantity > 0:
                                    # Essayer d'ajouter a un slot existant de l'inventaire
                                    added = False
                                    # Chercher d'abord dans l'inventaire
                                    for inv_slot in player.inventory:
                                        if inv_slot.item_id == craft_slot.item_id and inv_slot.quantity < 64:
                                            inv_slot.quantity += 1
                                            craft_slot.quantity -= 1
                                            if craft_slot.quantity <= 0:
                                                craft_slot.item_id = None
                                            added = True
                                            debug_log(f"[OK] Item retire du craft!")
                                            break
                                    # Si pas trouve, chercher dans la hotbar
                                    if not added:
                                        for hotbar_slot in player.hotbar:
                                            if hotbar_slot.item_id == craft_slot.item_id and hotbar_slot.quantity < 64:
                                                hotbar_slot.quantity += 1
                                                craft_slot.quantity -= 1
                                                if craft_slot.quantity <= 0:
                                                    craft_slot.item_id = None
                                                added = True
                                                debug_log(f"[OK] Item retire du craft!")
                                                break
                                    # Si toujours pas ajoute, chercher un slot vide
                                    if not added:
                                        for inv_slot in player.inventory:
                                            if inv_slot.item_id is None:
                                                inv_slot.item_id = craft_slot.item_id
                                                inv_slot.quantity = craft_slot.quantity
                                                craft_slot.item_id = None
                                                craft_slot.quantity = 0
                                                added = True
                                                debug_log(f"[OK] Item retire du craft!")
                                                break
                                        if not added:
                                            for hotbar_slot in player.hotbar:
                                                if hotbar_slot.item_id is None:
                                                    hotbar_slot.item_id = craft_slot.item_id
                                                    hotbar_slot.quantity = craft_slot.quantity
                                                    craft_slot.item_id = None
                                                    craft_slot.quantity = 0
                                                    added = True
                                                    debug_log(f"[OK] Item retire du craft!")
                                                    break
                                button_clicked = True
                                break
                    if not button_clicked:
                        for slot_idx, rect in inventory_slot_rects.items():
                            if rect.collidepoint(event.pos):
                                handle_inventory_slot_click(player.inventory[slot_idx], False)
                                button_clicked = True
                                break
                    if not button_clicked:
                        for slot_idx, rect in hotbar_slot_rects.items():
                            if rect.collidepoint(event.pos):
                                handle_inventory_slot_click(player.hotbar[slot_idx], True)
                                button_clicked = True
                                break
                    if not button_clicked:
                        for i in range(CRAFTING_GRID.size):
                            for j in range(CRAFTING_GRID.size):
                                rect = CRAFTING_GRID.rects[i][j]
                                if rect and rect.collidepoint(event.pos):
                                    handle_crafting_slot_click(i, j)
                                    button_clicked = True
                                    break
                            if button_clicked:
                                break
                    if not button_clicked:
                        # Clic sur le bouton Crafter
                        if CRAFTING_GRID.craft_button_rect.collidepoint(event.pos):
                            craft_item(player, CRAFTING_GRID.slots, CRAFTING_GRID.size)
                        # Clic sur le bouton Sauvegarder
                        elif save_button.rect.collidepoint(event.pos):
                            await save_game(player, tiles)
                            debug_log("Partie sauvegardee depuis l'inventaire !")
                            game_state = config.STATE_PLAYING
        pygame.display.flip()
        await asyncio.sleep(0)
if __name__ == "__main__":
    asyncio.run(main())
