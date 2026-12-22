"""Public web demo: viewer + APIs only (no GPIO, BLE hub, or LCD)."""

from __future__ import annotations

import asyncio
import signal
from contextlib import suppress

from gpio.button_menu import ButtonMenu
from navigator.web_ui import LogBuffer, begin_navigator_session, capture_stdout, run_web_ui
from navigator.web_viewer_build import build_web_viewer_if_ready
from simulate.astronomy.utils.remote_data import refresh_astronomy_downloads


async def web_demo_main() -> None:
    build_web_viewer_if_ready()
    begin_navigator_session()
    refresh_astronomy_downloads(allow_network=True)
    log_buffer = LogBuffer()
    stop = asyncio.Event()

    def request_shutdown() -> None:
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        with suppress(NotImplementedError, RuntimeError):
            loop.add_signal_handler(sig, request_shutdown)

    with ButtonMenu() as buttons, capture_stdout(log_buffer):
        async with run_web_ui(buttons, log_buffer, client_isolation=True):
            await stop.wait()


if __name__ == "__main__":
    asyncio.run(web_demo_main())
