"""One place that decides how Chromium is launched.

Inside Docker, Chromium's sandbox needs privileges the container does not have, so the image sets
TILAWA_CHROMIUM_NO_SANDBOX=1. That is acceptable here because the browser only ever renders Tilawa's own
local HTML (Quran text and a font), never a web page. Outside Docker the sandbox stays on.
"""

import os


def launch_args() -> list:
    return ["--no-sandbox", "--disable-dev-shm-usage"] if os.environ.get("TILAWA_CHROMIUM_NO_SANDBOX") else []


def launch(playwright):
    return playwright.chromium.launch(args=launch_args())
