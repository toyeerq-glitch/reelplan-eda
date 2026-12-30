"""Entry point for CircuitPython on the original RP2040 Raspberry Pi Pico H."""

import time

import board
import busio
import digitalio
import microcontroller
import supervisor
import usb_cdc
from device import Device
from oled import Screen
from packets import SLOT, Skin, preset

led = digitalio.DigitalInOut(board.LED)
led.switch_to_output(value=False)


def fault(count, message):
    print("EdgeDesk", count, message)
    while True:
        for _ in range(count):
            led.value = True
            time.sleep(0.14)
            led.value = False
            time.sleep(0.15)
        time.sleep(1.5)


def button(pin):
    key = digitalio.DigitalInOut(pin)
    key.switch_to_input(pull=digitalio.Pull.UP)
    return key


def main():
    try:
        with open("/skin.bin", "rb") as pages:
            skin = Skin(pages)
        with open("/rhythm.bin", "rb") as raw:
            initial = preset(raw.read(SLOT + 1), skin.ident)
        run(skin, initial)
    except (OSError, ValueError) as exc:
        fault(3, exc)


def run(skin, initial):
    tap = button(board.GP17)
    mode = button(board.GP16)
    try:
        time.sleep(0.25)
        bus = busio.I2C(board.GP21, board.GP20, frequency=100000)
        screen = Screen(bus)
        print("EdgeDesk I2C", hex(screen.address))
    except (ValueError, OSError, RuntimeError) as exc:
        fault(2, exc)
    try:
        controller = Device(
            screen,
            skin,
            getattr(microcontroller, "nvm", None),
            getattr(usb_cdc, "data", None),
            supervisor.ticks_ms(),
            initial,
        )
        while True:
            led.value = controller.update(
                supervisor.ticks_ms(), not tap.value, not mode.value
            )
            time.sleep(0.003)
    except (ValueError, OSError, RuntimeError) as exc:
        fault(4, exc)


main()
