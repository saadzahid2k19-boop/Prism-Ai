"""Step 1: grab the screen and keep it in memory (nothing is saved unless you ask)."""
import base64
import io

import mss
from PIL import Image

PICTURE_WIDTH = 1280          # smaller pictures answer faster
PICTURE_PIXELS = 1_100_000    # also caps tall portrait screens


def list_monitors():
    """Returns [(number, width, height)]. Number 1 is the main screen."""
    with mss.mss() as grabber:
        return [(i, m["width"], m["height"]) for i, m in enumerate(grabber.monitors) if i > 0]


def monitor_at(x, y):
    """The number of the screen that contains the point (x, y), or 1 if none does."""
    with mss.mss() as grabber:
        for i, m in enumerate(grabber.monitors):
            if i and m["left"] <= x < m["left"] + m["width"] and m["top"] <= y < m["top"] + m["height"]:
                return i
    return 1


def grab_screen(monitor=1, max_width=1600, max_pixels=None):
    """Takes a picture of one screen and shrinks it if it is wider than max_width.

    Smaller pictures are faster for the AI to read, but very small print gets blurry.
    Use a bigger max_width if the model misses small text.
    """
    with mss.mss() as grabber:
        if monitor < 1 or monitor >= len(grabber.monitors):
            raise ValueError(f"Screen {monitor} does not exist. Choose 1 to {len(grabber.monitors) - 1}.")
        shot = grabber.grab(grabber.monitors[monitor])
    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    return shrink(image, max_width, max_pixels)


def shrink(image, max_width=1600, max_pixels=None):
    """Makes a picture smaller so the model reads it faster. Very small print gets blurry below about 1280 wide."""
    image = image.convert("RGB")
    if image.width > max_width:
        image = image.resize((max_width, round(image.height * max_width / image.width)), Image.LANCZOS)
    if max_pixels and image.width * image.height > max_pixels:
        scale = (max_pixels / (image.width * image.height)) ** 0.5
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    return image


def to_base64_jpeg(image, quality=85):
    """The format Ollama expects for pictures: JPEG bytes as base64 text."""
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality)
    return base64.b64encode(buffer.getvalue()).decode("ascii")
