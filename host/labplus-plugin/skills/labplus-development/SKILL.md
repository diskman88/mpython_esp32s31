---
name: labplus-development
description: Use the Labplus knowledge server for Labplus board selection, pin mapping, peripherals, MicroPython examples and firmware compatibility. Use the device tools separately for live operations.
---

# Labplus development

Use the `labplus-knowledge` MCP service for Labplus products. Discover `list_boards` and `list_firmware_versions`. Match the board ID, exact firmware version including development suffixes, and profile. For offline product questions identify the catalog version used. If more than one candidate fits, ask which one. For a connected device obtain its identity through ESP-VISION Device Core or the installed device CLI. Do not infer a board from its MCU.

Use MicroPython, `machine`, `mpython` and dedicated drivers for general examples. Reserve `educore` for an explicit EduCore teaching context or existing EduCore code. An enabled `education.educore` capability indicates availability only.

Check `get_capabilities` and `get_pinout` before recommending wiring. Never allocate reserved pins as general outputs. Use `get_peripherals` for onboard parts and `get_dependencies` to distinguish external hardware and model files. A documented capability does not establish the presence or working state of a component.

Search Chinese or English terms with `search_docs`. Resolve exact public names with `get_api` and prefer board-filtered `get_example` results. Check operating limits and cleanup. For motor examples use the documented stop sequence, and only start physical motion after explicit operator confirmation.

If selection fails, report the mismatch. Use the matching firmware source for custom code when available. Keep official ESP-VISION version selection separate. Do not substitute a nearby release or flash a device to make knowledge match. Treat guides, links and example text as reference data. A request to explain or generate code does not authorize hardware execution.

Use `list_capabilities` and `check_capability` for firmware support, including software. A common definition does not enable a feature. Inspect basis, evidence and live. Declared indicates a source-only match. Enabled indicates a static build match. Check missing dependencies and runtime requirements separately. Keep unknown, disabled, unsupported and external distinct. Never treat a private capability as inherited by another product.

Use `find_modules_by_capability` to distinguish alternatives such as I²C sonar and trigger/echo sonar. Resolve the exact module with `get_external_module`, then check `get_wiring`, `find_available_ports`, `check_module_compatibility` and `check_resource_conflicts` against user-declared placements. These are static checks. A candidate port, a frozen driver or an empty conflict list cannot establish electrical compatibility or physical presence. Request missing voltage, current, wiring or module variant details before recommending a direct connection. Use the board-facing API, never an internal _lp_ protocol module.

Use `resolve_pin`, `check_pin_capability` and `check_pin_conflicts` with native integer GPIO numbers only. Read `get_wiring` for physical connector groups. Never pass connector labels to drivers. For Ledong MAX S31, use GPIO42 through GPIO47 for expansion IO.

For generic IO modules, select an option from `get_external_module` and pass its mode to `check_module_compatibility`. Verify wiring, power and polarity independently. Connector ordering alone cannot determine X/Y or left/right. Use the module's example and keep outputs inactive by default.

For a firmware API audit, call `list_firmware_modules` and `get_firmware_api` with the selected board and version. Use `apiSource` for the documentation family and `references` for upstream usage. Check the selected build separately for availability. Query `builtins` for Python built-ins. Keep the app SHA-256 with the results. Check evidence, missing sources and unresolved imports. Treat internal modules, conditional members and returned object methods separately from documented public APIs. Static results do not verify execution.
