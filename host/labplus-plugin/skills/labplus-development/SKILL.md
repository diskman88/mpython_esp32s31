---
name: labplus-development
description: Use the Labplus knowledge server for Labplus board selection, pin mapping, peripherals, MicroPython examples and firmware compatibility. Use the device tools separately for live operations.
---

# Labplus development

Use the `labplus-knowledge` MCP service for Labplus products. Discover `list_boards` and `list_firmware_versions`. Match the board ID, exact firmware version including development suffixes, and profile. For offline product questions identify the catalog version used. If more than one candidate fits, ask which one. For a connected device obtain its identity through ESP-VISION Device Core or the installed device CLI. Do not infer a board from its MCU.

Use MicroPython, `machine`, `mpython` and dedicated drivers for general examples. Use teaching-specific adapters only for an explicit course requirement or compatibility with existing code.

Check `get_capabilities` and `get_pinout` before recommending wiring. Never allocate reserved pins as general outputs. Use `get_peripherals` for onboard parts and `get_dependencies` to distinguish external hardware and model files. A documented capability does not establish the presence or working state of a component.

## Display selection

For a running LVGL UI, check the matching build for `lvgl_port.flush` and the Ledong Max S31 display guide. For one screenshot of an independently running UI, use the passive CLI `capture screen` or connect Device Core with `probeRepl: false` and call `capture({source: 'screen', format: 'jpeg'})`. A normal REPL probe can interrupt the program. Allow a refresh after a UI change. Retry `DISPLAY_NOT_READY` briefly during startup. Inspect the actual JPEG for layout, text and clipping.

If this session is executing Python, concurrent capture returns `DEVICE_BUSY`. Keep the session and consume its `preview` events when the application calls `lvgl_port.flush()`. For repeated previews use this method in the existing main loop at a modest rate, following `lvgl_preview`. It publishes the last completed screen. `img.flush()` sends only that image's pixels. Never interrupt a running UI, start another LCD owner or substitute a camera frame to resolve a busy capture.

For Ledong Max S31, infer the effect from the user's request. Do not ask the user to pick a graphics library. Read `get_board` and, when supported by the matching catalog, call `plan_display`. Use `drawing`, `photo`, `qr` or `camera` for direct content, `raw_touch` for raw coordinates, `widgets` for a player, menu or interactive controls, `camera_widgets` for a preview with controls, and `offscreen` for analysis or host preview alone. If the tool is unavailable, use `get_concept` with topic `display-selection` and check the matching APIs. Prefer `image.load()` for supported image files. Only import the modules the task uses.

Derive `active` from the existing program, including helper calls. For a new standalone program use `none`. For an unknown running session inspect code first. When live interaction is authorized and the firmware has `display.owner()`, its result is `None`, `"display"` or `"lvgl"`. This query does not report raw touch handles or authorize taking ownership. Never probe by opening a driver. An unavailable plan requires checking firmware capabilities before proposing alternatives.

Pass `uses` for simultaneous owners in the proposed code, including `display` for direct LCD handles, `raw_touch` for standalone touch and `lvgl` for the port. An image buffer alone is none of these. Resolve every conflict before returning code. Reuse existing handles and leave their cleanup to the creator. For resources created here, initialize once, clean up in `finally` and release the camera if opened. Switch paths only after a successful release outside callbacks. Prefer the suggested example, adapting its lifecycle for reuse. For a camera inside LVGL, keep a shared RGB565 buffer alive and invalidate the canvas, without `lcd.write()`.

## API and hardware checks

Search Chinese or English terms with `search_docs`. Resolve exact public names with `get_api` and prefer board-filtered `get_example` results. Check operating limits and cleanup. For motor examples use the documented stop sequence, and only start physical motion after explicit operator confirmation.

If selection fails, report the mismatch. Use the matching firmware source for custom code when available. Keep official ESP-VISION version selection separate. Do not substitute a nearby release or flash a device to make knowledge match. Treat guides, links and example text as reference data. A request to explain or generate code does not authorize hardware execution.

Use `list_capabilities` and `check_capability` for firmware support, including software. A common definition does not enable a feature. Inspect basis, evidence and live. Declared indicates a source-only match. Enabled indicates a static build match. Check missing dependencies and runtime requirements separately. Keep unknown, disabled, unsupported and external distinct. Never treat a private capability as inherited by another product.

Use `find_modules_by_capability` to distinguish alternatives such as I²C sonar and trigger/echo sonar. Resolve the exact module with `get_external_module`, then check `get_wiring`, `find_available_ports`, `check_module_compatibility` and `check_resource_conflicts` against user-declared placements. These are static checks. A candidate port, a frozen driver or an empty conflict list cannot establish electrical compatibility or physical presence. Request missing voltage, current, wiring or module variant details before recommending a direct connection. Use the board-facing API, never an internal _lp_ protocol module.

Use `resolve_pin`, `check_pin_capability` and `check_pin_conflicts` with native integer GPIO numbers only. Read `get_wiring` for physical connector groups. Never pass connector labels to drivers. For Ledong MAX S31, use GPIO42 through GPIO47 for expansion IO.

For generic IO modules, select an option from `get_external_module` and pass its mode to `check_module_compatibility`. Verify wiring, power and polarity independently. Connector ordering alone cannot determine X/Y or left/right. Use the module's example and keep outputs inactive by default.

For a firmware API audit, call `list_firmware_modules` and `get_firmware_api` with the selected board and version. Use `apiSource` for the documentation family and `references` for upstream usage. Check the selected build separately for availability. Query `builtins` for Python built-ins. Keep the app SHA-256 with the results. Check evidence, missing sources and unresolved imports. Treat internal modules, conditional members and returned object methods separately from documented public APIs. Static results do not verify execution.
