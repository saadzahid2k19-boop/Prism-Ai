"""Speed and accuracy test: asks each model the same questions about the same screenshots.

    python benchmark.py

Uses the screenshots in benchmark/images and the questions in benchmark/questions.csv.
An answer counts as correct when it contains any of the expected words (separated by |).
Results go to benchmark/results.csv and benchmark/RESULTS.md.
"""
import csv
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

import ask
import capture
import gemini
from capture import PICTURE_PIXELS, PICTURE_WIDTH

HERE = Path(__file__).parent / "benchmark"


def run_one(model, image_path, question):
    picture = capture.shrink(Image.open(image_path), PICTURE_WIDTH, PICTURE_PIXELS)
    image = capture.to_base64_jpeg(picture)
    started = time.perf_counter()
    first, answer = None, ""
    pieces = gemini.ask(image, question) if model == "gemini" else ask.ask(image, question, model, check=False)
    for piece in pieces:
        if first is None and piece:
            first = time.perf_counter() - started
        answer += piece
    return first or 0.0, time.perf_counter() - started, answer.strip()


def main():
    with (HERE / "questions.csv").open(encoding="utf-8") as file:
        questions = list(csv.DictReader(file))
    rows = []
    modes = dict(ask.MODELS)
    if gemini.api_key():
        modes["Cloud"] = "gemini"
    else:
        print("No GEMINI_API_KEY in .env, so Cloud (Gemini) is skipped.")
    for mode, model in modes.items():
        print(f"\n== {mode} ({model}) ==")
        try:
            if model != "gemini":
                ask.warm_up(model)
        except ask.AskError as problem:
            print(f"Skipping {mode}: {problem}")
            continue
        for item in questions:
            try:
                first, total, answer = run_one(model, HERE / "images" / item["image"], item["question"])
            except ask.AskError as problem:
                print(f"Stopping {mode}: {problem}")
                break
            expected = [word.strip().lower() for word in item["expected"].split("|")]
            correct = any(word in answer.lower() for word in expected)
            print(f"{'OK  ' if correct else 'MISS'} {item['image']:<20} first {first:4.1f} s  total {total:4.1f} s")
            rows.append({"mode": mode, "model": gemini.model_name() if model == "gemini" else model,
                         "image": item["image"], "question": item["question"],
                         "first_s": round(first, 2), "total_s": round(total, 2), "correct": correct,
                         "answer": answer.replace("\n", " ")})
        if model != "gemini":
            ask.unload(model)  # free the graphics card before the next model
    if not rows:
        sys.exit("No results. Is Ollama running and are the models downloaded?")

    with (HERE / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    lines = [f"# Benchmark results ({datetime.now():%d %b %Y})", "",
             f"{len(questions)} screenshots, pictures shrunk to the app's size "
             f"({PICTURE_WIDTH} px wide, at most {PICTURE_PIXELS / 1e6:.1f} megapixels).", "",
             "| Mode | Model | Correct | Median first words | Median full answer |",
             "|---|---|---|---|---|"]
    for mode in modes:
        mine = [r for r in rows if r["mode"] == mode]
        if mine:
            right = sum(r["correct"] for r in mine)
            lines.append(f"| {mode} | `{mine[0]['model']}` | {right} of {len(mine)} | "
                         f"{statistics.median(r['first_s'] for r in mine):.1f} s | "
                         f"{statistics.median(r['total_s'] for r in mine):.1f} s |")
    lines += ["", "| Screenshot | Question | " + " | ".join(m for m in modes if any(r["mode"] == m for r in rows)) + " |",
              "|---|---|" + "---|" * len({r["mode"] for r in rows})]
    for item in questions:
        cells = []
        for mode in [m for m in modes if any(r["mode"] == m for r in rows)]:
            match = [r for r in rows if r["mode"] == mode and r["image"] == item["image"]]
            cells.append(("correct" if match[0]["correct"] else "missed") + f", {match[0]['total_s']:.1f} s"
                         if match else "not run")
        lines.append(f"| {item['image']} | {item['question']} | " + " | ".join(cells) + " |")
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines[4:4 + 2 + len(modes)]))
    print(f"\nSaved {HERE / 'RESULTS.md'} and results.csv")


if __name__ == "__main__":
    main()
