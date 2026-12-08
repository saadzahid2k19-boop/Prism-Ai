"""Reads config.json, creating it with sensible defaults the first time."""
import json
from pathlib import Path

FILE = Path(__file__).with_name("config.json")

DEFAULTS = {
    "notes_file": str(Path(__file__).with_name("Prism AI notes.md")),
    "blocked_apps": ["1Password.exe", "Bitwarden.exe", "KeePass.exe", "KeePassXC.exe",
                     "LastPass.exe", "Dashlane.exe"],
    "blocked_titles": ["bank", "maybank", "cimb", "public bank", "rhb", "hong leong",
                       "paypal", "password", "sign in", "log in", "login", "inprivate", "incognito"],
    "voice_model": "base",
    "gemini_api_key": "",
    "hotkeys": {"panel": "ctrl+space", "explain": "ctrl+e", "share": "", "voice": "ctrl+m"},
}


def load():
    settings = dict(DEFAULTS)
    if FILE.exists():
        try:
            saved = json.loads(FILE.read_text(encoding="utf-8"))
            settings.update(saved)
            settings["hotkeys"] = {**DEFAULTS["hotkeys"], **saved.get("hotkeys", {})}
            if settings["hotkeys"].get("share") in ("ctrl+shift+s", "ctrl+alt+s"):
                settings["hotkeys"]["share"] = ""  # sharing uses its button; the old shortcut clashed with Save As
        except (OSError, ValueError):
            pass  # a broken file falls back to the defaults
    else:
        FILE.write_text(json.dumps(DEFAULTS, indent=2), encoding="utf-8")
    return settings
