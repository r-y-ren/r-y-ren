#!/usr/bin/env python3
"""Switch r-y-ren/README.md & GitHub Actions workflow between:
  1) Live self-hosted Observatory server (--base-url https://gh.renyxin.cc)
  2) Pure GitHub Actions 4-phase static mode (--static)
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
WORKFLOW = ROOT / ".github/workflows/update-profile.yml"

WORKFLOW_SERVER_MODE = """name: Update Profile Metrics & Snake

on:
  schedule:
    # Daily at 20:00 UTC (04:00 CST) — live banner & tagline are served by self-hosted server
    - cron: "0 20 * * *"
  workflow_dispatch:
  push:
    branches:
      - main
    paths:
      - "scripts/update_profile.py"

permissions:
  contents: write

jobs:
  update:
    name: Refresh Metrics Ribbon, Project Stars & Snake
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Refresh Editorial Metrics & Project Cards
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          GITHUB_USERNAME: r-y-ren
        run: python3 scripts/update_profile.py --assets-dir assets --skip-scene

      - name: Generate Contribution Grid Snake (Dark & Light)
        uses: Platane/snk/svg-only@v3
        with:
          github_user_name: r-y-ren
          github_token: ${{ secrets.GITHUB_TOKEN }}
          outputs: |
            assets/snake-dark.svg?color_snake=#e6c98f&color_dots=#1c1520,#3d1d24,#6e2629,#a83532,#e85245
            assets/snake-light.svg?color_snake=#c43b31&color_dots=#f3ece0,#edd2c0,#e3a08d,#d86b5a,#b8342b

      - name: Commit updates
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add assets/metrics-*.svg assets/focus-*.svg assets/projects/*.svg assets/snake-*.svg
          if git diff --cached --quiet; then
            echo "No changes to commit."
            exit 0
          fi
          git commit -m "chore: refresh metrics & contribution snake [skip ci]"
          git push
"""

WORKFLOW_STATIC_MODE = """name: Update Time-Dynamic Profile

on:
  schedule:
    # 05:00 CST (21:00 UTC) -> Dawn · 黎明晨曦
    - cron: "0 21 * * *"
    # 09:00 CST (01:00 UTC) -> Day  · 清透白昼
    - cron: "0 1 * * *"
    # 17:00 CST (09:00 UTC) -> Dusk · 琥珀暮色
    - cron: "0 9 * * *"
    # 20:00 CST (12:00 UTC) -> Night · 银河星夜
    - cron: "0 12 * * *"
  workflow_dispatch:
    inputs:
      phase:
        description: "Optional scene override (auto follows UTC+8 Beijing Time)"
        required: false
        default: "auto"
        type: choice
        options:
          - auto
          - dawn
          - day
          - dusk
          - night
      refresh_snake:
        description: "Also regenerate contribution snake SVGs"
        required: false
        default: true
        type: boolean
  push:
    branches:
      - main
    paths:
      - "scripts/update_profile.py"

permissions:
  contents: write

jobs:
  update:
    name: Sync Scene, Telemetry & Contribution Snake
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Switch Time-of-Day Scene & Refresh Editorial SVGs
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          GITHUB_USERNAME: r-y-ren
        run: |
          PHASE="${{ inputs.phase || 'auto' }}"
          python3 scripts/update_profile.py --readme README.md --assets-dir assets --phase "$PHASE"

      - name: Generate Contribution Grid Snake (Dawn daily run or manual trigger)
        if: >-
          github.event_name == 'workflow_dispatch' && inputs.refresh_snake != false ||
          github.event_name == 'push' ||
          github.event.schedule == '0 21 * * *'
        uses: Platane/snk/svg-only@v3
        with:
          github_user_name: r-y-ren
          github_token: ${{ secrets.GITHUB_TOKEN }}
          outputs: |
            assets/snake-dark.svg?color_snake=#e6c98f&color_dots=#1c1520,#3d1d24,#6e2629,#a83532,#e85245
            assets/snake-light.svg?color_snake=#c43b31&color_dots=#f3ece0,#edd2c0,#e3a08d,#d86b5a,#b8342b

      - name: Commit updates
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add README.md assets/tagline-*.svg assets/metrics-*.svg assets/focus-*.svg assets/projects/*.svg assets/snake-*.svg
          if git diff --cached --quiet; then
            echo "No changes to commit."
            exit 0
          fi
          git commit -m "chore: sync observatory scene & profile telemetry [skip ci]"
          git push
"""


def replace_block(content: str, marker: str, body: str) -> str:
    pattern = rf"<!-- {marker}:START -->.*?<!-- {marker}:END -->"
    replacement = f"<!-- {marker}:START -->\n{body}\n<!-- {marker}:END -->"
    updated, count = re.subn(pattern, replacement, content, flags=re.DOTALL)
    if count == 0:
        raise RuntimeError(f"Markers for {marker} not found in README.md")
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="Switch README between live server and static Actions mode")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--base-url", help="Public HTTPS base URL of your Observatory server, e.g. https://gh.renyxin.cc")
    group.add_argument("--static", action="store_true", help="Revert to pure GitHub Actions static scene switching")
    args = parser.parse_args()

    text = README.read_text(encoding="utf-8")

    if args.base_url:
        base = args.base_url.rstrip("/")
        if not base.startswith("https://"):
            raise SystemExit("ERROR: GitHub README external images require an https:// URL.")
        scene_html = (
            '<p align="center">\n'
            '  <a href="https://renyxin.cc" title="renyxin.cc · 往生堂观星阁 · Live Nanjing Observatory">\n'
            f'    <img alt="renyxin · 千心の鱼 — 往生堂观星阁 · Live Nanjing Observatory" src="{base}/banner.webp" width="100%" />\n'
            '  </a>\n'
            '</p>'
        )
        tagline_html = (
            '<picture>\n'
            f'  <source media="(prefers-color-scheme: dark)" srcset="{base}/tagline.svg?theme=dark" />\n'
            f'  <source media="(prefers-color-scheme: light)" srcset="{base}/tagline.svg?theme=light" />\n'
            f'  <img alt="Live Nanjing observatory greeting and role tagline" src="{base}/tagline.svg?theme=dark" width="100%" />\n'
            '</picture>'
        )
        text = replace_block(text, "SCENE", scene_html)
        text = replace_block(text, "TAGLINE", tagline_html)
        README.write_text(text, encoding="utf-8")
        WORKFLOW.write_text(WORKFLOW_SERVER_MODE, encoding="utf-8")
        print(f"Switched README & Actions to LIVE SERVER mode ({base}).")
    else:
        scene_html = (
            '<p align="center">\n'
            '  <a href="https://renyxin.cc" title="renyxin.cc · Good Day · 清透白昼 (UTC+8)">\n'
            '    <img alt="renyxin · 千心の鱼 — Good Day · 清透白昼" src="./assets/scenes/banner-day.webp" width="100%" />\n'
            '  </a>\n'
            '</p>'
        )
        tagline_html = (
            '<picture>\n'
            '  <source media="(prefers-color-scheme: dark)" srcset="./assets/tagline-dark.svg" />\n'
            '  <source media="(prefers-color-scheme: light)" srcset="./assets/tagline-light.svg" />\n'
            '  <img alt="Dynamic Nanjing observatory greeting and role tagline" src="./assets/tagline-dark.svg" width="100%" />\n'
            '</picture>'
        )
        text = replace_block(text, "SCENE", scene_html)
        text = replace_block(text, "TAGLINE", tagline_html)
        README.write_text(text, encoding="utf-8")
        WORKFLOW.write_text(WORKFLOW_STATIC_MODE, encoding="utf-8")
        print("Reverted README & Actions to pure GitHub Actions STATIC mode.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
