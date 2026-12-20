Labplus product wiki
========================

:link_to_translation:`zh_CN:[中文]`

From the repository root, install ``jsonschema`` for Python 3.11 or later and run the following command. For a release replace ``dev`` with the full version reported by the firmware.

.. code-block:: sh

    python tools/ci/mcp/labplus/build.py --version dev --out ../labplus-wiki

Open ``index.html`` in the output directory and select a board and profile to browse APIs, experiments and resources. The read-only MCP service uses the adjacent ``labplus.json``. Deploy the complete output directory for static hosting.

Register photos, manuals and datasheets in ``boards/<ID>/knowledge/board.json``. Declare board, target, capability and API requirements for examples in ``knowledge/rules.json``. See ``knowledge/README.md`` in the repository for file conventions and setup commands.

The product introduction covers classroom use, specifications, pins and mechanical details. The generated pin map shows logical assignments. Refer to the drawing for your board revision for physical locations. Product resources group drawings, models, manuals and datasheets.

The common dictionary and detection rules live in ``knowledge/capabilities/``. Record board devices and exceptions in ``knowledge/hardware.json``, wiring in ``knowledge/gpio.json`` and accessories in ``knowledge/modules.json`` under each board. The generator checks interfaces, exports, libraries and prerequisite capabilities. Source-only declarations and build matches are labeled separately. Neither establishes runtime availability or electrical compatibility. Each board/profile directory contains a standalone wiki, ``capabilities.json`` and ``external-modules.json``.

Programming guidance for agents
-------------------------------

Maintain bilingual guidance in ``knowledge/programming-guide.json``. The generator filters it by board, build capabilities and available examples before writing ``labplus.json``. Call ``get_programming_guide`` on ``labplus-knowledge`` with the exact board, profile and firmware version. The default response contains general guidance and ``availableTopics``. Select relevant topics using ``topics``, for example ``["pins", "i2c"]``. Keep the same ``snapshotVersion`` for subsequent queries.

Local stdio and server-side Streamable HTTP share the same catalog. After installing a compatible service and development Skill once, regenerate and verify the catalog and restart the service to update advice. Device authorization stays local.

Firmware Python inventory
-------------------------

Pass ``--firmware-build`` with a completed application build directory and ``--profile standard`` to include the static Python inventory. Use matching sources and the full project version. The generator checks the board, chip and version and records the application SHA-256. Confirm the profile separately. See ``knowledge/README.md`` for build inputs.

Open the firmware API page or inspect ``python-api.json`` and ``python-api.csv``. The inventory includes native exports, frozen source members, conditional attributes and internal modules. Check unresolved imports and dynamic members on the device. Entries in ``api-review.csv`` have reference documentation but lack a matching static member. Use ``list_firmware_modules`` and ``get_firmware_api`` for inventory queries.

The inventory and API reference group modules by function. Examples are grouped by classroom task and guides by language. Select a topic to filter the page or return to the full list. Search accepts topic names and qualified API names.

Expand a section in the sidebar to browse product information, hardware, learning guides, examples, API reference or the firmware Python inventory. On narrow screens, use the menu button. The inventory section appears only when the build inventory is included.
