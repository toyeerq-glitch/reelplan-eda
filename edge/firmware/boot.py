"""Enable a separate CDC DATA channel. Do not send frames to the REPL."""

import usb_cdc

usb_cdc.enable(console=True, data=True)
