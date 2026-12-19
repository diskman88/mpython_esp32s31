# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Build an offline Sphinx manual from one Labplus board/profile export."""
import argparse
import importlib.metadata
import re
import shutil
import tempfile
import textwrap
from pathlib import Path

from sphinx.cmd.build import build_main

from build import ROOT, api_chapters, inside, load


def plain(value):
    value = re.sub(r':[\w:]+:`([^`]+)`', r'\1', str('—' if value is None or value == '' else value))
    value = re.sub(r'`([^`]+?) <https?://[^>]+>`_', r'\1', value)
    return re.sub(r'([\\`*_|])', r'\\\1', ' '.join(value.replace('``', '').split())).removesuffix('::')


def heading(title, marker='-'):
    return title + '\n' + marker * (2 * len(title)) + '\n\n'


def table(labels, rows):
    out = '.. list-table::\n   :header-rows: 1\n\n'
    for row in [labels, *rows]:
        out += '   * - ' + '\n     - '.join(map(plain, row)) + '\n'
    return out + '\n'


def code(body):
    return '.. code-block:: python\n\n' + textwrap.indent(body.strip(), '   ') + '\n\n'


def tree(names, caption):
    if not names:
        return ''
    return ('.. toctree::\n   :maxdepth: 1\n   :caption: ' + caption + '\n\n   '
            + '\n   '.join(names) + '\n\n')


def api_page(module, blocks):
    out = ''
    for block in blocks:
        if 'text' in block:
            out += plain(block['text']) + '\n\n'
        elif 'heading' in block:
            out += heading(plain(block['heading']))
        elif 'code' in block:
            out += code(block['code'])
        elif block.get('rows'):
            rows = block['rows']
            out += table(rows[0], rows[1:])
    out += heading('接口参考')
    brief = []
    for symbol in module['symbols']:
        if not symbol.get('doc') and not symbol.get('signatures'):
            brief.append([symbol['name'], symbol['kind']])
            continue
        out += '``' + symbol['name'] + '``\n\n'
        if symbol.get('signatures'):
            out += '.. container:: lab-signature\n\n' + textwrap.indent(code('\n'.join(symbol['signatures'])), '   ')
        if symbol.get('doc'):
            out += plain(symbol['doc']) + '\n\n'
        if symbol.get('params'):
            out += table(['参数', '说明'], [(p['name'], p.get('doc')) for p in symbol['params']])
        needs = symbol.get('requires', {})
        for key, label in [('files', '所需文件'), ('external', '外部条件')]:
            if needs.get(key):
                out += label + '  ' + plain('、'.join(needs[key])) + '\n\n'
    if brief:
        out += table(['其他导出名称', '类型'], brief)
    return out


