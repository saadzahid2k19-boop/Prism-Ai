"""Saves answers into a Markdown notes file (for example inside an Obsidian vault)."""
from datetime import datetime
from pathlib import Path


def save(path, question, answer):
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    stamp = datetime.now().strftime("%d %b %Y, %H:%M")
    with path.open("a", encoding="utf-8") as notes:
        if new:
            notes.write("# Prism AI notes\n\nExplanations saved from Prism AI.\n\n")
        notes.write(f"## {question.strip()}\n\n*Saved {stamp}*\n\n{answer.strip()}\n\n---\n\n")
    return path
