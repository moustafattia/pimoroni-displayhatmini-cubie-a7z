"""
Pimoroni Display HAT Mini driver for Allwinner-based boards.

Drives the ST7789 display (320x240) and reads 4 buttons via spidev + gpiod,
without the Pi-specific displayhatmini library.
"""

from driver.st7789_spi import ST7789SpiDriver
from driver.gpiod_compat import HAS_GPIOD, open_chip, request_output, request_input
from driver.buttons import ButtonReader, Button

__all__ = [
    "ST7789SpiDriver",
    "ButtonReader",
    "Button",
    "HAS_GPIOD",
    "open_chip",
    "request_output",
    "request_input",
]
