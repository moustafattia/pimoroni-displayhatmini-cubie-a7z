#!/usr/bin/env python3
"""
Test the Pimoroni Display HAT Mini on a Radxa Cubie A7Z.

Draws colored screens and text, reads button presses.
Run after setup/install.sh and reboot.

Usage:
    python3 examples/test_display.py

Press Ctrl+C to exit.
"""

import sys
import time

sys.path.insert(0, ".")

from driver.st7789_spi import ST7789SpiDriver
from driver.buttons import ButtonReader, Button

# --- Cubie A7Z pin mapping for Pimoroni Display HAT Mini ---
# See README.md for the full pin table.

DISPLAY_PINS = {
    "spi_bus": 1,
    "spi_device": 0,
    "spi_speed_hz": 60_000_000,
    "dc_chip": "gpiochip0",
    "dc_line": 109,        # PD13 / PIN_21 (MISO freed by custom overlay)
    "cs_chip": "gpiochip0",
    "cs_line": 110,         # PIN_26 (software CS)
    "backlight_chip": "gpiochip1",
    "backlight_line": 35,   # PIN_33
}

BUTTON_PINS = {
    Button.A: ("gpiochip0", 34),   # PIN_29
    Button.B: ("gpiochip0", 35),   # PIN_31
    Button.X: ("gpiochip0", 36),   # PIN_36 (needs I2S0 disabled)
    Button.Y: ("gpiochip0", 313),  # PIN_18
}


def rgb565_text_frame(width, height, text, bg=(0, 0, 0), fg=(255, 255, 255)):
    """Create a simple RGB565 frame with centered text (no PIL needed)."""
    bg565 = ((bg[0] & 0xF8) << 8) | ((bg[1] & 0xFC) << 3) | (bg[2] >> 3)
    pixel = bytes([(bg565 >> 8) & 0xFF, bg565 & 0xFF])
    return pixel * (width * height)


def main():
    print("=== Pimoroni Display HAT Mini Test ===")
    print()

    # Init display
    print("Initializing display...")
    display = ST7789SpiDriver(**DISPLAY_PINS)
    display.init()
    display.set_backlight(True)
    print("Display ready (320x240, 60MHz SPI)")

    # Show color sequence
    colors = [
        ("Red", 255, 0, 0),
        ("Green", 0, 255, 0),
        ("Blue", 0, 0, 255),
        ("White", 255, 255, 255),
        ("Yellow", 255, 255, 0),
    ]

    for name, r, g, b in colors:
        print(f"  Filling {name}...")
        display.fill(r, g, b)
        time.sleep(0.5)

    display.fill(0, 0, 0)
    print("Color test done.")
    print()

    # Init buttons
    print("Initializing buttons...")

    def on_press(button, data):
        color_map = {
            Button.A: (255, 0, 0),    # Red
            Button.B: (0, 255, 0),    # Green
            Button.X: (0, 0, 255),    # Blue
            Button.Y: (255, 255, 0),  # Yellow
        }
        r, g, b = color_map.get(button, (255, 255, 255))
        display.fill(r, g, b)
        print(f"  Button {button.value} pressed -> {['Red','Green','Blue','Yellow'][list(Button).index(button)]}")

    def on_long_press(button, data):
        display.fill(255, 255, 255)
        print(f"  Button {button.value} LONG PRESS -> White")

    reader = ButtonReader(
        pins=BUTTON_PINS,
        on_press=on_press,
        on_long_press=on_long_press,
    )
    reader.start()
    print("Buttons ready. Press buttons to change colors.")
    print("Press Ctrl+C to exit.")
    print()

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nExiting...")
    finally:
        reader.stop()
        display.fill(0, 0, 0)
        display.set_backlight(False)
        display.cleanup()
        print("Cleaned up.")


if __name__ == "__main__":
    main()
