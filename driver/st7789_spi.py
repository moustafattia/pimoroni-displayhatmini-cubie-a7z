"""
Low-level ST7789 display driver over spidev + gpiod.

Communicates with an ST7789/ST7789P3 display controller via Linux spidev
for SPI data transfer and libgpiod for DC, CS, and backlight control.

No dependency on RPi.GPIO or displayhatmini. Works on any Linux board
with spidev and gpiod (tested on Radxa Cubie A7Z with Allwinner A733).
"""

from __future__ import annotations

import time
from typing import Optional

from driver.gpiod_compat import HAS_GPIOD, open_chip, request_output

try:
    import spidev

    HAS_SPIDEV = True
except ImportError:
    spidev = None  # type: ignore[assignment]
    HAS_SPIDEV = False

# ST7789 command constants
_SWRESET = 0x01
_SLPOUT = 0x11
_NORON = 0x13
_INVON = 0x21
_DISPON = 0x29
_DISPOFF = 0x28
_CASET = 0x2A
_RASET = 0x2B
_RAMWR = 0x2C
_COLMOD = 0x3A
_MADCTL = 0x36

# MADCTL flags for landscape rotation (320x240 from native 240x320)
_MADCTL_LANDSCAPE = 0x60  # MV=1, MX=1 -> 90deg CW rotation

# SPI transfer chunk size (avoid kernel buffer limits)
_SPI_CHUNK_SIZE = 4096


class ST7789SpiDriver:
    """Drive an ST7789 display over spidev with gpiod GPIO control.

    Args:
        spi_bus: SPI bus number (e.g. 1 for /dev/spidev1.0).
        spi_device: SPI device number (e.g. 0).
        spi_speed_hz: SPI clock speed in Hz (max 62.5 MHz for ST7789).
        dc_chip: gpiod chip name for the DC (data/command) pin.
        dc_line: gpiod line number for DC.
        cs_chip: gpiod chip name for the CS (chip select) pin.
        cs_line: gpiod line number for CS.
        backlight_chip: gpiod chip name for the backlight pin.
        backlight_line: gpiod line number for backlight.
    """

    WIDTH = 320
    HEIGHT = 240

    def __init__(
        self,
        spi_bus: int,
        spi_device: int,
        spi_speed_hz: int,
        dc_chip: str,
        dc_line: int,
        cs_chip: str,
        cs_line: int,
        backlight_chip: str,
        backlight_line: int,
    ) -> None:
        self._spi: Optional[object] = None
        self._dc_line: Optional[object] = None
        self._cs_line: Optional[object] = None
        self._backlight_line: Optional[object] = None
        self._gpio_chips: list[object] = []

        # Open SPI
        if not HAS_SPIDEV:
            raise RuntimeError("spidev module is required: pip install spidev")
        self._spi = spidev.SpiDev()
        self._spi.open(spi_bus, spi_device)
        self._spi.max_speed_hz = spi_speed_hz
        self._spi.mode = 0
        try:
            self._spi.no_cs = True
        except OSError:
            pass  # Allwinner SPI driver doesn't support no_cs
        self._spi.bits_per_word = 8

        # Open GPIO lines
        if not HAS_GPIOD:
            raise RuntimeError("gpiod module is required: apt install python3-libgpiod")

        self._dc_line = self._request_output(dc_chip, dc_line, "st7789-dc")
        try:
            self._cs_line = self._request_output(cs_chip, cs_line, "st7789-cs")
            self._cs_line.set_value(1)  # CS idle high
        except Exception:
            self._cs_line = None  # Fall back to hardware CS
        self._backlight_line = self._request_output(
            backlight_chip, backlight_line, "st7789-bl",
        )

    def _request_output(self, chip_name: str, line_offset: int, consumer: str) -> object:
        """Request a GPIO line as output."""
        chip = open_chip(chip_name)
        self._gpio_chips.append(chip)
        return request_output(chip, line_offset, consumer, default_val=0)

    def init(self) -> None:
        """Send the ST7789 initialization command sequence."""
        self.command(_SWRESET)
        time.sleep(0.15)

        self.command(_SLPOUT)
        time.sleep(0.5)

        self.command(_COLMOD, bytes([0x55]))  # 16-bit RGB565
        time.sleep(0.01)

        self.command(_MADCTL, bytes([_MADCTL_LANDSCAPE]))

        self.command(_INVON)
        time.sleep(0.01)

        self.command(_NORON)
        time.sleep(0.01)

        self.command(_DISPON)
        time.sleep(0.05)

    def command(self, cmd: int, data: bytes = b"") -> None:
        """Send a command byte (DC=low), optionally followed by data bytes (DC=high)."""
        if self._cs_line:
            self._cs_line.set_value(0)

        self._dc_line.set_value(0)
        self._spi.writebytes2([cmd])

        if data:
            self._dc_line.set_value(1)
            self._spi.writebytes2(list(data))

        if self._cs_line:
            self._cs_line.set_value(1)

    def draw_image(self, x: int, y: int, width: int, height: int, pixel_data: bytes) -> None:
        """Write RGB565 pixel data to a display region.

        Args:
            x, y: Top-left corner of the region.
            width, height: Region dimensions.
            pixel_data: RGB565 bytes (2 bytes per pixel, big-endian).
        """
        x_end = x + width - 1
        y_end = y + height - 1

        self.command(_CASET, bytes([
            (x >> 8) & 0xFF, x & 0xFF,
            (x_end >> 8) & 0xFF, x_end & 0xFF,
        ]))

        self.command(_RASET, bytes([
            (y >> 8) & 0xFF, y & 0xFF,
            (y_end >> 8) & 0xFF, y_end & 0xFF,
        ]))

        if self._cs_line:
            self._cs_line.set_value(0)
        self._dc_line.set_value(0)
        self._spi.writebytes2([_RAMWR])
        self._dc_line.set_value(1)

        for offset in range(0, len(pixel_data), _SPI_CHUNK_SIZE):
            chunk = pixel_data[offset : offset + _SPI_CHUNK_SIZE]
            self._spi.writebytes2(chunk)

        if self._cs_line:
            self._cs_line.set_value(1)

    def fill(self, r: int, g: int, b: int) -> None:
        """Fill the entire display with a solid RGB color."""
        rgb565 = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        pixel = bytes([(rgb565 >> 8) & 0xFF, rgb565 & 0xFF])
        self.draw_image(0, 0, self.WIDTH, self.HEIGHT, pixel * (self.WIDTH * self.HEIGHT))

    def set_backlight(self, on: bool) -> None:
        """Turn backlight on or off."""
        self._backlight_line.set_value(1 if on else 0)

    def cleanup(self) -> None:
        """Release SPI and GPIO resources."""
        if self._backlight_line is not None:
            try:
                self._backlight_line.set_value(0)
                self._backlight_line.release()
            except Exception:
                pass

        if self._dc_line is not None:
            try:
                self._dc_line.release()
            except Exception:
                pass

        if self._cs_line is not None:
            try:
                self._cs_line.release()
            except Exception:
                pass

        for chip in self._gpio_chips:
            try:
                chip.close()
            except Exception:
                pass
        self._gpio_chips.clear()

        if self._spi is not None:
            try:
                self._spi.close()
            except Exception:
                pass
