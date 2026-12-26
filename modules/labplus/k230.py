# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Labplus AI Camera 4.0 (K230/K230D), streaming UART protocol."""
import json
import time

_MODES = {
    "preview": 0, "face": 1, "object": 2, "hand": 3, "gesture": 4,
    "qrcode": 5, "person": 6, "fall": 7, "plate": 8, "pose": 10,
    "posture": 11, "apriltag": 15, "barcode": 23, "dynamic_gesture": 25,
    "blink": 27, "expression": 28, "color_count": 29, "face_recognition": 31,
    "lab_color": 22, "classify": 32, "detect": 33, "line": 41,
}
_HEADER = b"\xbb\xaa"
_MAX_TEXT = 2048


def _lab_payload(bounds):
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 6:
        raise ValueError("expected Lmin,Lmax,Amin,Amax,Bmin,Bmax")
    for i, low, high in ((0, 0, 100), (2, -128, 127), (4, -128, 127)):
        a, b = bounds[i:i + 2]
        if type(a) is not int or type(b) is not int or not low <= a <= b <= high:
            raise ValueError("invalid LAB range")
    return json.dumps(list(bounds)).encode()


def _model_payload(options):
    if not isinstance(options, dict):
        raise ValueError("expected camera model configuration")
    path = options.get("kmodel_path")
    labels = options.get("labels")
    if (not isinstance(path, str) or not path.startswith(("/data/", "/sdcard/"))
            or not path.endswith(".kmodel") or ".." in path.split("/")):
        raise ValueError("expected camera-side .kmodel path")
    if not isinstance(labels, list) or not labels or not all(isinstance(s, str) and s for s in labels):
        raise ValueError("expected nonempty label strings")
    config = {"kmodel_path": path, "labels": labels, "confidence_threshold": 0.3,
              "nms_threshold": 0.45, "max_boxes_num": 50}
    for key in options:
        if key not in config:
            raise ValueError("unknown model option")
    config.update(options)
    for key in ("confidence_threshold", "nms_threshold"):
        value = config[key]
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError(key)
    if type(config["max_boxes_num"]) is not int or config["max_boxes_num"] <= 0:
        raise ValueError("max_boxes_num")
    return json.dumps(config).encode()


