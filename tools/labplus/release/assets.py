# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Stage board-independent files. Resolve board/API eligibility in the knowledge service."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from models import FACE

ROOT = Path(__file__).resolve().parents[3]
VOICE = 'esp_tts_voice_data_xiaole.dat'
MOBILE = 'imagenet_cls_mobilenetv2_s8_v1.espdl'
TUNES = {
    'orbit': ('星球环游', [60, 67, 72, 71, 67, 64, 62, 67, 65, 69, 74, 72, 69, 65, 64, 60]),
    'kite': ('风筝起飞', [64, 67, 69, 76, 74, 72, 69, 67, 62, 65, 69, 72, 71, 67, 64, 60]),
}


def melody(notes, ffmpeg):
    """Render an original two-phrase classroom tune. Encode via an external FFmpeg."""
    pcm = bytearray()
    for n in notes + [n + 5 for n in notes]:
        omega = 2 * math.pi * 440 * 2 ** ((n - 69) / 12) / 16000
        for i in range(4800):
            gain = min(1, i / 180, (4800 - i) / 600) * math.exp(-i / 4000)
            sample = 9000 * gain * (math.sin(omega * i) + .2 * math.sin(omega * i * 2))
            pcm.extend(struct.pack('<h', round(sample)))
    return subprocess.run([ffmpeg, '-v', 'error', '-f', 's16le', '-ar', '16000', '-ac', '1',
                           '-i', 'pipe:0', '-c:a', 'libmp3lame', '-b:a', '48k', '-f', 'mp3', 'pipe:1'],
                          input=pcm, stdout=subprocess.PIPE, check=True).stdout


def stage(dest, sr, dl=None, ffmpeg='ffmpeg'):
    dest = dest.resolve()
    if dest.is_relative_to(ROOT):
        raise ValueError('Use an external staging directory')
    dest.mkdir(parents=True)
    entries = []

    def add(category, name, data, title, target, cap, api, license_file=None, upstream=None, expected=None):
        sha = hashlib.sha256(data).hexdigest()
        if not data or (expected and sha != expected):
            raise ValueError('Invalid asset ' + name)
        folder = dest / category
        if upstream is None:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
            shutil.copyfile(license_file, folder / 'LICENSE')
        url = upstream or 'https://labplus.invalid/assets/' + category + '/' + name
        entries.append(dict(id=Path(name).stem, category=category, name=title, file=name, url=url,
                            source='upstream' if upstream else 'server', bytes=len(data), sha256=sha,
                            target=target, capability=cap, api=api))

    for key, (title, notes) in TUNES.items():
        name = key + '.mp3'
        add('music', name, melody(notes, ffmpeg), title, '/flash/music/' + name,
            'audio.playback', 'audio.play', ROOT / 'LICENSE')
    speech = dest / 'speech/recognition/srmodels.bin'
    speech.parent.mkdir(parents=True)
    subprocess.run([sys.executable, ROOT / 'tools/audio/pack_sr_models.py', sr, speech], check=True)
    add('speech/recognition', speech.name, speech.read_bytes(), '中文命令词与 Hi ESP 唤醒',
        '/flash/models/' + speech.name, 'audio.sr', 'audio.sr.init', sr / 'LICENSE')
    add('speech/synthesis', VOICE, (sr / 'esp-tts/esp_tts_chinese' / VOICE).read_bytes(), '小乐中文语音',
        '/flash/models/' + VOICE, 'audio.tts', 'audio.tts.generate', sr / 'LICENSE',
        expected='e4aaadc1566b984e3ffc47f654ff52ed3fb8f5af420ffb187bd8a8741706d382')
    for path in sorted((ROOT / 'models').rglob('*')):
        if path.suffix not in ('.espdl', '.tflite', '.dat'):
            continue
        sidecar = path.with_suffix('.json')
        meta = json.loads(sidecar.read_bytes()) if sidecar.exists() else {}
        if meta.get('sizeBytes', path.stat().st_size) != path.stat().st_size:
            raise ValueError(path.name)
        api = meta.get('api', 'espdl.Model')
        relative = path.relative_to(ROOT).as_posix()
        # Only mirror weights with an explicit distribution notice.
        notice = path.with_name('LICENSE')
        upstream = None if notice.is_file() else 'https://raw.githubusercontent.com/espressif/esp-vision/master/' + relative
        if path.name == 'pp_ocr_v6_det_s8.espdl':
            upstream = upstream.replace('/master/', '/3cbaff4ea142dbf2f1b53d98c4f6f395a7317b4a/')
        target = '/flash/' + ('pedestrian_detect/' if api == 'espdl.PedestrianDetect' else '') + path.name
        add('ai/' + meta.get('task', 'ocr'), path.name, path.read_bytes(), meta.get('name', path.stem),
            target, 'ai.' + api.split('.')[0], api, notice, upstream)
    if dl:
        for name, digest in FACE.items():
            group = 'human_face_detect' if 'detect' in name else 'human_face_recognition'
            add('ai/face/' + group, name, (dl / group / 'models/p4' / name).read_bytes(), name,
                '/flash/' + name, 'ai.face_recognition', 'espdl.FaceRecognizer', dl / group / 'LICENSE',
                expected=digest)
        add('ai/classification', MOBILE, (dl / 'imagenet_cls/models/p4' / MOBILE).read_bytes(), 'MobileNetV2',
            '/flash/' + MOBILE, 'ai.espdl', 'espdl.ImageNetCls', dl / 'imagenet_cls/LICENSE',
            expected='d55895389251f10289c629d568b1b52afe6403d9589b0c063f890df86eb120c7')
    if len(set(e['id'] for e in entries)) != len(entries):
        raise ValueError('Duplicate asset ID')
    (dest / 'catalog.json').write_text(json.dumps(dict(schemaVersion=1, assets=entries),
                                                  indent=2, ensure_ascii=False) + '\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('esp_sr', type=Path)
    parser.add_argument('--esp-dl', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    stage(args.out, args.esp_sr, args.esp_dl, args.ffmpeg)
