# From Wi-Fi to MQTT

Use [scan](example:wifi_signal) and [station](example:wifi_station). Keep credentials in your local copy. Check the IP and retain the connection for the next script. Reconnect after a reboot if necessary.

## Follow the message

Use a broker you control on a trusted LAN. Port 1883 is plaintext. Use only test data and a unique client ID. Set BROKER to the host or IP. Subscribe to the exact topic before publishing. Start with [loopback](example:mqtt_loopback), then [publish light](example:mqtt_light) to lab/desk01/light and [receive commands](example:mqtt_receive) on lab/desk01/command. Poll `mqtt_check_msg()` regularly. The callback takes no arguments and reads `message(topic)`.

Check the address, port, permissions, client ID and case-sensitive topic if messages are missing. Try [HTTP](example:http_status) from a browser or [UDP](example:udp_echo) entirely on the board.
