# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Cooperative edge-triggered automation. Call tick() from the main loop."""
import time

_COMPARE = {
    "<": lambda a, b: a < b, "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
}


class SmartHomeRules:
    def __init__(self, owner=None, now_ms=None):
        self.owner = owner
        self._now = now_ms or time.ticks_ms
        self.rules = {}

    def add_event(self, event_id, reader, operator, value, callback, debounce_ms=500, cooldown_ms=3000):
        if not event_id or not callable(reader) or not callable(callback) or operator not in _COMPARE:
            raise ValueError("invalid event")
        if any(not isinstance(t, int) or t < 0 for t in (debounce_ms, cooldown_ms)):
            raise ValueError("invalid timing")
        self.rules[event_id] = {
            "read": reader, "match": _COMPARE[operator], "target": value, "call": callback,
            "debounce": debounce_ms, "cooldown": cooldown_ms, "last": None,
            "start": None, "active": False,
        }

    def add_rule(self, rule, reader):
        if self.owner is None or not rule.get("actions"):
            raise ValueError("missing owner or actions")
        key = rule["rule_id"]
        trigger = rule["trigger"]
        actions = [(a["endpoint_id"], a["action"], a.get("data", {})) for a in rule["actions"]]

        def execute():
            for endpoint, action, data in actions:
                self.owner.execute_action(endpoint, action, data, source="local_rule", rule_id=key)

        self.add_event(key, reader, trigger["operator"], trigger["value"], execute,
                       rule.get("debounce_ms", 0), rule.get("cooldown_ms", 0))
        self.rules[key]["enabled"] = rule.get("enabled", True)

    def remove_rule(self, rule_id):
        self.rules.pop(rule_id, None)

    def tick(self):
        now = self._now()
        for key in tuple(self.rules):
            event = self.rules.get(key)
            if not event or not event.get("enabled", True):
                continue
            try:
                match = event["match"](event["read"](), event["target"])
            except Exception:
                event["start"] = None
                raise
            if not match:
                event["start"] = None
                event["active"] = False
                continue
            if event["active"]:
                continue
            if event["start"] is None:
                event["start"] = now
            if time.ticks_diff(now, event["start"]) < event["debounce"]:
                continue
            if event["last"] is not None and time.ticks_diff(now, event["last"]) < event["cooldown"]:
                continue
            event["active"] = True
            event["last"] = now
            event["call"]()
