#!/usr/bin/env python3
"""
Test the Pimoroni Display HAT Mini with Pillow (PIL) rendering.

Draws text, shapes, and images using PIL, then pushes to the display.
Requires: pip install Pillow

Usage:
    python3 examples/test_with_pillow.py
"""

import sys
import time

sys.path.insert(0, ".")

from PIL import Image, ImageDraw, ImageFont
from driver.st7789_spi import ST7789SpiDriver

DISPLAY_PINS = {
    "spi_bus": 1,
    "spi_device": 0,
    "spi_speed_hz": 60_000_000,
    "dc_chip": "gpiochip0",
    "dc_line": 109,
    "cs_chip": "gpiochip0",
    "cs_line": 110,
    "backlight_chip": "gpiochip1",
    "backlight_line": 35,
}

WIDTH = 320
HEIGHT = 240


def pil_to_rgb565(image: Image.Image) -> bytes:
    """Convert a PIL RGB image to RGB565 bytes."""
    raw = image.tobytes()
    rgb565 = bytearray(image.size[0] * image.size[1] * 2)
    for i in range(0, len(raw), 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        j = (i // 3) * 2
        rgb565[j] = (val >> 8) & 0xFF
        rgb565[j + 1] = val & 0xFF
    return bytes(rgb565)


def main():
    print("Initializing display...")
    display = ST7789SpiDriver(**DISPLAY_PINS)
    display.init()
    display.set_backlight(True)

    # Create a PIL image
    img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 40))
    draw = ImageDraw.Draw(img)

    # Try to load a nice font, fall back to default
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except Exception:
        font_large = ImageFont.load_default()
        font_small = font_large

    # Draw content
    draw.text((20, 20), "Display HAT Mini", fill=(255, 255, 255), font=font_large)
    draw.text((20, 60), "on Radxa Cubie A7Z", fill=(180, 180, 255), font=font_small)
    draw.text((20, 85), "spidev + gpiod driver", fill=(150, 150, 150), font=font_small)

    # Draw colored rectangles
    draw.rectangle([(20, 120), (90, 160)], fill=(255, 0, 0))
    draw.rectangle([(100, 120), (170, 160)], fill=(0, 255, 0))
    draw.rectangle([(180, 120), (250, 160)], fill=(0, 0, 255))
    draw.rectangle([(260, 120), (300, 160)], fill=(255, 255, 0))

    # Labels
    draw.text((35, 170), "A", fill=(255, 100, 100), font=font_small)
    draw.text((115, 170), "B", fill=(100, 255, 100), font=font_small)
    draw.text((195, 170), "X", fill=(100, 100, 255), font=font_small)
    draw.text((270, 170), "Y", fill=(255, 255, 100), font=font_small)

    draw.text((20, 210), "320x240 landscape | ST7789 | 60MHz SPI", fill=(100, 100, 100), font=font_small)

    # Push to display
    pixel_data = pil_to_rgb565(img)
    display.draw_image(0, 0, WIDTH, HEIGHT, pixel_data)
    print("Image displayed. Waiting 15 seconds...")

    time.sleep(15)

    display.fill(0, 0, 0)
    display.set_backlight(False)
    display.cleanup()
    print("Done.")


if __name__ == "__main__":
    main()
