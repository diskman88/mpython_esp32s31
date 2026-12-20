# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from tinywebio import Server
from mpython import button_a
import network

sta = network.WLAN(network.STA_IF)
if not sta.isconnected():
    raise OSError("Connect Wi-Fi first")

server = Server()


@server.route("/key")
def key(request, response, board):
    response.make({"pressed": button_a.is_pressed()})


address = sta.ifconfig()[0]
server.start(host=address, port=8888)
try:
    print("http://%s:8888/key" % address)
    server.poll()
finally:
    server.stop()