def render(src, folder):
    data = load(folder / 'labplus.json')
    board, = data['boards']
    pack = load(folder / 'mcp-pack.json')
    meta = pack['meta']
    if (board['id'], board['profile'], data['firmwareVersion'], board.get('inventory', {}).get('appSha256')) != (
            meta['board'], meta['profile'], meta['version'], meta['appSha256']):
        raise ValueError('Mixed board, profile or firmware exports')
    topics = data['wikiTopics']
    product = board.get('product', {})
    title = board['name'] + ' 编程手册'

    def page(name, label, body):
        if not re.fullmatch(r'[\w.-]+', name):
            raise ValueError(name)
        (src / (name + '.rst')).write_text(heading(label, '=') + body, encoding='utf8')
        return name

    def properties(key):
        return table(['项目', '说明'], product[key].items()) if product.get(key) else ''

    if (folder / 'assets').is_dir():
        shutil.copytree(folder / 'assets', src / 'assets')
    hero = f""".. container:: lab-copy

   LABPLUS / {board['chip']}

   **{board['name']}**

   {plain(board['summary'])}

   :doc:`运行第一个程序 → <start>`    :doc:`查看规格 <specs>`

"""
    photos = board.get('photos', [])
    if photos:
        hero += f".. image:: {photos[0]['file']}\n   :alt: {photos[0]['alt']}\n\n"
    home = '.. container:: lab-hero\n\n' + textwrap.indent(hero, '   ')
    facts = [('主控芯片', board['chip']), ('通用信号引脚', str(sum(not pin['reserved'] for pin in board['pins'])) + ' 个'),
             ('板载功能', f"{len(board['peripherals'])} 项"), ('动手项目', f"{len(board['examples'])} 个")]
    home += '.. container:: lab-facts\n\n' + ''.join(f'   {k} **{v}**\n\n' for k, v in facts)
    for item in board['resources']:
        if item.get('kind') == 'pinout':
            home += heading('认识主控板') + f".. image:: {item['url']}\n   :alt: {item['name']}\n   :target: pins.html\n\n"
            break
    home += heading('手册目录')
    intro = ''.join(heading(label) + properties(k) for k, label in
                    [('features', '产品能力'), ('levels', '适合人群'), ('lessons', '教学场景')] if product.get(k))
    for photo in photos[1:]:
        intro += f".. image:: {photo['file']}\n   :alt: {photo['alt']}\n\n"
    pins = ''
    resources = ''
    for item in board['resources']:
        url, label = item['url'], item['name']
        if item.get('kind') == 'pinout':
            pins += f'.. image:: {url}\n   :alt: {label}\n\n'
        role = ':download:' if url.startswith('assets/') else ''
        resources += f'* {role}`{label} <{url}>`' + ('' if role else '__') + '\n'
    pins += properties('interfaces')
    pins += table(['引脚', '数字', '模拟', 'PWM', '复用', '电压', '占用'],
                  ([pin.get(k) for k in ('port', 'digital', 'analog', 'pwm', 'alternate', 'voltage', 'reserved')]
                   for pin in board['pins']))
    pins += '\n\n'.join(map(plain, board['wiring']))
    if (folder / 'python-api.csv').is_file() and 'inventory' in board:
        shutil.copy2(folder / 'python-api.csv', src)
        resources += '* :download:`完整固件 API 清单 <python-api.csv>` （静态导出不代表硬件可用）\n'
    home += tree([page('overview', '产品概述', intro), page('specs', '规格参数', properties('specs')),
                  page('pins', '引脚与接口', pins), page('mechanical', '机械信息', properties('mechanical')),
                  page('resources', '产品资料', resources)], '产品介绍')
    examples = {e['id']: e for e in board['examples']}
    start = ''.join('#. ' + plain(step) + '\n' for step in board['start']) + '\n'
    if board['first'] in examples:
        start += code(examples[board['first']]['code'])
    else:
        start += '当前配置不含入门实验，请查阅可用示例。'
    guide = inside(ROOT / 'boards', board['id'] + '/knowledge/board.json').with_name('hardware-guide.json')
    notes = load(guide) if guide.is_file() else {}
    hardware = ''
    for item in board['peripherals']:
        note = notes.get(item['capability'], {})
        hardware += heading(item['name']) + plain(' · '.join(item[k] for k in ('part', 'bus', 'api'))) + '\n\n'
        for k in ('purpose', 'experiment'):
            if note.get(k):
                hardware += plain(note[k]) + '\n\n'
        if note.get('example') in examples:
            hardware += code(examples[note['example']]['code'])
    external = '候选接口仅说明信号匹配。接线前请核对供电、逻辑电平、线序和总线地址。\n\n'
    external += table(['模块', '候选接口', '调用方式', '使用条件'],
                      ([m['name'], '、'.join(m['candidatePorts']), m['api'], m.get('note')]
                       for m in board['externalModules']))
    home += tree([page('start', '第一个实验', start), page('hardware', '板载外设', hardware),
                  page('external', '扩展模块', external)], '动手编程')
    experiments = []
    for group in topics['examples'] + [dict(items=list(examples), title='更多实验')]:
        body = ''
        for key in group['items']:
            if key in examples:
                e = examples.pop(key)
                body += heading(e['title']) + plain(e['description']) + '\n\n'
                for k in ('files', 'external'):
                    if e['requires'].get(k):
                        body += plain('、'.join(e['requires'][k])) + '\n\n'
                body += code(e['code'])
        if body:
            experiments.append(page('examples-' + group.get('id', 'other'), group['title'], body))
    home += tree(experiments, '实验示例')
    chapters = api_chapters([board])
    modules = {m['name']: m for m in pack['modules']}
    sections = []
    for source in topics['sources'] + [dict(id='other', title='其他模块', description='')]:
        body = ''
        for group in topics['modules'] + [dict(source='other', items=sorted(modules), title='其他模块')]:
            if group['source'] != source['id']:
                continue
            pages = []
            for name in group['items']:
                if name in modules:
                    blocks = [] if name in board['hiddenChapters'] else chapters.get(name, [])
                    pages.append(page('api-' + name, name, api_page(modules.pop(name), blocks)))
            body += tree(pages, group['title'])
        if body:
            sections.append(page('library-' + source['id'], source['title'], source['description'] + '\n\n' + body))
    home += tree(sections, 'Python API')
    home += f"``{board['id']}`` · {meta['version']} · {meta['basis']}\n"
    page('index', title, home)
    (src / 'conf.py').write_text(f"""project = {title!r}
language = 'zh_CN'
release = {meta['version']!r}
html_context = dict(model={board['name']!r})
templates_path = ['_templates']
html_js_files = ['manual.js']
pygments_style = 'monokai'
html_theme = 'sphinx_rtd_theme'
html_theme_options = dict(navigation_depth=4)
html_copy_source = html_show_sourcelink = False
html_static_path = ['_static']
html_css_files = ['manual.css']
highlight_language = 'none'
""", encoding='utf8')
    theme = Path(__file__).with_name('theme')
    (src / '_templates').mkdir()
    shutil.copy2(theme / 'layout.html', src / '_templates')
    (src / '_static').mkdir()
    for asset in ('manual.css', 'manual.js'):
        shutil.copy2(theme / asset, src / '_static')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT):
        parser.error('Choose a directory outside the checkout')
    if args.out.exists() and any(args.out.iterdir()):
        parser.error('Use an empty output directory to avoid stale board pages')
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'source'
        src.mkdir()
        render(src, args.folder.resolve())
        status = build_main(['-q', '-W', '--keep-going', '-d', str(src.parent / 'cache'), str(src), str(args.out)])
        theme = importlib.metadata.distribution('sphinx-rtd-theme')
        license_file = next(p for p in theme.files if p.name == 'LICENSE')
        shutil.copy2(theme.locate_file(license_file), args.out / 'LICENSE-sphinx-rtd-theme.txt')
        return status


if __name__ == '__main__':
    raise SystemExit(main())
