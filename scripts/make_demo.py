"""Render the README demo GIF from real ``examples/demo.py`` output.

Usage::

    uv pip install -e ".[demo]"
    uv run python scripts/make_demo.py

The GIF is generated from the *actual* stdout of two runs (record, then replay),
so it never shows anything the tool does not actually do.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT = REPO_ROOT / "docs" / "demo.gif"

WIDTH = 920
FONT_SIZE = 15
LINE_HEIGHT = 24
PADDING = 22
CHUNK = 34  # characters revealed per frame

BG = (11, 14, 20)
FG = (201, 209, 217)
PROMPT = (126, 231, 135)
CMD = (230, 237, 243)
DIM = (110, 118, 129)
ACCENT = (255, 212, 121)

FONT_CANDIDATES = (
    "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
)


def load_font() -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, FONT_SIZE)
            except OSError:
                continue
    raise SystemExit("No monospace font found; install DejaVu Sans Mono or use macOS Menlo.")


def run_demo(mode: str, workdir: Path) -> str:
    env = {**os.environ, "LLMTAPE_MODE": mode, "PYTHONPATH": str(REPO_ROOT / "src")}
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "examples" / "demo.py")],
        capture_output=True,
        text=True,
        env=env,
        cwd=workdir,
        check=True,
    )
    return result.stdout


def classify(line: str) -> tuple[str, str]:
    """Map a transcript line to (text, colour)."""
    if line.startswith("$"):
        return line, CMD
    if line.startswith("POST ") or line.startswith("  →"):
        return line, ACCENT
    if line.startswith("  recorded") or line.startswith("  replayed"):
        return line, PROMPT
    if line.startswith("  "):
        return line, FG
    if "REDACTED" in line or '"' in line:
        return line, DIM
    return line, FG


def build_frames(lines: list[tuple[str, str]], font: ImageFont.FreeTypeFont) -> list[Image.Image]:
    height = PADDING * 2 + LINE_HEIGHT * max(len(lines), 1)
    frames: list[Image.Image] = []

    for index, (text, color) in enumerate(lines):
        cuts = list(range(0, len(text) + 1, CHUNK))
        if not cuts or cuts[-1] != len(text):
            cuts.append(len(text))
        for cut in cuts:
            image = Image.new("RGB", (WIDTH, height), BG)
            draw = ImageDraw.Draw(image)
            for row, (row_text, row_color) in enumerate(lines[:index]):
                draw.text(
                    (PADDING, PADDING + row * LINE_HEIGHT),
                    row_text,
                    font=font,
                    fill=row_color,
                )
            if cut:
                draw.text(
                    (PADDING, PADDING + index * LINE_HEIGHT),
                    text[:cut],
                    font=font,
                    fill=color,
                )
            frames.append(image)
    return frames


def main() -> None:
    font = load_font()

    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        recorded = run_demo("record", workdir)
        replayed = run_demo("replay", workdir)

    transcript = [
        *recorded.rstrip("\n").splitlines(),
        "",
        *replayed.rstrip("\n").splitlines(),
    ]
    lines = [classify(line) for line in transcript]
    frames = build_frames(lines, font)

    hold = frames[-1].copy()
    frames.extend([hold] * 20)  # ~2s hold on the final screen

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        OUTPUT,
        save_all=True,
        append_images=frames[1:],
        duration=60,
        loop=0,
        optimize=True,
    )
    print(f"wrote {OUTPUT} ({len(frames)} frames, {OUTPUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
