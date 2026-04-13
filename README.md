# Pimoroni Display HAT Mini on Radxa Cubie A7Z

A community driver for running the [Pimoroni Display HAT Mini](https://shop.pimoroni.com/products/display-hat-mini) (320x240, ST7789, 4 buttons, RGB LED) on the [Radxa Cubie A7Z](https://radxa.com/products/cubie/a7z) without the Pi-specific `displayhatmini` library.

Uses `spidev` for SPI display communication and `gpiod` (libgpiod) for GPIO button/LED control. No `RPi.GPIO` dependency.

## Why?

The Pimoroni Display HAT Mini was designed for the Raspberry Pi. Its Python library (`displayhatmini`) depends on `RPi.GPIO`, which only works on Broadcom SoCs. The Cubie A7Z uses an Allwinner A733 SoC with a different GPIO subsystem.

This driver talks directly to the ST7789 display controller over Linux `spidev` and reads buttons via the `gpiod` character device interface, making it portable to any Linux board with a 40-pin header and SPI.

## Hardware Requirements

- Radxa Cubie A7Z (Allwinner A733, Debian Bullseye, vendor BSP kernel)
- Pimoroni Display HAT Mini plugged into the 40-pin header
- SPI1 enabled via `rsetup` overlay (`sun60iw2p1-spi1-spidev`)

## Quick Start

```bash
# 1. Clone this repo on the Cubie
git clone https://github.com/YOUR_USER/pimoroni-displayhatmini-cubie-a7z.git
cd pimoroni-displayhatmini-cubie-a7z

# 2. Install board setup (custom SPI overlay + I2S0 unbind)
sudo bash setup/install.sh
sudo reboot

# 3. Install Python dependencies
pip install spidev Pillow
# gpiod should already be available via system package python3-libgpiod

# 4. Run the test
python3 examples/test_display.py
```

## Pin Mapping

| Signal | Physical Pin | Cubie SoC Pin | gpiochip:line | Notes |
|---|---|---|---|---|
| SPI MOSI | 19 | PD12 | gpiochip0:108 | SPI1 data |
| SPI SCLK | 23 | PD11 | gpiochip0:107 | SPI1 clock |
| SPI CS | 26 | — | gpiochip0:110 | Software CS (GPIO) |
| DC | 21 | PD13 | gpiochip0:109 | Freed from SPI1 MISO by custom overlay |
| Backlight | 33 | PM3 | gpiochip1:35 | On/off toggle |
| Button A | 29 | PB2 | gpiochip0:34 | |
| Button B | 31 | PB3 | gpiochip0:35 | |
| Button X | 36 | PB4 | gpiochip0:36 | Freed by disabling I2S0 |
| Button Y | 18 | PJ25 | gpiochip0:313 | |
| LED Red | 11 | PB1 | gpiochip0:33 | |
| LED Green | 13 | — | gpiochip1:6 | |
| LED Blue | 15 | — | gpiochip1:7 | |

## What the Setup Does

The `setup/install.sh` script makes two changes (both reversible):

### 1. Custom SPI1 Overlay

The Pimoroni HAT repurposes the SPI MISO pin (PIN 21) as the ST7789 DC (data/command) signal. The stock Cubie SPI1 overlay assigns MISO to the SPI controller, preventing GPIO access.

The install script compiles and installs a modified overlay that removes MISO from the SPI1 pin group, leaving it available as GPIO for DC control.

### 2. I2S0 Unbind Service

Button X sits on PIN 36 (PB4), which is assigned to the I2S0 audio controller (used by the Whisplay HAT's WM8960 codec). When the Whisplay HAT is not connected, I2S0 is not needed.

The install script creates a systemd oneshot service that unbinds the I2S0 driver at boot, freeing the pin for button input.

## Uninstall

```bash
sudo bash setup/uninstall.sh
sudo reboot
```

This restores the stock SPI1 overlay and removes the I2S0 unbind service.

## Usage

### Display Only

```python
from driver import ST7789SpiDriver

display = ST7789SpiDriver(
    spi_bus=1, spi_device=0, spi_speed_hz=60_000_000,
    dc_chip="gpiochip0", dc_line=109,
    cs_chip="gpiochip0", cs_line=110,
    backlight_chip="gpiochip1", backlight_line=35,
)
display.init()
display.set_backlight(True)
display.fill(255, 0, 0)  # Red screen
```

### Buttons

```python
from driver import ButtonReader, Button

def on_press(button, data):
    print(f"{button.value} pressed!")

reader = ButtonReader(
    pins={
        Button.A: ("gpiochip0", 34),
        Button.B: ("gpiochip0", 35),
        Button.X: ("gpiochip0", 36),
        Button.Y: ("gpiochip0", 313),
    },
    on_press=on_press,
)
reader.start()
```

### With Pillow (PIL)

See `examples/test_with_pillow.py` for rendering text and shapes with PIL, then pushing to the display.

## Important Notes

- **gpio-line-names are wrong** in the Cubie's device tree for PIN 21 and PIN 23. The `gpioinfo` labels show them swapped. Trust the [official Radxa pinout](https://docs.radxa.com/en/cubie/a7z/hardware-use/pin-gpio) or the pinctrl debug output, not `gpioinfo` labels.
- **gpiod 1.x vs 2.x**: The driver includes a compatibility layer (`driver/gpiod_compat.py`) that works with both gpiod 1.6 (Debian Bullseye) and gpiod 2.x.
- **No hardware PWM** for backlight or LED brightness. Currently on/off only.
- **Allwinner SPI driver** does not support `SPI_NO_CS`. The driver falls back gracefully to hardware CS or software CS via GPIO.

## Project Structure

```
pimoroni-displayhatmini-cubie-a7z/
  driver/
    __init__.py           # Package exports
    st7789_spi.py         # ST7789 SPI display driver
    buttons.py            # 4-button reader with debounce/long-press
    gpiod_compat.py       # gpiod 1.x/2.x compatibility layer
  setup/
    install.sh            # One-time board setup (overlay + service)
    uninstall.sh          # Revert board setup
  examples/
    test_display.py       # Basic display + button test
    test_with_pillow.py   # PIL rendering example
```

## License

MIT

## Credits

Developed as part of the [YoyoPod](https://github.com/moustafattia/yoyo-py) project - an iPod-inspired VoIP and music player for Raspberry Pi and Radxa boards.
