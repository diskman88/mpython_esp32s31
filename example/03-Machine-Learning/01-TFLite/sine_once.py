# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# INT8 scalar input and output for the bundled sine model only.
import tflite

x = 1.57
model = tflite.Model("/flash/sine.tflite")
try:
    print("Input:", model.input_shape, model.input_dtype)
    assert model.input_dtype[0] == "b" and model.output_dtype[0] == "b"

    def fill(buf, shape, dtype):
        q = round(x / model.input_scale[0]) + model.input_zero_point[0]
        buf[0] = max(-128, min(127, q)) & 255

    output = model.predict([fill])[0]
    raw = output.reshape((1,))[0]
    y = (raw - model.output_zero_point[0]) * model.output_scale[0]
    print("x =", x, "y =", y)
finally:
    model.deinit()
