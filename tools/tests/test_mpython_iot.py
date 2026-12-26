# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Exercise classroom MQTT scripts with synthetic messages and no network access."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class PlatformLessons(unittest.TestCase):
    def setUp(self):
        self.time = Mock()
        self.time.ticks_ms.return_value = 100
        self.time.ticks_diff.side_effect = lambda a, b: a - b
        self.machine = Mock()
        self.machine.unique_id.return_value = b'board'
        self.factory = Mock()
        self.client = self.factory.return_value
        self.network = Mock()
        self.network.WLAN.return_value.isconnected.return_value = True

    def run_lesson(self, lesson, configured=True):
        folder = Path(__file__).resolve().parents[2] / 'example/labplus/network'
        path = folder / ('mpython_iot_' + lesson + '.py')
        code = path.read_text(encoding='utf8')
        if configured:
            for key in ('USER', 'PASSWORD', 'TOPIC'):
                code = code.replace(key + ' = ""', key + ' = "测试"')
            code = code.replace('GPIO = None', 'GPIO = 3')
        modules = {'time': self.time, 'machine': self.machine, 'network': self.network,
                   'umqtt.simple': SimpleNamespace(MQTTClient=self.factory)}
        with patch.dict(sys.modules, modules), patch('builtins.print'):
            exec(compile(code, str(path), 'exec'), {})

    def test_no_credentials(self):
        with self.assertRaises(ValueError):
            self.run_lesson('check', False)
        self.factory.assert_not_called()

    def test_loopback(self):
        def deliver():
            callback = self.client.set_callback.call_args.args[0]
            callback(*self.client.publish.call_args.args)
        self.client.check_msg.side_effect = deliver
        self.run_lesson('check')
        self.client.subscribe.assert_called_once_with('测试'.encode())
        self.client.disconnect.assert_called_once()
        self.assertEqual(self.factory.call_args.kwargs['user'], '测试'.encode())

    def test_telemetry(self):
        self.machine.ADC.return_value.read_u16.return_value = 3456
        self.run_lesson('adc')
        self.assertEqual(self.client.publish.call_count, 5)
        self.client.publish.assert_called_with('测试'.encode(), b'3456')
        self.machine.ADC.return_value.deinit.assert_called_once()

    def test_resubscribe_and_close(self):
        self.client.check_msg.side_effect = [OSError(), KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            self.run_lesson('receive')
        self.assertEqual(self.client.subscribe.call_count, 2)
        self.assertEqual(self.client.sock.close.call_count, 2)
        self.time.sleep.assert_called_once_with(2)
        self.machine.Pin.return_value.value.assert_called_with(0)
