"""Privacy guard: never look at the screen while a blocked app or page is in front."""
import ctypes
import sys
from pathlib import Path


def foreground_window():
    if sys.platform != "win32":
        return 0
    return ctypes.windll.user32.GetForegroundWindow()


def window_title(hwnd):
    if sys.platform != "win32" or not hwnd:
        return ""
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def process_name(hwnd):
    """The program behind a window, for example chrome.exe."""
    if sys.platform != "win32" or not hwnd:
        return ""
    from ctypes import wintypes
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid.value)  # query limited information
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if ctypes.windll.kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return Path(buffer.value).name
        return ""
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def blocked_reason(app, title, blocked_apps, blocked_titles):
    """Why this window must not be captured, or None if it is fine."""
    if app and app.lower() in {a.lower() for a in blocked_apps}:
        return app
    lowered = title.lower()
    for word in blocked_titles:
        if word.lower() in lowered:
            return f"“{title}”" if title else word
    return None
