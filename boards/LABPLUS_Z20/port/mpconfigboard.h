#ifndef MICROPY_HW_BOARD_NAME
#define MICROPY_HW_BOARD_NAME "LABPLUS_Z20"
#endif

#ifndef MICROPY_HW_MCU_NAME
#define MICROPY_HW_MCU_NAME "ESP32S3"
#endif

#define MICROPY_HW_USB_MANUFACTURER_STRING "ESP-VISION"
#define MICROPY_HW_USB_PRODUCT_FS_STRING "ESP-VISION " MICROPY_HW_BOARD_NAME
#define MICROPY_HW_ENABLE_USBDEV (1)
#define MICROPY_HW_USB_CDC (1)
#define MICROPY_HW_USB_CDC_DTR_RTS_BOOTLOADER (1)
// Present the software reset protocol as USB-Serial/JTAG so esptool selects
// its USBJTAGSerialReset sequence. This OTG device does not expose JTAG.
#define MICROPY_HW_USB_PID (0x1001)
#define MICROPY_HW_ESP_USB_SERIAL_JTAG (0)
#define MICROPY_HW_ENABLE_USB_RUNTIME_DEVICE (0)
#define MICROPY_HW_ENABLE_UART_REPL (0)

#define MICROPY_HW_USB_MSC (1)

#define MICROPY_HW_USB_UVC (0)
#define MICROPY_HW_USB_MSC_INTERFACE_STRING "LABPLUS_Z20 Flash"
#define MICROPY_HW_USB_MSC_INQUIRY_VENDOR_STRING "ESPVIS"
#define MICROPY_HW_USB_MSC_INQUIRY_REVISION_STRING "1.00"

#define MICROPY_PY_ESPNOW (1)
#define MICROPY_PY_BLUETOOTH (1)
#define MICROPY_PY_NETWORK_WLAN (1)
#define MICROPY_HW_ENABLE_SDCARD (0)
#define ESP_VISION_HAS_IMAGE_CODEC (1)

// UART0 shares both pins with the codec, IMU and magnetometer.
#define MICROPY_HW_I2C0_SCL (43)
#define MICROPY_HW_I2C0_SDA (44)
#define MICROPY_HW_ESP_NEW_I2C_DRIVER (1)
#define ESP_VISION_SHARED_BOARD_I2C0 (1)
#define ESP_VISION_BOARD_I2C0_FREQ_HZ (100000)

// Keep optional expansion buses off the panel and octal PSRAM pins.
#define MICROPY_HW_I2C1_SCL (7)
#define MICROPY_HW_I2C1_SDA (8)
#define MICROPY_HW_SPI2_SCK (17)
#define MICROPY_HW_SPI2_MISO (18)
#define MICROPY_HW_SPI2_MOSI (48)

// Board Manager uses LEDC channel 7 and timer 3 for the LCD backlight.
#define MICROPY_HW_PWM_CHANNELS (7)
#define MICROPY_HW_PWM_TIMERS (3)

// TinyUSB's FreeRTOS OSAL can call portYIELD_FROM_ISR() while FreeRTOS.h is
// still including the Xtensa port headers. Define this trace hook before
// portmacro.h expands it; FreeRTOS.h normally provides the same no-op later.
#ifndef traceISR_EXIT_TO_SCHEDULER
#define traceISR_EXIT_TO_SCHEDULER()
#endif
