# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Explicit local GET routes with bounded requests and no remote code execution."""
import json
import socket


class Request:
    def __init__(self, path):
        self.path = path


class Response:
    def __init__(self):
        self.body = b""

    def make(self, data):
        self.body = json.dumps(data).encode()


class Server:
    def __init__(self):
        self._routes = {}
        self._listener = None

    def route(self, url):
        if not url.startswith("/") or url in self._routes:
            raise ValueError("invalid or duplicate path")

        def register(handler):
            self._routes[url] = handler
            return handler
        return register

    def start(self, gui=None, port=8888, host="127.0.0.1"):
        if self._listener is not None:
            raise OSError("already started")
        sock = socket.socket()
        try:
            sock.bind((host, port))
            sock.listen(2)
        except Exception:
            sock.close()
            raise
        self._listener = sock
        self._board = gui

    def poll(self):
        if self._listener is None:
            raise OSError("not started")
        client, _ = self._listener.accept()
        try:
            client.settimeout(2)
            buf = bytearray()
            while len(buf) < 2048 and buf.find(b"\r\n\r\n") < 0:
                chunk = client.recv(256)
                if not chunk:
                    return
                buf.extend(chunk)
            status = "400 Bad Request"
            response = Response()
            if len(buf) <= 2048 and buf.find(b"\r\n\r\n") >= 0:
                parts = bytes(buf).split(b"\r\n", 1)[0].split()
                if len(parts) == 3 and parts[0] == b"GET":
                    path = parts[1].decode()
                    handler = self._routes.get(path)
                    if handler:
                        handler(Request(path), response, self._board)
                        status = "200 OK"
                    else:
                        status = "404 Not Found"
            head = "HTTP/1.0 %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n"
            client.sendall((head % (status, len(response.body))).encode() + response.body)
        finally:
            client.close()

    def start_foreground(self, gui=None, port=8888):
        self.start(gui, port)
        try:
            while self._listener is not None:
                self.poll()
        finally:
            self.stop()

    def stop(self):
        if self._listener is not None:
            self._listener.close()
            self._listener = None
