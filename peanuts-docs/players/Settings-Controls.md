# Settings: Controls

How you play: the on-screen controls, a controller, rumble, button mapping and motion aim. Global defaults are on **Settings > Controls**; per-game values are on the game page's **Game** tab (Controls section) or in the quick menu's **Controls** tab ([The in-game menus](Side-Panel-In-Game.md)). <!-- PEANUTS: in-game menus -->

<!-- TODO screenshot: Settings page, Controls card (On-screen controls, Rumble, Button mapping) -->

## On-screen controls

This fork keeps its existing on-screen controls, their appearance, touch response and saved layouts.

- **Settings > Controls > On-screen controls:** Auto hides them while a controller is connected, On keeps them visible, and Off sends touches to the game's screen.
- **Show / hide button:** the small button at the top centre hides or shows the controls. Holding it opens the quick menu.
- The quick menu's **Controls** tab keeps opacity, overall size, vibration, reset and **Edit the controls layout**.
- In the editor, drag an individual control to move it. A second finger resizes it; **Size −** and **Size +** resize the selected control. **Top**, **Centre** and **Bottom** position the picture. **Done** saves the layout for this screen shape. Existing group layouts remain the baseline for individually edited controls.
- The settings and layouts apply to every game. Their existing preference keys remain unchanged.

## Screen rotation
- **What it does:** **Landscape** (default) or **Automatic**, for the game screen.

## Controller: in-game panel
- **What it does:** how a controller opens the in-game menus: **Home, or hold - and + (half a second)** (default), **Home button only**, **Hold - and + only (half a second)**, or **Off**. Home pressed (or - and + held) opens the game menu, Home held the quick menu ([The in-game menus](Side-Panel-In-Game.md)). On the AYN Thor, whose Home goes to Android, the controller's Back does the same. In the menus the D-pad or left stick moves the focus, A presses, B goes back.
- **What to expect:** while a menu is open no controller input reaches the game, and every button the game holds is released when it opens. <!-- PEANUTS: in-game menus -->

## Quick menu button
- **What it does:** a button of your own that opens the quick menu at once, and closes either menu. A button games use asks first, since the game no longer gets it.
- **Default:** not set. <!-- PEANUTS: in-game menus -->

## Players and controllers
Each connected gamepad is a player of its own. The quick menu's **Controllers > Player 1** (shown while a gamepad is connected) picks which one is player 1, or **Automatic**; the choice is kept for every game. <!-- PEANUTS: in-game menus -->

## Rumble
- **What it does:** the game's vibration, on the controller or on the phone when there is no controller. Per game; Settings has the default.
- **When to toggle:** off if it is too much or drains the battery faster for you (battery effect not measured yet).
- **What to expect:** in the quick menu it applies at once, including turning it on in a game that started with it off. <!-- PEANUTS: in-game menus -->
- **Default:** on.

## Button mapping
- **What it does:** one row per Switch button with the controller button that presses it. Tap a row, then press a button on the controller; it swaps with the one it replaces. **Save** stores it, **Reset to default** drops it. The on-screen controls are not changed.
- **When to toggle:** when your controller's layout differs from the game's expectation.
- **What to expect:** applies at the next start (the host reads it once). Settings has the default for every game; a game's own mapping wins.

<!-- PEANUTS: the Xbox button label swap section is gone, the setting was removed (owner 2026-11-26) -->

## Motion sensitivity
- **What it does:** how far the phone's gyro turns the aim. Steps: 10, 20, 30, 40, 50, 60, 75, 100, 125, 150 %. 100 % is the real turn, as on a console. From the next start in Game settings; the quick menu's slider applies at each step. <!-- PEANUTS: in-game menus -->
- **Default:** 50 %, because a held phone is heavier and less steady than a console.

## Sources

`MainActivity.java` (`buildSettings`), `GameSettings.java`, `TouchControls.java`, `StickFloat.java`, `TouchPage.java` and `TouchEditor.java` (the On-screen controller page and its editor), `dev/peanuts/touch/` (the layout, its defaults, the move-over, the editor and the page's settings), `PadPanel.java`, `PadMapUi.java`, `PadOrder.java`, `Prefs.java`, `android/README.md` (Controllers and players, In-game panel).
