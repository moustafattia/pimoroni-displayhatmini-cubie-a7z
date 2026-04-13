"""
Four-button reader for the Pimoroni Display HAT Mini via gpiod.

Reads buttons A, B, X, Y with debounce and long-press detection.
Active-low: pressed = GPIO value 0 (Pimoroni HAT has pull-ups).
"""

from __future__ import annotations

import time
from enum import Enum
from threading import Event, Thread
from typing import Any, Callable, Optional

from driver.gpiod_compat import open_chip, request_input


class Button(Enum):
    """Physical button identifiers on the Pimoroni Display HAT Mini."""

    A = "A"
    B = "B"
    X = "X"
    Y = "Y"


# Timing constants (seconds)
DEBOUNCE_TIME = 0.05
LONG_PRESS_TIME = 1.0


class ButtonReader:
    """Read 4 buttons via gpiod with debounce and long-press detection.

    Args:
        pins: Mapping of button to (chip_name, line_number) tuples.
              Example: {Button.A: ("gpiochip0", 34), ...}
        on_press: Callback for short press events. Receives (button, data).
        on_long_press: Callback for long press events. Receives (button, data).

    Example::

        def on_press(button, data):
            print(f"{button.value} pressed")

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
    """

    def __init__(
        self,
        pins: dict[Button, tuple[str, int]],
        on_press: Optional[Callable[[Button, dict[str, Any]], None]] = None,
        on_long_press: Optional[Callable[[Button, dict[str, Any]], None]] = None,
    ) -> None:
        self._on_press = on_press
        self._on_long_press = on_long_press
        self._lines: dict[Button, object] = {}
        self._chips: list[object] = []
        self._stop_event = Event()
        self._poll_thread: Optional[Thread] = None
        self.running = False

        # Button state tracking
        self._states: dict[Button, bool] = {}
        self._press_times: dict[Button, Optional[float]] = {}
        self._long_fired: dict[Button, bool] = {}

        for button, (chip_name, line_num) in pins.items():
            try:
                chip = open_chip(chip_name)
                self._chips.append(chip)
                line = request_input(chip, line_num, f"btn-{button.value}")
                self._lines[button] = line
                self._states[button] = False
                self._press_times[button] = None
                self._long_fired[button] = False
            except Exception as e:
                print(f"Warning: Button {button.value} ({chip_name}:{line_num}): {e}")

        acquired = len(self._lines)
        total = len(pins)
        print(f"ButtonReader: {acquired}/{total} buttons acquired")

    def start(self) -> None:
        """Start polling buttons in a background thread."""
        if self.running:
            return
        self.running = True
        self._stop_event.clear()
        self._poll_thread = Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

    def stop(self) -> None:
        """Stop polling and release GPIO lines."""
        if not self.running:
            return
        self.running = False
        self._stop_event.set()
        if self._poll_thread:
            self._poll_thread.join(timeout=1.0)
        for line in self._lines.values():
            try:
                line.release()
            except Exception:
                pass
        for chip in self._chips:
            try:
                chip.close()
            except Exception:
                pass
        self._lines.clear()
        self._chips.clear()

    def _poll_loop(self) -> None:
        """Poll button states at 10ms intervals."""
        while not self._stop_event.is_set():
            now = time.time()

            for button, line in self._lines.items():
                try:
                    current = line.get_value() == 0  # Active low
                except Exception:
                    continue
                previous = self._states[button]

                if current and not previous:
                    time.sleep(DEBOUNCE_TIME)
                    try:
                        current = line.get_value() == 0
                    except Exception:
                        continue
                    if current:
                        self._states[button] = True
                        self._press_times[button] = now
                        self._long_fired[button] = False

                elif not current and previous:
                    self._states[button] = False
                    if self._press_times[button] is not None and not self._long_fired[button]:
                        if self._on_press:
                            self._on_press(button, {"button": button.value})
                    self._press_times[button] = None

                elif current and previous:
                    pt = self._press_times[button]
                    if pt is not None and not self._long_fired[button]:
                        if now - pt >= LONG_PRESS_TIME:
                            if self._on_long_press:
                                self._on_long_press(button, {"button": button.value, "long_press": True})
                            self._long_fired[button] = True

            time.sleep(0.01)
