# Image processing without a camera

Pixels start at the top left, with x increasing right and y down. Use RGB565 for color and grayscale for intensity. [Statistics](example:vision_stats) should give 120 for equal areas of 40 and 200. Try [thresholding](example:vision_threshold), median filtering and morphology. [Frame difference](example:vision_delta) can show both the old and new location.

Use [red blobs](example:vision_colors) to explore LAB or [QR round trip](example:vision_qr_roundtrip) to check encoding and decoding. Replace the canvas with `image.load(path)` or `sensor.snapshot()` when ready. Many operations mutate the source. Copy only when needed. Process before drawing and send previews with `img.flush()`.
