# Live vision

Check camera preview first. Initialize once and let exposure settle. Capture one frame per iteration and finish all detection before drawing. Send previews using `img.flush()`. Close the camera in `finally`.

Use RGB565 for [colors](example:live_color). Try grayscale for [QR](example:live_qr), [barcodes](example:live_barcode), [AprilTag](example:live_tag) and [shapes](example:live_shapes). These algorithms need no neural network weights. Improve focus and lighting before tuning thresholds.
