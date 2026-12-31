"""EdgeDesk ED-02 SPI display. Only the corresponding 3.3V carrier map is supported."""

import time
import board
import busio
import digitalio
import supervisor
import usb_cdc
from transport import Controller
from panel import Panel


def output(name, value):
    p = digitalio.DigitalInOut(name)
    p.switch_to_output(value=value)
    return p


def button(name):
    p = digitalio.DigitalInOut(name)
    p.switch_to_input(pull=digitalio.Pull.UP)
    return p


def main():
    if usb_cdc.data is None:
        raise RuntimeError("Use boot.py to enable CDC DATA, then reconnect.")
    a = button(board.GP17)
    b = button(board.GP16)
    led = output(board.LED, False)
    bus = busio.SPI(board.GP10, MOSI=board.GP11)
    lcd = Panel(
        bus,
        output(board.GP12, True),
        output(board.GP13, False),
        output(board.GP14, True),
        output(board.GP15, False),
    )
    app = Controller(usb_cdc.data, lcd)
    while True:
        led.value = app.update(supervisor.ticks_ms(), not a.value, not b.value)
        time.sleep(0.0005 if usb_cdc.data.in_waiting else 0.003)


main()
