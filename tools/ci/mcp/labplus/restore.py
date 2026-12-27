# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Render a companion board's website from an authenticated release snapshot."""
from pathlib import Path
import sys

import build


def restore(snapshot, wiki):
    data = build.load(snapshot)
    board, = data['boards']
    version = data['firmwareVersion']
    base = build.inside(build.ROOT / 'boards', board['id'] + '/knowledge/board.json')
    folder = wiki / board['id'] / 'standard'
    folder.mkdir(parents=True)
    local = build.board_spec(base)
    build.materials(base.parents[1], local, folder)
    if board['photos'] != local['photos'] or board['resources'] != local['resources']:
        raise ValueError('Companion media differs from published files')
    build.inventory.export(folder, board['inventory'])
    build.example_archive(folder, board, data['wikiTopics'], version)
    restored = build.render_site(folder, [board], version, data['sourceCommit'], standalone=True,
                                 topics=data['wikiTopics'])
    if restored != data['snapshotVersion']:
        raise ValueError('Restored Wiki differs from the MCP snapshot')
    pack = build.board_pack(build.gen_mcp.build_pack(version), board, data['wikiTopics'])
    (folder / 'mcp-pack.json').write_text(build.dump(pack), encoding='utf8')
    for name, key in [('capabilities', 'features'), ('external-modules', 'externalModules')]:
        (folder / (name + '.json')).write_text(build.dump({**pack['meta'], key: board[key]}), encoding='utf8')


if __name__ == '__main__':
    restore(Path(sys.argv[1]), Path(sys.argv[2]))
