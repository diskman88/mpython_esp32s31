# mPython IoT and MQTT

[掌控 IoT](https://iot.mpython.cn/) is an online service. Use your existing Labplus board as an MQTT client. The similarly named ESP32-C2 controller is a separate hardware product.

## Prepare the project

Create a project and one device per board. Reserve separate topics for tests, sensor data and commands. Copy the complete case-sensitive topic into TOPIC. Check publish and subscribe permissions. Set USER and PASSWORD locally using device credentials. Keep web passwords and secrets out of chat and shared code.

Run the wifi_station example in the network chapter first. Legacy firmware uses iot.mpython.cn on port 1883. Confirm the broker and transport in the device console. These examples use plaintext. Use only temporary credentials and non-sensitive data in permitted labs. HTTPS on the website does not protect MQTT. If TLS is required, configure certificate verification before connecting. Changing the port alone is insufficient.

## Check delivery

Run [the echo test](example:mpython_iot_check). Subscribe before publishing. Only a matching topic and probe produces MQTT echo OK. Use an assigned CLIENT_ID if required, otherwise the example uses a board-specific ID. Use separate clients if self-delivery is disabled.

## Publish readings

Run [ADC telemetry](example:mpython_iot_adc) using a verified native ADC GPIO and safe voltage. Cover and uncover a light sensor and compare five raw readings in the console. Calibrate before reporting physical units.

## Receive on another board

Run [the subscriber](example:mpython_iot_receive) first with LED_GPIO left at None. Publish on the same topic from the sender. For a separate LED experiment, change to a dedicated command topic and verify the current-limited active-high LED and output GPIO. Send plain text 1 or 0. Ctrl+C ends the experiment.

## Troubleshoot

Check connectivity, permissions and topic spelling. Keep calling check_msg(). QoS 0 does not confirm delivery. Avoid duplicate client IDs. The subscriber pings periodically and resubscribes after I/O failures with delays of 2, 4 and 8 seconds. Restore Wi-Fi first. For SIoT, Easy IoT or private brokers, review transport, authentication, topic and payload requirements separately.
