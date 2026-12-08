"""Small Windows helpers. They do nothing on other systems."""
import ctypes
import sys

WDA_EXCLUDEFROMCAPTURE = 0x11  # Windows 10 (2004) and newer


def hide_from_capture(window_id):
    """Keeps a window out of screenshots, screen sharing and recordings.

    You still see the window, but screen captures (including our own) skip it.
    Returns True when Windows accepted it.
    """
    if sys.platform != "win32":
        return False
    return bool(ctypes.windll.user32.SetWindowDisplayAffinity(int(window_id), WDA_EXCLUDEFROMCAPTURE))


def mouse_position():
    """Where the mouse pointer is, in screen pixels."""
    if sys.platform != "win32":
        return 0, 0
    from ctypes import wintypes
    point = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y
