#!/usr/bin/env python3
"""Build a small macOS launcher app for Magnolia Studio.

The bundle launches the local FastAPI/uvicorn server from the current
repository checkout and opens the browser automatically.

Output:
  dist/Magnolia Studio.app

Requirements on macOS:
  - Pillow
  - iconutil
  - osascript
"""
from __future__ import annotations

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    if sys.executable != "/usr/bin/python3":
        os.execv("/usr/bin/python3", ["/usr/bin/python3", __file__, *sys.argv[1:]])
    raise


APP_NAME = "Magnolia Studio"
EXECUTABLE_NAME = "MagnoliaStudio"
BUNDLE_NAME = f"{APP_NAME}.app"


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _make_icon_png(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Simple atmospheric gradient background.
    for y in range(size):
        t = y / max(size - 1, 1)
        r = int(11 + (31 - 11) * t)
        g = int(18 + (41 - 18) * t)
        b = int(32 + (58 - 32) * t)
        draw.line((0, y, size, y), fill=(r, g, b, 255))

    # Rounded badge.
    pad = int(size * 0.08)
    radius = int(size * 0.22)
    draw.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=radius,
        fill=(17, 24, 39, 255),
        outline=(251, 191, 36, 180),
        width=max(1, size // 72),
    )

    # Stylized waveform / audio bars.
    bars = [0.28, 0.46, 0.68, 0.88, 0.68, 0.46, 0.28]
    center_y = size * 0.56
    base_width = size * 0.055
    gap = size * 0.05
    total_width = len(bars) * base_width + (len(bars) - 1) * gap
    start_x = (size - total_width) / 2
    for i, h in enumerate(bars):
        x0 = start_x + i * (base_width + gap)
        x1 = x0 + base_width
        height = size * h * 0.28
        y0 = center_y - height
        y1 = center_y + height
        draw.rounded_rectangle((x0, y0, x1, y1), radius=base_width / 2, fill=(251, 191, 36, 255))

    # Small audio ring.
    ring_r = size * 0.12
    cx = size * 0.5
    cy = size * 0.33
    draw.ellipse((cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r), outline=(148, 163, 184, 180), width=max(1, size // 96))
    draw.ellipse((cx - ring_r * 0.55, cy - ring_r * 0.55, cx + ring_r * 0.55, cy + ring_r * 0.55), fill=(37, 99, 235, 190))

    return img


def _build_iconset(iconset_dir: Path) -> None:
    sizes = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    iconset_dir.mkdir(parents=True, exist_ok=True)
    for filename, size in sizes.items():
        _make_icon_png(size).save(iconset_dir / filename)


def _write_info_plist(bundle_dir: Path) -> None:
    info = {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleExecutable": EXECUTABLE_NAME,
        "CFBundleIdentifier": "com.magnolia.studio.launcher",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0",
        "CFBundleVersion": "1",
        "CFBundleIconFile": "AppIcon",
        "LSMinimumSystemVersion": "12.0",
        "LSUIElement": False,
        "NSHighResolutionCapable": True,
    }
    contents_dir = bundle_dir / "Contents"
    with (contents_dir / "Info.plist").open("wb") as f:
        plistlib.dump(info, f)


def _write_launcher(bundle_dir: Path, project_root: Path) -> Path:
    macos_dir = bundle_dir / "Contents" / "MacOS"
    resources_dir = bundle_dir / "Contents" / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    resources_dir.mkdir(parents=True, exist_ok=True)

    launcher = macos_dir / EXECUTABLE_NAME
    launcher.write_text(
        """#!/bin/zsh
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
ROOT_DIR="$(cd "${APP_DIR}/../.." && pwd)"
LOG_DIR="$ROOT_DIR/logs"
LOG_FILE="$LOG_DIR/macos-app.log"
mkdir -p "$LOG_DIR"

if [[ ! -x "$ROOT_DIR/.venv/bin/python" ]]; then
  /usr/bin/osascript -e 'display dialog "Не найдено виртуальное окружение .venv. Запустите сборку проекта и повторите." buttons {"OK"} default button "OK" with icon caution'
  exit 1
fi

if pgrep -f "uvicorn app.main:app --host 127.0.0.1 --port 8000" >/dev/null 2>&1; then
  open "http://127.0.0.1:8000"
  exit 0
fi

"$ROOT_DIR/.venv/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 >>"$LOG_FILE" 2>&1 &
SERVER_PID=$!

for _ in {1..25}; do
  if /usr/bin/curl -fsS http://127.0.0.1:8000/ >/dev/null 2>&1; then
    open "http://127.0.0.1:8000"
    exit 0
  fi
  sleep 0.4
done

/usr/bin/kill "$SERVER_PID" >/dev/null 2>&1 || true
/usr/bin/osascript -e 'display dialog "Magnolia Studio не смог запуститься. Проверьте logs/macos-app.log." buttons {"OK"} default button "OK" with icon stop'
exit 1
""",
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    return launcher


def build(output_dir: Path) -> Path:
    project_root = _project_root()
    bundle_dir = output_dir / BUNDLE_NAME
    contents_dir = bundle_dir / "Contents"
    resources_dir = contents_dir / "Resources"

    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)

    resources_dir.mkdir(parents=True, exist_ok=True)
    _write_info_plist(bundle_dir)
    _write_launcher(bundle_dir, project_root)

    iconset_dir = output_dir / "AppIcon.iconset"
    if iconset_dir.exists():
        shutil.rmtree(iconset_dir)
    _build_iconset(iconset_dir)

    icns_path = resources_dir / "AppIcon.icns"
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset_dir), "-o", str(icns_path)], check=True)
    shutil.rmtree(iconset_dir)

    return bundle_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Magnolia Studio macOS launcher app")
    parser.add_argument("--output", default=str(_project_root() / "dist"), help="Output directory for the .app bundle")
    args = parser.parse_args()

    output_dir = Path(args.output).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle_dir = build(output_dir)
    print(f"Built: {bundle_dir}")


if __name__ == "__main__":
    main()