class K230:
    """AI摄像头4.0。传入已配置的 UART，默认 1152000 8N1，建议 rxbuf=4096。"""

    def __init__(self, uart):
        self._uart = uart
        self._buf = bytearray()
        self._mode = None
        self._heartbeat = None
        self._partial = None

    def _write(self, frame):
        if self._uart.write(frame) != len(frame):
            raise OSError("K230 short write")

    def _command(self, cmd, kind, arg=0):
        frame = b"\xaa\xbb\x01" + bytes((cmd, kind, arg)) + bytes(7)
        self._write(frame + bytes((sum(frame) & 255,)))

    def _discard(self):
        self._buf = bytearray()
        self._partial = None
        # Drain only the bytes already waiting, even if the camera streams continuously.
        remaining = self._uart.any()
        while remaining:
            chunk = self._uart.read(min(remaining, 256))
            if not chunk:
                break
            remaining -= len(chunk)

    def _frame(self):
        buf = self._buf
        # At most one bounded UART read per poll. Retain any subsequent frames.
        available = self._uart.any()
        if len(buf) < 23 + _MAX_TEXT and available:
            buf.extend(self._uart.read(min(512, available)) or b"")
        while len(buf) >= 2:
            start = bytes(buf).find(_HEADER)
            if start < 0:
                self._buf = bytearray(b"\xbb" if buf[-1] == 0xbb else b"")
                self._partial = None
                return None
            if start:
                self._buf = buf = buf[start:]
                self._partial = None
            size = 0
            if len(buf) >= 3:
                if buf[2] == 1:
                    size = 12
                elif buf[2] == 2:
                    if len(buf) >= 22:
                        size = 23 + (buf[20] << 8) + buf[21]
                else:
                    size = -1
            if 0 <= size <= 23 + _MAX_TEXT and (not size or len(buf) < size):
                now = time.ticks_ms()
                if self._partial is None:
                    self._partial = now
                if time.ticks_diff(now, self._partial) < 500:
                    return None
            elif 0 < size <= 23 + _MAX_TEXT:
                valid = (sum(buf[:11]) & 255) == buf[11] if size == 12 else buf[size - 1] == 0xab
                if valid:
                    frame = bytes(buf[:size])
                    self._buf = buf[size:]
                    self._partial = None
                    return frame
            self._partial = None
            self._buf = buf = buf[1:]
        return None

    def connect(self, timeout_ms=5000):
        """握手成功返回 True。超时抛出 OSError，不改变波特率或释放 UART。"""
        if type(timeout_ms) is not int or timeout_ms <= 0:
            raise ValueError("timeout_ms")
        self._mode = self._heartbeat = None
        self._discard()
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
            now = time.ticks_ms()
            if self._heartbeat is None or time.ticks_diff(now, self._heartbeat) >= 250:
                self._command(1, 255)
                self._heartbeat = now
            frame = self._frame()
            if frame and frame[2:5] == b"\x01\x01\xff":
                time.sleep_ms(100)
                return True
            time.sleep_ms(2)
        self._heartbeat = None
        raise OSError("K230 handshake timeout")

    def set_mode(self, mode, option=None):
        """选择模式。lab_color 传六个 LAB 阈值，classify 和 detect 传相机端模型配置字典，line 可传循线配置。"""
        if self._heartbeat is None:
            raise RuntimeError("call connect first")
        if mode not in _MODES:
            raise ValueError("unknown K230 mode")
        cmd = _MODES[mode]
        payload = None
        if mode == "lab_color":
            payload = _lab_payload(option)
        elif mode in ("classify", "detect"):
            payload = _model_payload(option)
        elif mode == "line":
            if option is None:
                option = {}
            if not isinstance(option, dict) or any(k not in ("color", "int", "zebra") for k in option):
                raise ValueError("line options")
            config = {"color": "black", "int": True, "zebra": True}
            config.update(option)
            if config["color"] not in ("black", "white") or any(type(config[k]) is not bool for k in ("int", "zebra")):
                raise ValueError("line options")
            payload = json.dumps(config).encode()
        elif mode == "color_count":
            if type(option) is not int or not 0 <= option <= 2:
                raise ValueError("color index")
        elif option is not None:
            raise ValueError("unexpected option")
        if payload is not None and len(payload) > 255:
            raise ValueError("K230 command exceeds 255 UTF-8 bytes")
        self._discard()
        self._mode = None
        if payload is not None:
            self._write(b"\xaa\xbb\x02" + bytes((cmd, 1, 0, 0, 0, len(payload))) + payload + b"\xab")
        else:
            self._command(cmd, 1, option or 0)
        self._mode = mode

    def _decode(self, frame):
        mode = self._mode
        if frame[2] == 2:
            text = frame[22:-1].decode()
            if mode == "lab_color":
                counts = json.loads(text)
                if not isinstance(counts, list) or not all(type(n) is int and n >= 0 for n in counts):
                    raise ValueError("invalid LAB counts")
                return {"num": sum(counts), "counts": counts}
            if mode in ("face", "hand", "person", "pose", "line", "classify", "detect"):
                value = json.loads(text)
                if not isinstance(value, dict):
                    raise ValueError("K230 result")
                return value
            return {"text": text}
        first, second = frame[5], frame[6]
        if first == 255:
            return {}
        if mode == "lab_color":
            return {"num": first}
        if mode == "object":
            return {"id": first, "score": second / 100, "num": frame[7]}
        if mode == "face_recognition" and first == 0xfe:
            return {"id": -1, "score": 0}
        if mode in ("face_recognition", "fall"):
            return {"id": first, "score": second / 100}
        if mode in ("face", "person", "hand", "color_count"):
            return {"num": second if first == 0xee and mode in ("person", "hand") else first}
        if mode == "blink":
            return {"blinks": first, "mouth": second}
        return {"id": first}

    def read(self, timeout_ms=0):
        """读取一条新结果并维护心跳。无新帧返回 None，明确未检测到目标返回空字典。"""
        if self._mode is None:
            raise RuntimeError("call set_mode first")
        if type(timeout_ms) is not int or timeout_ms < 0:
            raise ValueError("timeout_ms")
        start = time.ticks_ms()
        while True:
            now = time.ticks_ms()
            if time.ticks_diff(now, self._heartbeat) >= 1000:
                self._command(1, 255)
                self._heartbeat = now
            frame = self._frame()
            if frame and frame[3] == _MODES[self._mode] and frame[4] == 1:
                try:
                    return self._decode(frame)
                except ValueError:
                    pass
            if time.ticks_diff(time.ticks_ms(), start) >= timeout_ms:
                return None
            if not frame:
                time.sleep_ms(2)
