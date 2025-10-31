from __future__ import annotations

import sys
import asyncio
from typing import Dict, List, Optional, Tuple

import pygame

from game import config
from game.actions import attempt_place_block, update_block_breaking
from game.assets import IS_WEB
from game.blocks import Block, init_block_library, InventorySlot
from game.save_load import load_game, save_game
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
)
from game.world import compute_solid_rects
from game.crafting import load_crafting_recipes, craft_item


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

    # Suivi manuel de l'état de la souris pour la compatibilité web
    left_mouse_pressed = False
    right_mouse_pressed = False
    current_mouse_pos = (0, 0)
    left_click_just_released = False  # ✅ Pour détecter le moment du relâchement
    
    # Debug messages pour affichage à l'écran
    debug_messages = []
    
    # Boutons de confirmation pour nouvelle partie
    confirm_new_game_button = Button("Oui", pygame.Rect(0, 0, 120, 60), True)
    cancel_new_game_button = Button("Non", pygame.Rect(0, 0, 120, 60), True)
    confirm_new_game_button.rect.center = (config.SCREEN_WIDTH // 2 - 100, config.SCREEN_HEIGHT // 2 + 100)
    cancel_new_game_button.rect.center = (config.SCREEN_WIDTH // 2 + 100, config.SCREEN_HEIGHT // 2 + 100)

    while True:
        if IS_WEB:
            dt = clock.get_time() / 1000.0
            if dt <= 0:  # ⚠️ Sur web, dt peut être 0, on force un minimum
                dt = 1.0 / config.TARGET_FPS
        else:
            dt = clock.tick(config.TARGET_FPS) / 1000.0
        dt = min(0.1, dt)

        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                if player and tiles:
                    await save_game(player, tiles)
                pygame.quit()
                sys.exit()
            
            # Mettre à jour la position de la souris en fonction des événements pour meilleure compatibilité web
            if hasattr(event, 'pos'):
                current_mouse_pos = event.pos
            
            # Mettre à jour l'état de la souris en fonction des événements
            if event.type == pygame.MOUSEBUTTONDOWN:
                current_mouse_pos = event.pos
                if event.button == 1:
                    left_mouse_pressed = True
                    left_click_just_released = False
                    print(f"✓ MOUSEBUTTONDOWN LEFT @ {event.pos}")
                if event.button == 3:
                    right_mouse_pressed = True
                    print(f"✓ MOUSEBUTTONDOWN RIGHT @ {event.pos}")
            elif event.type == pygame.MOUSEBUTTONUP:
                current_mouse_pos = event.pos
                if event.button == 1:
                    left_mouse_pressed = False
                    left_click_just_released = True
                    print(f"✓ MOUSEBUTTONUP LEFT @ {event.pos}")
                if event.button == 3:
                    right_mouse_pressed = False
                    print(f"✓ MOUSEBUTTONUP RIGHT @ {event.pos}")
                    if player:
                        player.right_click_held = False

            # --- Gestion des entrées par état ---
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
                                    game_state = config.STATE_PLAYING
                            break  # Sortir de la boucle des boutons
            
            elif game_state == config.STATE_CONFIRM_NEW_GAME:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_pos = pygame.mouse.get_pos()
                    if confirm_new_game_button.rect.collidepoint(mouse_pos):
                        # Confirmer = créer nouvelle partie
                        player, tiles = start_new_game(block_library)
                        game_state = config.STATE_PLAYING
                    elif cancel_new_game_button.rect.collidepoint(mouse_pos):
                        # Annuler = revenir au menu
                        game_state = config.STATE_MENU
            
            elif game_state == config.STATE_PLAYING and player:
                if event.type == pygame.KEYDOWN:
                    if event.key in config.HOTBAR_SLOT_KEYS:
                        player.select_slot(config.HOTBAR_SLOT_KEYS[event.key])
                    elif event.key == pygame.K_e:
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
                    game_state = config.STATE_PLAYING
                # La logique de clic sur le bouton de sauvegarde est déplacée après le rendu
                # pour utiliser le rect du bouton qui vient d'être dessiné.
                # L'événement sera réutilisé là-bas.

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
            
            # Déterminer quel bouton est survolé
            current_mouse_pos = pygame.mouse.get_pos()
            hovered_confirm: Optional[int] = None
            if confirm_new_game_button.rect.collidepoint(current_mouse_pos):
                hovered_confirm = 0
            elif cancel_new_game_button.rect.collidepoint(current_mouse_pos):
                hovered_confirm = 1
            
            draw_confirmation_dialog(screen, menu_title_font, menu_button_font, confirm_new_game_button, cancel_new_game_button, hovered_confirm)

        elif game_state == config.STATE_PLAYING and player and tiles:
            # --- Logique de mise à jour (Jeu) ---
            # On vérifie que l'état n'a pas changé après la gestion des entrées
            if game_state != config.STATE_PLAYING:
                continue

            # Mettre à jour la position de la souris pour chaque frame
            current_mouse_pos = pygame.mouse.get_pos()

            player.handle_input()
            player.apply_gravity()
            solids = compute_solid_rects(tiles)
            player.move(solids)

            camera_offset = get_camera_offset(player.rect, player.draw_offset, player.image.get_size())
            
            # ✅ Sur web, COMPLÉMENTER les événements avec get_pressed() 
            # (au lieu de les override)
            if IS_WEB:
                mouse_buttons = pygame.mouse.get_pressed(3)  # Retourne (left, middle, right)
                # Si get_pressed() dit que c'est pas pressé ET qu'on a pas reçu d'événement UP récemment,
                # c'est un problème - on force la mise à jour
                if not mouse_buttons[0] and left_mouse_pressed and not left_click_just_released:
                    print("⚠️ CORRECTION WEB: get_pressed dit pas pressé mais état dit pressé")
                    left_mouse_pressed = mouse_buttons[0]
            
            # ✅ Créer une nouvelle liste de debug POUR CETTE FRAME
            frame_debug = []
            
            # État du clic
            if left_mouse_pressed:
                frame_debug.append(f"LEFT_HELD (progress: {player.break_progress:.2f}s), dt={dt:.4f}")
            else:
                if left_click_just_released:
                    frame_debug.append("LEFT_RELEASED (just now)")
                    left_click_just_released = False
                else:
                    frame_debug.append("LEFT_RELEASED")
            
            # Appeler le breaking avec les nouveaux messages
            update_block_breaking(player, tiles, camera_offset, dt, left_mouse_pressed, right_mouse_pressed, current_mouse_pos, frame_debug)
            
            # Garder la liste courte (max 8 messages)
            debug_messages = frame_debug[-8:]

            # --- Rendu (Jeu) ---
            screen.fill((135, 206, 235))
            draw_world(screen, tiles, camera_offset)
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
            save_button, inv_add_buttons, craft_remove_buttons = draw_inventory_screen(screen, player, hotbar_font, hotbar_small_font)

            # On ré-utilise la liste d'événements pour vérifier les clics sur l'UI qui vient d'être dessinée.
            # C'est la seule exception où l'on parcourt les événements une seconde fois,
            # car la position du bouton n'est connue qu'après le rendu.
            for event in events:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    # Clic sur les boutons "+" de l'inventaire (ajouter au craft)
                    button_clicked = False
                    for slot_idx, plus_button in inv_add_buttons.items():
                        if plus_button.collidepoint(event.pos):
                            # Déterminer si c'est un slot d'inventaire ou hotbar
                            inv_size = config.INVENTORY_ROWS * config.INVENTORY_COLS
                            if slot_idx < inv_size:
                                # Slot d'inventaire
                                inventory_row = slot_idx // config.INVENTORY_COLS
                                inventory_col = slot_idx % config.INVENTORY_COLS
                                source_slot = player.inventory[inventory_row][inventory_col]
                            else:
                                # Hotbar
                                hotbar_idx = slot_idx - inv_size
                                source_slot = player.hotbar[hotbar_idx]
                            
                            # Si la source a un item, trouver le premier slot vide du craft
                            if source_slot.item_id and source_slot.quantity > 0:
                                found_empty_slot = False
                                for i in range(2):
                                    for j in range(2):
                                        craft_slot = CRAFTING_GRID.slots[i][j]
                                        if craft_slot.item_id is None or craft_slot.quantity == 0:
                                            craft_slot.item_id = source_slot.item_id
                                            craft_slot.quantity = 1
                                            source_slot.quantity -= 1
                                            if source_slot.quantity <= 0:
                                                source_slot.item_id = None
                                            print(f"✅ Item ajouté au craft!")
                                            found_empty_slot = True
                                            break
                                    if found_empty_slot:
                                        break
                                if not found_empty_slot:
                                    print("❌ Aucun slot vide dans la grille de craft!")
                            button_clicked = True
                            break
                    
                    if not button_clicked:
                        # Clic sur les boutons "-" du craft (retirer du craft)
                        for (craft_i, craft_j), minus_button in craft_remove_buttons.items():
                            if minus_button.collidepoint(event.pos):
                                craft_slot = CRAFTING_GRID.slots[craft_i][craft_j]
                                if craft_slot.item_id and craft_slot.quantity > 0:
                                    # Essayer d'ajouter à un slot existant de l'inventaire
                                    added = False
                                    # Chercher d'abord dans l'inventaire
                                    for inv_slot in player.inventory:
                                        if inv_slot.item_id == craft_slot.item_id and inv_slot.quantity < 64:
                                            inv_slot.quantity += 1
                                            craft_slot.quantity -= 1
                                            if craft_slot.quantity <= 0:
                                                craft_slot.item_id = None
                                            added = True
                                            print(f"✅ Item retiré du craft!")
                                            break
                                    # Si pas trouvé, chercher dans la hotbar
                                    if not added:
                                        for hotbar_slot in player.hotbar:
                                            if hotbar_slot.item_id == craft_slot.item_id and hotbar_slot.quantity < 64:
                                                hotbar_slot.quantity += 1
                                                craft_slot.quantity -= 1
                                                if craft_slot.quantity <= 0:
                                                    craft_slot.item_id = None
                                                added = True
                                                print(f"✅ Item retiré du craft!")
                                                break
                                    # Si toujours pas ajouté, chercher un slot vide
                                    if not added:
                                        for inv_slot in player.inventory:
                                            if inv_slot.item_id is None:
                                                inv_slot.item_id = craft_slot.item_id
                                                inv_slot.quantity = craft_slot.quantity
                                                craft_slot.item_id = None
                                                craft_slot.quantity = 0
                                                added = True
                                                print(f"✅ Item retiré du craft!")
                                                break
                                        if not added:
                                            for hotbar_slot in player.hotbar:
                                                if hotbar_slot.item_id is None:
                                                    hotbar_slot.item_id = craft_slot.item_id
                                                    hotbar_slot.quantity = craft_slot.quantity
                                                    craft_slot.item_id = None
                                                    craft_slot.quantity = 0
                                                    added = True
                                                    print(f"✅ Item retiré du craft!")
                                                    break
                                button_clicked = True
                                break
                    
                    if not button_clicked:
                        # Clic sur le bouton Crafter
                        if CRAFTING_GRID.craft_button_rect.collidepoint(event.pos):
                            if craft_item(player, CRAFTING_GRID.slots):
                                # Effacer la grille de craft
                                CRAFTING_GRID.slots = [[InventorySlot() for _ in range(2)] for _ in range(2)]
                        
                        # Clic sur le bouton Sauvegarder
                        elif save_button.rect.collidepoint(event.pos):
                            await save_game(player, tiles)
                            print("Partie sauvegardée depuis l'inventaire !")
                            game_state = config.STATE_PLAYING

        pygame.display.flip()
        await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())
