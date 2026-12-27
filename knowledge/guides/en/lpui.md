# Lightweight interfaces with LPUI

## Start with a page

Run the [responsive dashboard](example:lpui_dashboard). Check the resolution and progress bar before changing the layout. This example needs only an LCD.

1. Import the frozen package with `import lpui as ui`. Release any existing LVGL or display owner first. Use `with ui.Screen() as screen` to open and release the LCD. If you supply an existing display to `ui.Screen(lcd)`, you manage its lifetime.
2. Create `page = ui.Page()`. Get the top half of the display with `rect = screen.grid(1, 2, 0, 0, margin=8)` and add `label = page.add(ui.Label(*rect, "Hello"))`. Columns and rows start at zero. Fixed coordinates do not scale automatically.
3. Call `screen.show(page)`. Import time and loop over `screen.update()` and `time.sleep_ms(12)`. Changing `label.text` triggers a redraw. An idle update returns False.

## Input, layers and animation

On a board with A and B buttons, pass `ui.Keys(button_a, button_b)` as the keys argument to Screen. Bind each physical key to one Button per page. Short presses, holds and repeats trigger on_click, on_hold and on_repeat. These callbacks take no arguments and should return promptly. Connect input events according to the available hardware.

Use Slider.adjust to change a value, Switch.toggle to flip a switch, Menu.move to select an item and Sparkline.push to append a sample. Create an overlay with `layer = page.layer()`, place widgets with layer.add and toggle the group with layer.visible. Each widget belongs to one page.

Schedule a no-argument callback with `page.schedule(ui.Timer(1000, callback))`. Animation passes the interpolated value to its callback. Tasks advance on page updates. Avoid blocking callbacks.

## Drawing and partial updates

Canvas allocates a separate RGB565 image at two bytes per pixel. After drawing on canvas.image, call `canvas.invalidate((x, y, w, h))` in local coordinates. ImageView references an existing image. Use contain for the full image, cover for a centered crop or stretch to fill the window. Call `widget.invalidate()` after changing styles directly.

Screen merges changed regions. It sends a full frame on page changes, when the driver lacks partial updates, or when the merged regions exceed 16 rectangles or cover at least 75% of the canvas. The native extension adds gradients, opacity and shadows to Card and box. Prefer plain fills without it. After a transfer raises OSError, the next refresh redraws the whole page.

## Tables and CSV

Run the [table editor and focus timer](example:lpui_sheet). Tap A to change columns, hold A to change rows, tap B to edit and hold B to confirm. Hold B while browsing to open the menu. Export edits before importing a replacement table. The demo reads UTF-8 CSV from the root directory and exports to the first free name from /sheet001.csv through /sheet999.csv.

Select A1 with `table.select(0, 0)` and edit `table.value`. Pass open text streams to load_csv and write_csv. Cells store text without evaluating formulas. Limits are 256 rows, 26 columns, 4096 cells, 256 characters per cell and 65535 input characters per CSV.

## Game window

Run [Starport Express](example:lpui_game). Press B to start or pause and A to switch lanes. GameView draws a TileMap followed by Sprite objects. Use move_to in window coordinates and check collisions with Collision.rect or Collision.circle. Adjust GOAL to change the target.

## Camera and controls

Run the [camera dashboard](example:lpui_camera) on a 480 × 854 touchscreen. Initialize and close the camera in the application. Pass sensor.snapshot to CameraView as its frame provider. With interval=80 the view requests at most one frame every 80 ms. Pausing or hiding the view stops acquisition while retaining its image for overlay redraws.

## Local player

Place local tracks directly in /flash/music/ before running the [MP3 player](example:lpui_player). It skips subdirectories and waits for input at volume 50. Tap A to play or pause, tap B to skip, hold A or B to lower or raise volume and press A+B to toggle the playlist. Duration is estimated from the header. The animated bars indicate playback state only.
