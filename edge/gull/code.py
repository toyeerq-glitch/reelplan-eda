"""Sea Gull, separate CircuitPython application for the external screen.
For the original RP2040 Pico H, with a separately checked SSD1309 I²C module.
"""

import time
import board
import busio
import digitalio
import supervisor
import usb_cdc
from large import LargeScreen
from gull import Link


def button(pin):
    p = digitalio.DigitalInOut(pin)
    p.switch_to_input(pull=digitalio.Pull.UP)
    return p


def main():
    led = digitalio.DigitalInOut(board.LED)
    led.switch_to_output(value=False)
    a = button(board.GP17)
    b = button(board.GP16)
    if usb_cdc.data is None:
        raise RuntimeError("CDC DATA disabled. Check boot.py and reconnect.")
    time.sleep(0.3)
    bus = busio.I2C(board.GP21, board.GP20, frequency=100000)
    panel = LargeScreen(bus)
    # This identifies the application protocol, not an account or hardware serial.
    app = Link(usb_cdc.data, panel, b"ed020001")
    while True:
        led.value = app.step(supervisor.ticks_ms(), not a.value, not b.value)
        time.sleep(0.003)


main()
