# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""SIoT and EduCore adapters over the pinned MicroPython MQTT client."""
import time
from umqtt.simple import MQTTClient, MQTTException


def _bytes(value):
    return value.encode() if isinstance(value, str) else value


class iot(MQTTClient):
    def __init__(self, client_id, server, port=0, user=None, password=None, keepalive=0,
                 ssl=None, ssl_params=None):
        if password and not user:
            raise ValueError("MQTT username required")
        super().__init__(_bytes(client_id), server, port, _bytes(user), _bytes(password or ""),
                         keepalive, ssl, ssl_params or {})
        self._callbacks = {}
        self._fallback = None
        super().set_callback(self._dispatch)

    def set_callback(self, callback):
        self._fallback = callback

    def _dispatch(self, topic, data):
        callback = self._callbacks.get(topic, self._fallback)
        if callback:
            callback(topic, data)

    def subscribe(self, topic, callback, qos=0):
        topic = _bytes(topic)
        if not callable(callback) or b"+" in topic or b"#" in topic:
            raise ValueError("use a literal topic and callable")
        old = self._callbacks.get(topic)
        self._callbacks[topic] = callback
        try:
            self.getsubscribe(topic, qos)
        except Exception:
            if old is None:
                del self._callbacks[topic]
            else:
                self._callbacks[topic] = old
            raise

    def getsubscribe(self, topic, qos=0):
        if qos not in (0, 1):
            raise ValueError("expected QoS 0 or 1")
        super().subscribe(_bytes(topic), qos)

    def publish(self, topic, msg, retain=False, qos=0):
        if qos not in (0, 1):
            raise ValueError("expected QoS 0 or 1")
        super().publish(_bytes(topic), _bytes(msg), retain, qos)

    def stop(self):
        if self.sock is not None:
            try:
                self.disconnect()
            except Exception:
                self.sock.close()
                raise
            finally:
                self.sock = None

    def loop(self):
        last = time.ticks_ms()
        while self.sock is not None:
            self.check_msg()
            if self.keepalive and time.ticks_diff(time.ticks_ms(), last) >= self.keepalive * 500:
                self.ping()
                last = time.ticks_ms()
            time.sleep_ms(20)


class MqttClient:
    def __init__(self):
        self.client = None
        self._messages = {}

    def connect(self, server, client_id=None, port=0, user=None, password=None, psd=None,
                ssl=None, keepalive=60):
        if self.client is not None:
            raise OSError("disconnect first")
        if not client_id:
            import binascii
            from machine import unique_id
            client_id = binascii.hexlify(unique_id()).decode().upper()
        client = iot(client_id, server, port, user, psd if password is None else password,
                     keepalive, ssl)
        try:
            client.connect(timeout=10)
        except Exception:
            if client.sock is not None:
                client.sock.close()
            raise
        self.client = client
        self._last = time.ticks_ms()

    def connected(self):
        return self.client is not None

    def disconnect(self):
        client = self.client
        self.client = None
        self._messages.clear()
        if client:
            client.stop()

    def _require(self):
        if not self.connected():
            raise OSError("MQTT disconnected")
        return self.client

    def publish(self, topic, content):
        self._require().publish(topic, content if isinstance(content, bytes) else str(content))

    def subscribe(self, topic, callback=None):
        def receive(key, data):
            self._messages[key] = data.decode()
            if callback:
                callback()

        key = _bytes(topic)
        self._require().subscribe(key, receive)
        self._messages.setdefault(key, None)

    received = subscribe

    def message(self, topic):
        key = _bytes(topic)
        if key not in self._messages:
            self.subscribe(key)
        return self._messages[key]

    def mqtt_check_msg(self):
        client = self._require()
        try:
            if client.keepalive and time.ticks_diff(time.ticks_ms(), self._last) >= client.keepalive * 500:
                client.ping()
                self._last = time.ticks_ms()
            return client.check_msg()
        except OSError:
            self.client = None
            self._messages.clear()
            client.sock.close()
            raise

    mqtt_heartbeat = mqtt_check_msg
