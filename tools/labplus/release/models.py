# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Build local review ZIPs from pinned components, outside the web root."""
import argparse
import ast
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

FACE = {
    'human_face_detect_msr_s8_v1.espdl': '2bbaaf17f39ce9ee547abf5ffdc6d8fcd1844009a0d26878d7bfb33451f16211',
    'human_face_detect_mnp_s8_v1.espdl': '5b7fedcff59dbe69d1935d6d206bf371fc18b5dd9176320ef69c9f05ee83af55',
    'human_face_feat_mfn_s8_v1.espdl': 'a90cbb14ddc731921931751581df9e5dfa32354435e5daf7cfb4a5dd47058945',
}
FACE_GUIDE = '''# 乐动掌控Max · 人脸身份识别

适用板型为 LABPLUS_LEDONG_MAX_S31，需固件提供 espdl.FaceRecognizer。按本项目选型使用 ESP-DL 的 p4 目录模型，MSR 和 MNP 定位人脸，MFN 提取特征用于身份比对。

1. 把 flash 目录中的三个 .espdl 文件复制到板上 /flash/ 根目录。总计 1,486,416 字节，还需留出照片和运行内存。
2. 获得授权后，准备两张各有一张清晰正脸的基线 JPEG，分别保存到 /flash/alice.jpg 和 /flash/bob.jpg。示例把两人登记为 ID 1 和 2。
3. 离线比对时再准备一张 /flash/query.jpg，运行 examples/face_identity.py。接入摄像头实时识别时运行 examples/face_identity_lcd.py，无需 query.jpg。
4. 人脸登记仅在当前识别器有效，释放或重启后重新登记。本包不含人物照片、特征库或固件。请勿将个人照片随模型公开分发。

模型参考 https://github.com/espressif/esp-dl/tree/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models
模型组件许可和示例许可见 licenses 目录。本次仅做文件和示例一致性检查。
'''
GUIDE = '''# 乐动掌控Max · 模型资源核对包

本包汇总项目 models 目录、人脸身份识别所需的三个权重、MobileNetV2 和 ESP-SR 语音文件。catalog.json 按示例记录目标路径、大小和 SHA-256。请选择实际需要的文件复制到板上，避免一次性传入全部模型。没有关联示例的文件不保证可用于此板。人脸示例说明见 face_identity/README.md。

本包供内部核对，公开下载前请逐项确认模型及数据集的再分发条件。个人照片、密钥和固件均不包含在包中。

语音识别和语音合成分别使用 srmodels.bin 和 esp_tts_voice_data_xiaole.dat，按需放入 /flash/models/。

'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive(dest, files):
    files['SHA256SUMS.txt'] = ''.join(sha(data) + '  ' + name + '\n' for name, data in sorted(files.items())).encode()
    with zipfile.ZipFile(dest, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for name, data in sorted(files.items()):
            bundle.writestr(name, data)
    with zipfile.ZipFile(dest) as bundle:
        if set(bundle.namelist()) != set(files) or any(bundle.read(k) != v for k, v in files.items()):
            raise ValueError('Archive verification failed')
    print(dest, dest.stat().st_size, sha(dest.read_bytes()))


def identity(base, board):
    files = {'licenses/examples/LICENSE': Path('LICENSE').read_bytes(), 'README.md': FACE_GUIDE.encode()}
    for name, expected in FACE.items():
        group = 'human_face_detect' if 'detect' in name else 'human_face_recognition'
        blob = (base / group / 'models/p4' / name).read_bytes()
        if sha(blob) != expected:
            raise ValueError('Unexpected model ' + name)
        files['flash/' + name] = blob
        files['licenses/' + group + '/LICENSE'] = (base / group / 'LICENSE').read_bytes()
    for example in ['face_identity', 'face_identity_lcd']:
        src = Path('example/03-Machine-Learning/00-ESP-DL') / (example + '.py')
        text = src.read_text(encoding='utf8')
        ast.parse(text)
        published = next(e['code'] for e in board['examples'] if e['id'] == example)
        if not all(n in text for n in FACE) or published.strip() != text.strip():
            raise ValueError('Snapshot differs from ' + example)
        files['examples/' + src.name] = src.read_bytes()
    return files


def inventory(files, pack, board):
    index = {}
    for key, data in files.items():
        path = Path(key)
        if path.suffix not in {'.espdl', '.tflite', '.bin', '.dat'}:
            continue
        meta = files.get(path.with_suffix('.json').as_posix())
        if path.name in index or (meta and json.loads(meta)['sizeBytes'] != len(data)):
            raise ValueError('Duplicate or invalid model ' + key)
        index[path.name] = dict(file=key, bytes=len(data), sha256=sha(data), examples=[])
    for example in board['examples']:
        for target in example['requires'].get('files', []):
            path = Path(target)
            if path.suffix in {'.espdl', '.tflite', '.bin', '.dat'}:
                index[path.name]['examples'].append(dict(id=example['id'], target=target))
    return dict(board=board['id'], firmware=pack['firmwareVersion'], snapshotVersion=pack['snapshotVersion'],
                files=list(index.values()), missing={})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('esp_dl_models', type=Path, help='ESP-DL models at 6d3c4da1087d35916858dd0f9b3e9d6a85186e11')
    parser.add_argument('esp_sr', type=Path, help='ESP-SR 2.6.0 component folder')
    args = parser.parse_args()
    out = args.out.resolve()
    snapshot = args.snapshot.resolve()
    if out.is_relative_to(Path.cwd()) or out.is_relative_to(snapshot.parent.parent):
        raise ValueError('Use a separate review directory outside the checkout and web root')
    out.mkdir(parents=True)
    pack = json.loads(snapshot.read_bytes())
    board, = pack['boards']
    if board['id'] != 'LABPLUS_LEDONG_MAX_S31':
        raise ValueError('Unsupported board')
    base = args.esp_dl_models
    face = identity(base, board)
    files = {'licenses/project/LICENSE': Path('LICENSE').read_bytes(), 'README.md': GUIDE.encode()}
    for key in subprocess.check_output(['git', 'ls-files', 'models'], text=True).splitlines():
        path = Path(key)
        if path.is_symlink() or (path.suffix not in {'.md', '.json', '.espdl', '.tflite', '.dat'}
                                 and path.name not in {'LICENSE', 'UPSTREAM_LICENSE'}):
            raise ValueError(key)
        files[key] = path.read_bytes()
    for key, data in face.items():
        files['face_identity/' + key] = data
    mobile = 'imagenet_cls_mobilenetv2_s8_v1.espdl'
    weights = (base / 'imagenet_cls/models/p4' / mobile).read_bytes()
    if sha(weights) != 'd55895389251f10289c629d568b1b52afe6403d9589b0c063f890df86eb120c7':
        raise ValueError('MobileNetV2 mismatch')
    files['models/imagenet_cls/' + mobile] = weights
    files['licenses/imagenet_cls/LICENSE'] = (base / 'imagenet_cls/LICENSE').read_bytes()
    voice = 'esp_tts_voice_data_xiaole.dat'
    subprocess.run([sys.executable, '-B', 'tools/audio/pack_sr_models.py', args.esp_sr, out / 'srmodels.bin'],
                   check=True)
    files['models/audio/srmodels.bin'] = (out / 'srmodels.bin').read_bytes()
    files['models/audio/' + voice] = (args.esp_sr / 'esp-tts/esp_tts_chinese' / voice).read_bytes()
    files['licenses/esp-sr/LICENSE'] = (args.esp_sr / 'LICENSE').read_bytes()
    catalog = inventory(files, pack, board)
    files['catalog.json'] = json.dumps(catalog, ensure_ascii=False, indent=2).encode()
    archive(out / 'ledong-max-face-identity.zip', face)
    archive(out / 'ledong-max-models-review.zip', files)


if __name__ == '__main__':
    main()
