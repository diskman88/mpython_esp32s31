# BLE and ESP-NOW

Check `network.ble` and `network.espnow` on the installed build. A frozen wrapper alone does not guarantee the native driver.

## BLE discovery

Run [advertising](example:ble_advertise) and observe the name with a phone or a second board running [scan](example:ble_observe). This is discovery without pairing. RSSI varies with orientation and obstacles.

## ESP-NOW unicast

Run the [receiver](example:espnow_receive) first. Copy its 12 hex STA MAC digits to TARGET on the [sender](example:espnow_send). Ensure both boards use the same channel. Compare the link acknowledgment with the actual payload. An access point can determine the channel. Use public test data and preserve existing Wi-Fi sessions.

Use the default ESP-NOW rate. ESP-IDF 6 configures rates per peer. This port does not support the global `config(rate=...)` setting.
