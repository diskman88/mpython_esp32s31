# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Publish endpoint state and run explicitly registered local actions."""
import json
from siot import MqttClient
from smart_home_rules import SmartHomeRules


class SmartHomeMQTT:
    def __init__(self, server, client_id, user, password, topic_key, port=1883,
                 keepalive=15, now_ms=None, ssl=None):
        if not topic_key or any(c in topic_key for c in "+#/"):
            raise ValueError("invalid topic key")
        self.topic = "sh/v1/" + topic_key
        self.client = MqttClient()
        self._params = (server, client_id, port, user, password)
        self._ssl = ssl
        self._keepalive = keepalive
        self.endpoints = {}
        self.rules = SmartHomeRules(self, now_ms)

    @property
    def connected(self):
        return self.client.connected()

    def connect(self):
        self.client.connect(*self._params, ssl=self._ssl, keepalive=self._keepalive)
        try:
            for key in self.endpoints:
                self._announce(key)
        except Exception:
            self.disconnect()
            raise

    def disconnect(self):
        self.client.disconnect()

    def _publish(self, channel, endpoint_id, data, **extra):
        packet = dict(msg_type="smart_home", channel=channel, endpoint_id=endpoint_id, data=data)
        packet.update(extra)
        self.client.publish(self.topic, json.dumps(packet))

    def register_endpoint(self, endpoint_id, device_type, read_state=None, actions=None, capabilities=None):
        handlers = dict(actions or {})
        if not endpoint_id or not all(callable(h) for h in handlers.values()):
            raise ValueError("invalid endpoint")
        self.endpoints[endpoint_id] = (device_type, read_state, handlers, capabilities)
        if self.connected:
            self._announce(endpoint_id)

    def _announce(self, key):
        kind, reader, actions, caps = self.endpoints[key]
        self._publish("register", key, {"device_type": kind, "capabilities": caps or {"actions": list(actions)}})

    def publish_state(self, endpoint_id, data):
        self._publish("state", endpoint_id, data)

    def publish_event(self, endpoint_id, event, data=None):
        self._publish("event", endpoint_id, data or {}, event=event)

    def execute_action(self, endpoint_id, action, data, source="manual", rule_id=None):
        _, reader, actions, _ = self.endpoints[endpoint_id]
        result = actions[action](data)
        if self.connected and reader:
            self.publish_state(endpoint_id, reader())
        return result

    def add_rule(self, rule, reader):
        self.rules.add_rule(rule, reader)

    def add_event(self, *args, **kwargs):
        self.rules.add_event(*args, **kwargs)

    def check_msg(self):
        self.rules.tick()
        if self.connected:
            self.client.mqtt_check_msg()
