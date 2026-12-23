#!/usr/bin/env python3
"""Generate cohesive 「往生堂 · 朱金卷轴」 animated editorial assets for r-y-ren.

Matches renyxin.cc's obsidian-plum / rice-paper vermilion-gold lacquer aesthetic across:
  - dark  (黑曜暗梅朱金)
  - light (宣纸朱墨淡金)

Switches the panoramic coastal observatory pavilion banner and celestial greeting across
four Beijing Time (UTC+8) phases:
  - dawn  (05:00 - 08:59 CST)
  - day   (09:00 - 16:59 CST)
  - dusk  (17:00 - 19:59 CST)
  - night (20:00 - 04:59 CST)

Zero external dependencies. Pure CSS @keyframes animations compatible with GitHub CSP.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "r-y-ren")
CST = dt.timezone(dt.timedelta(hours=8))

EXCLUDED_LANG_REPOS = {
    "contest-compass-kbraw",
    "contest-compass-kagriculture",
    "contest-compass-kaggriculture",
    "contest-compass-export",
}
EXCLUDED_LANGS = {"PowerShell", "Batchfile", "Makefile", "Dockerfile", "HTML", "CSS", "SCSS"}
PER_REPO_CAP_BYTES = 350_000

PHASES = {
    "dawn": {
        "banner": "./assets/scenes/banner-dawn.webp",
        "title_en": "Good Morning",
        "title_zh": "黎明晨曦",
        "status_zh": "晓雾拂梅，观星阁启新晨",
        "badge": "NANJING · DAWN (UTC+8)",
        "zh_x": 124,
        "icon": "dawn",
    },
    "day": {
        "banner": "./assets/scenes/banner-day.webp",
        "title_en": "Good Day",
        "title_zh": "清透白昼",
        "status_zh": "晴岚映檐，专注编码与系统打磨",
        "badge": "NANJING · DAY (UTC+8)",
        "zh_x": 100,
        "icon": "day",
    },
    "dusk": {
        "banner": "./assets/scenes/banner-dusk.webp",
        "title_en": "Golden Hour",
        "title_zh": "绯霞暮色",
        "status_zh": "绯霞满水，提灯与朱檐渐次亮起",
        "badge": "NANJING · DUSK (UTC+8)",
        "zh_x": 120,
        "icon": "dusk",
    },
    "night": {
        "banner": "./assets/scenes/banner-night.webp",
        "title_en": "Starry Night",
        "title_zh": "星河夜檐",
        "status_zh": "星河垂檐，提灯映照代码与星轨",
        "badge": "NANJING · NIGHT (UTC+8)",
        "zh_x": 124,
        "icon": "night",
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, privacy: PUBLIC, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    allPublicRepos: repositories(privacy: PUBLIC) {
      totalCount
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg0": "#1c1321",
        "bg1": "#131120",
        "bg2": "#19111d",
        "surface": "#15101d",
        "border": "#5c4936",
        "border_gold": "#e6c98f",
        "border_gold_op": "0.42",
        "inset_op": "0.16",
        "hairline": "#2d2233",
        "text": "#f3ead8",
        "sub": "#c2b3a3",
        "muted": "#8d7e73",
        "gold": "#e6c98f",
        "cinnabar": "#d84a3e",
        "cinnabar_bright": "#f06d5a",
        "pill_bg": "#221625",
        "pill_border": "#51383c",
        "track": "#221928",
        "sheen": "#f3d8a1",
        "sheen_op": "0.09",
        "live_dot": "#f06d5a",
        "seal_bg": "#9e2a23",
        "seal_border": "#e6c98f",
        "seal_text": "#faf2e4",
    },
    "light": {
        "bg0": "#fdfaf4",
        "bg1": "#faf5eb",
        "bg2": "#f7f0e4",
        "surface": "#fbf7ef",
        "border": "#d4bf9d",
        "border_gold": "#b8936d",
        "border_gold_op": "0.52",
        "inset_op": "0.22",
        "hairline": "#e8dcc8",
        "text": "#24171a",
        "sub": "#5f4c48",
        "muted": "#8a766d",
        "gold": "#9e7334",
        "cinnabar": "#c43b31",
        "cinnabar_bright": "#d84a3e",
        "pill_bg": "#f3e8d7",
        "pill_border": "#dcc5a4",
        "track": "#ebe0ce",
        "sheen": "#c43b31",
        "sheen_op": "0.06",
        "live_dot": "#c43b31",
        "seal_bg": "#c43b31",
        "seal_border": "#9e7334",
        "seal_text": "#fdfaf4",
    },
}

LANG_COLORS = {
    "dark": {
        "Python": "#e6c98f",
        "TypeScript": "#7ab8d9",
        "Java": "#d87a52",
        "Kotlin": "#c48cd8",
        "JavaScript": "#f06d5a",
        "Go": "#6dbcb4",
        "Rust": "#c99272",
        "Shell": "#96bd7a",
        "Astro": "#e07058",
        "Other": "#9d8d84",
    },
    "light": {
        "Python": "#a8742b",
        "TypeScript": "#366c8c",
        "Java": "#b8502e",
        "Kotlin": "#7d4b94",
        "JavaScript": "#c43b31",
        "Go": "#2d7f78",
        "Rust": "#9b5e42",
        "Shell": "#547c3e",
        "Astro": "#b84434",
        "Other": "#85746a",
    },
}

FEATURED_PROJECTS = [
    {
        "slug": "extra-conscious",
        "name": "extra-conscious",
        "en": "Verifiable AI reconnaissance & skill retrieval workflow",
        "zh": "六阶段可验证侦察与混合技能检索，突破 Agent 认知盲区",
        "lang": "Python",
        "tag": "Agent Workflow",
        "accent": "gold",
        "icon": "compass",
    },
    {
        "slug": "fn-ladder",
        "name": "fn-ladder",
        "en": "Function-granular AI coding suite with hard stage gates",
        "zh": "「函数阶梯」AI 编程开发流技能套件，硬闸门防假完成",
        "lang": "Shell · Python",
        "tag": "Agent Skills",
        "accent": "cinnabar",
        "icon": "layers",
    },
    {
        "slug": "Local-Album",
        "name": "Local-Album",
        "en": "Fully offline Android smart photo manager & on-device AI",
        "zh": "纯本地离线 Android 智能相册，索引搜索与 AI 零云端运行",
        "lang": "Kotlin · Java",
        "tag": "On-Device AI",
        "accent": "cinnabar",
        "icon": "photo",
    },
    {
        "slug": "kvmhub",
        "name": "kvmhub",
        "en": "Self-hosted KVM-over-IP & Headscale campus gateway",
        "zh": "LattePanda 3 Delta 自托管 KVM-over-IP 与离线组网盒子",
        "lang": "Go · Rust",
        "tag": "Hardware",
        "accent": "gold",
        "icon": "cpu",
    },
    {
        "slug": "contest-compass",
        "name": "contest-compass",
        "en": "Competition intelligence KB & traceable doc/PPT pipeline",
        "zh": "「竞赛罗盘」赛事知识库自动化、参考方案与可溯源文档产线",
        "lang": "Python · Typst",
        "tag": "Automation",
        "accent": "gold",
        "icon": "book",
    },
    {
        "slug": "renyxin",
        "name": "renyxin",
        "en": "Lacquer-scroll personal site · 3D VRM Hu Tao & WebGL Tarot",
        "zh": "「往生堂·朱金卷轴」个人主页：3D 互动胡桃、浮雕塔罗与星尘游艺",
        "lang": "Astro · TypeScript",
        "tag": "renyxin.cc ↗",
        "accent": "cinnabar",
        "icon": "sparkle",
    },
]

ICONS = {
    "compass": (
        '<circle cx="8" cy="8" r="6.2"/>'
        '<polygon points="10.8,5.2 9.1,9.1 5.2,10.8 6.9,6.9" fill="none"/>'
    ),
    "layers": (
        '<polygon points="8,2.2 14,5.4 8,8.6 2,5.4"/>'
        '<polyline points="2,8.4 8,11.6 14,8.4"/>'
        '<polyline points="2,11.2 8,14.4 14,11.2"/>'
    ),
    "photo": (
        '<rect x="2" y="2.6" width="12" height="10.8" rx="2"/>'
        '<circle cx="5.7" cy="6.1" r="1.1"/>'
        '<path d="M14 10.6 L10.7 7.4 L4.5 13.4"/>'
    ),
    "cpu": (
        '<rect x="4.2" y="4.2" width="7.6" height="7.6" rx="1.4"/>'
        '<path d="M6.3 2v2.2M9.7 2v2.2M6.3 11.8V14M9.7 11.8V14M2 6.3h2.2M2 9.7h2.2M11.8 6.3H14M11.8 9.7H14"/>'
    ),
    "book": (
        '<path d="M2.5 3.2h4.2a2.2 2.2 0 0 1 1.3.5 2.2 2.2 0 0 1 1.3-.5h4.2v9.6H9.3a1.8 1.8 0 0 0-1.3.6 1.8 1.8 0 0 0-1.3-.6H2.5z"/>'
        '<line x1="8" y1="3.7" x2="8" y2="13.4"/>'
    ),
    "sparkle": (
        '<path d="M8 1.8 L9.4 6.6 L14.2 8 L9.4 9.4 L8 14.2 L6.6 9.4 L1.8 8 L6.6 6.6 Z"/>'
    ),
}


def detect_phase(explicit: str | None = None) -> str:
    if explicit and explicit != "auto":
        if explicit not in PHASES:
            raise ValueError(f"Unknown phase: {explicit}")
        return explicit
    hour = dt.datetime.now(CST).hour
    if 5 <= hour < 9:
        return "dawn"
    if 9 <= hour < 17:
        return "day"
    if 17 <= hour < 20:
        return "dusk"
    return "night"


def fetch_graphql(username: str, token: str) -> dict:
    payload = json.dumps(
        {"query": GRAPHQL_QUERY, "variables": {"login": username}}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-profile-editorial",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data


def compute_metrics(data: dict) -> dict:
    user = data["data"]["user"]
    repos = user["repositories"]["nodes"]
    repo_map = {r["name"]: r for r in repos}
    all_public_repos = user.get("allPublicRepos", {}).get("totalCount", user["repositories"]["totalCount"])

    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    longest = cur = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0

    current_streak = 0
    for idx, d in enumerate(reversed(days)):
        if d["contributionCount"] > 0:
            current_streak += 1
        elif idx == 0 and current_streak == 0:
            continue
        else:
            break

    active_days = sum(1 for d in days if d["contributionCount"] > 0)

    lang_bytes: dict[str, int] = {}
    for r in repos:
        if r["name"] in EXCLUDED_LANG_REPOS:
            continue
        for edge in r.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            if name in EXCLUDED_LANGS:
                continue
            lang_bytes[name] = lang_bytes.get(name, 0) + min(int(edge["size"]), PER_REPO_CAP_BYTES)

    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: -kv[1])
    total_lang = sum(v for _, v in sorted_langs) or 1
    # Cap displayed top languages to 5 (+ Other if remainder > 0, max 6 items)
    top_langs = []
    shown = 0
    for name, val in sorted_langs[:5]:
        top_langs.append({
            "name": name,
            "pct": val / total_lang * 100.0,
        })
        shown += val
    rest = total_lang - shown
    if rest > 0 and len(sorted_langs) > 5:
        top_langs.append({
            "name": "Other",
            "pct": rest / total_lang * 100.0,
        })

    latest_date = days[-1]["date"] if days else dt.datetime.now(CST).strftime("%Y-%m-%d")

    return {
        "total_contributions": cal["totalContributions"],
        "commits_year": cc["totalCommitContributions"],
        "public_repos": all_public_repos,
        "longest_streak": longest,
        "current_streak": current_streak,
        "active_days": active_days,
        "top_langs": top_langs,
        "repo_map": repo_map,
        "updated_date": latest_date,
        "weeks": weeks,
    }


def _corner_brackets(w: float, h: float, gold: str, cinnabar: str, size: float = 16.0, pad: float = 5.0, op: float = 0.72) -> str:
    """Antique-gold key-fret L-brackets (回纹) + tiny rotated cinnabar diamonds."""
    x0, y0 = pad, pad
    x1, y1 = w - pad, h - pad
    k = 4.0
    d = 2.0
    return (
        f'<g fill="none" stroke="{gold}" stroke-opacity="{op:.2f}" stroke-width="1.25" stroke-linecap="square">'
        f'<path d="M{x0:.1f} {y0 + size:.1f}V{y0 + k:.1f}L{x0 + k:.1f} {y0:.1f}H{x0 + size:.1f}"/>'
        f'<path d="M{x1:.1f} {y0 + size:.1f}V{y0 + k:.1f}L{x1 - k:.1f} {y0:.1f}H{x1 - size:.1f}"/>'
        f'<path d="M{x0:.1f} {y1 - size:.1f}V{y1 - k:.1f}L{x0 + k:.1f} {y1:.1f}H{x0 + size:.1f}"/>'
        f'<path d="M{x1:.1f} {y1 - size:.1f}V{y1 - k:.1f}L{x1 - k:.1f} {y1:.1f}H{x1 - size:.1f}"/>'
        f'</g>'
        f'<g fill="{cinnabar}" fill-opacity="0.88">'
        f'<rect x="{x0 + 3.2:.1f}" y="{y0 + 3.2:.1f}" width="{d * 1.4:.1f}" height="{d * 1.4:.1f}" transform="rotate(45 {x0 + 4.6:.1f} {y0 + 4.6:.1f})"/>'
        f'<rect x="{x1 - 6.0:.1f}" y="{y1 - 6.0:.1f}" width="{d * 1.4:.1f}" height="{d * 1.4:.1f}" transform="rotate(45 {x1 - 4.6:.1f} {y1 - 4.6:.1f})"/>'
        f'</g>'
    )


def _plum_rosette(cx: float, cy: float, scale: float, cinnabar: str, gold: str, opacity: float = 0.85) -> str:
    """Compact 5-petal cinnabar plum blossom rosette."""
    petals = "".join(
        f'<ellipse cx="0" cy="-5.2" rx="2.9" ry="3.8" fill="{cinnabar}" fill-opacity="{opacity:.2f}" transform="rotate({deg})"/>'
        for deg in (0, 72, 144, 216, 288)
    )
    return (
        f'<g transform="translate({cx:.1f} {cy:.1f}) scale({scale:.2f})">'
        f'{petals}'
        f'<circle cx="0" cy="0" r="1.9" fill="{gold}"/>'
        f'<circle cx="0" cy="0" r="0.8" fill="{cinnabar}"/>'
        f'</g>'
    )


def _seal_stamp(x: float, y: float, size: float, char: str, t: dict) -> str:
    return (
        f'<g>'
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="3.2" fill="{t["seal_bg"]}" stroke="{t["seal_border"]}" stroke-opacity="0.65" stroke-width="0.9"/>'
        f'<text x="{x + size / 2:.1f}" y="{y + size * 0.72:.1f}" text-anchor="middle" class="serif" font-size="{size * 0.58:.1f}" font-weight="700" fill="{t["seal_text"]}">{escape(char)}</text>'
        f'</g>'
    )


def update_readme_scene(readme_path: Path, phase: str) -> bool:
    """Update the active panoramic scene path in README.md for 0-lag GitHub CDN switching."""
    info = PHASES[phase]
    content = readme_path.read_text(encoding="utf-8")
    scene_block = (
        f"<!-- SCENE:START -->\n"
        f'<p align="center">\n'
        f'  <a href="https://renyxin.cc" title="renyxin.cc · 往生堂观星阁 · {info["title_en"]} · {info["title_zh"]} (UTC+8)">\n'
        f'    <img alt="renyxin · 千心の鱼 — 往生堂观星阁 · {info["title_en"]} · {info["title_zh"]}" src="{info["banner"]}" width="100%" />\n'
        f'  </a>\n'
        f'</p>\n'
        f"<!-- SCENE:END -->"
    )
    updated, count = re.subn(
        r"<!-- SCENE:START -->.*?<!-- SCENE:END -->",
        scene_block,
        content,
        flags=re.DOTALL,
    )
    if count == 0:
        raise RuntimeError("SCENE markers not found in README.md")
    if updated != content:
        readme_path.write_text(updated, encoding="utf-8")
        return True
    return False


def render_phase_icon(phase: str, gold: str, cinnabar: str) -> str:
    if phase == "dawn":
        return (
            f'<g class="celestial" fill="none" stroke="{gold}" stroke-width="1.45" stroke-linecap="round">'
            f'<path d="M5 19a5 5 0 0 1 10 0"/>'
            f'<line x1="2.5" y1="19" x2="17.5" y2="19" stroke="{cinnabar}"/>'
            f'<line x1="10" y1="9.5" x2="10" y2="11.5"/>'
            f'<line x1="5.2" y1="11.5" x2="6.6" y2="12.9"/>'
            f'<line x1="14.8" y1="11.5" x2="13.4" y2="12.9"/>'
            f'</g>'
        )
    if phase == "day":
        return (
            f'<g class="celestial">'
            f'{_plum_rosette(10, 16.5, 0.85, cinnabar, gold, 0.92)}'
            f'</g>'
        )
    if phase == "dusk":
        return (
            f'<g class="celestial" fill="none" stroke="{gold}" stroke-width="1.45" stroke-linecap="round">'
            f'<path d="M5.2 18.2a4.8 4.8 0 0 1 9.6 0" stroke="{cinnabar}"/>'
            f'<line x1="2.5" y1="18.2" x2="17.5" y2="18.2"/>'
            f'<line x1="5.5" y1="21.2" x2="14.5" y2="21.2" opacity="0.65"/>'
            f'</g>'
        )
    # night: stylized cinnabar plum blossom + warm gold core
    return (
        f'<g class="celestial">'
        f'{_plum_rosette(10, 16.5, 0.85, cinnabar, gold, 0.94)}'
        f'</g>'
    )


def render_tagline_svg(phase: str, mode: str) -> str:
    """Time-aware rotating greeting + role ribbon with clipPath protection against pill collision."""
    t = THEMES[mode]
    info = PHASES[phase]
    lines = [
        (info["title_en"], f'{info["title_zh"]} · {info["status_zh"]}', info["zh_x"]),
        ("AI Agent Engineering", "构建可验证的多阶段工作流与技能检索", 184),
        ("Embedded & Self-Hosted", "CSAPP · Arch Linux · KVM-over-IP / Headscale", 200),
        ("On-Device & Web 3D", "零云端端侧离线 AI 与 WebGL / Three.js 交互探索", 164),
    ]
    items_svg = []
    for idx, (en, zh, zh_x) in enumerate(lines):
        delay = idx * 4.0 - 0.6
        items_svg.append(
            f'<g class="slide" style="animation-delay:{delay:.1f}s">'
            f'<text x="28" y="21" class="mono" font-size="12.5" font-weight="600" fill="{t["gold"]}">{escape(en)}</text>'
            f'<text x="{zh_x}" y="21" class="sans" font-size="12.5" fill="{t["sub"]}">·  {escape(zh)}</text>'
            f'</g>'
        )
    slides = "\n    ".join(items_svg)
    phase_icon = render_phase_icon(phase, t["gold"], t["cinnabar_bright"])
    badge_text = escape(info["badge"])
    badge_w = int(len(info["badge"]) * 6.4 + 28)
    badge_x = 878 - badge_w
    clip_w = max(200, badge_x - 38)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 34" width="880" height="34" role="img" aria-label="Dynamic Nanjing observatory greeting and role tagline">
  <defs>
    <clipPath id="tagClip_{mode}">
      <rect x="24" y="0" width="{clip_w}" height="34"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }}
    @keyframes cycleLine {{
      0%   {{ opacity: 0; transform: translateY(6px); }}
      4%   {{ opacity: 1; transform: translateY(0px); }}
      21%  {{ opacity: 1; transform: translateY(0px); }}
      25%  {{ opacity: 0; transform: translateY(-6px); }}
      100% {{ opacity: 0; transform: translateY(-6px); }}
    }}
    @keyframes celestialBreath {{
      0%, 100% {{ opacity: 0.65; transform: scale(0.95); }}
      50%      {{ opacity: 1;    transform: scale(1.08); }}
    }}
    @keyframes dotBeat {{
      0%, 100% {{ opacity: 0.35; }}
      50%      {{ opacity: 1; }}
    }}
    .slide {{
      opacity: 0;
      animation: cycleLine 16s cubic-bezier(0.22, 1, 0.36, 1) infinite;
    }}
    .celestial {{
      transform-origin: 10px 16.5px;
      animation: celestialBreath 3.4s ease-in-out infinite;
    }}
    .pdot {{ animation: dotBeat 2.4s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .slide {{ animation: none; }}
      .slide:first-of-type {{ opacity: 1; }}
      .celestial, .pdot {{ animation: none; opacity: 0.92; }}
    }}
  </style>
  {phase_icon}
  <g clip-path="url(#tagClip_{mode})">
    {slides}
  </g>
  <!-- Right-aligned lacquer Nanjing phase pill -->
  <rect x="{badge_x}" y="6" width="{badge_w}" height="22" rx="11" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <circle class="pdot" cx="{badge_x + 11.5}" cy="17" r="2.6" fill="{t["live_dot"]}"/>
  <text x="{badge_x + 20}" y="20.5" class="mono" font-size="9.8" fill="{t["gold"]}">{badge_text}</text>
</svg>
'''


def render_focus_svg(mode: str) -> str:
    t = THEMES[mode]
    corners = _corner_brackets(880, 96, t["border_gold"], t["cinnabar"], size=18, pad=5.5, op=0.68)
    rosette = _plum_rosette(856, 20, 0.72, t["cinnabar"], t["gold"], opacity=0.82)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 96" width="880" height="96" role="img" aria-label="Core Focus Areas">
  <defs>
    <linearGradient id="focusBg_{mode}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["bg0"]}"/>
      <stop offset="56%" stop-color="{t["bg1"]}"/>
      <stop offset="100%" stop-color="{t["bg2"]}"/>
    </linearGradient>
    <radialGradient id="focusGlow_{mode}" cx="100%" cy="0%" r="55%">
      <stop offset="0%" stop-color="{t["cinnabar"]}" stop-opacity="{"0.16" if mode == "dark" else "0.07"}"/>
      <stop offset="100%" stop-color="{t["cinnabar"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="topGlint_{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["cinnabar"]}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t["gold"]}" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="{t["cinnabar"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="focusClip_{mode}">
      <rect x="1" y="1" width="878" height="94" rx="11"/>
    </clipPath>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }}
    .serif {{ font-family: Georgia, "Noto Serif SC", "Songti SC", serif; }}
    @keyframes topSweep {{
      0%   {{ transform: translateX(-260px); opacity: 0; }}
      15%  {{ opacity: 1; }}
      85%  {{ opacity: 1; }}
      100% {{ transform: translateX(940px); opacity: 0; }}
    }}
    @keyframes nodePulse {{
      0%, 100% {{ opacity: 0.38; }}
      50%      {{ opacity: 1; }}
    }}
    @keyframes cpuBeat {{
      0%, 100% {{ opacity: 0.25; transform: scale(0.78); }}
      50%      {{ opacity: 0.96; transform: scale(1.12); }}
    }}
    @keyframes orbGlow {{
      0%, 100% {{ opacity: 0.45; transform: scale(0.92); }}
      50%      {{ opacity: 1; transform: scale(1.1); }}
    }}
    .glint {{ animation: topSweep 6.6s ease-in-out infinite; }}
    .n1 {{ animation: nodePulse 2.4s ease-in-out 0.0s infinite; }}
    .n2 {{ animation: nodePulse 2.4s ease-in-out 0.8s infinite; }}
    .n3 {{ animation: nodePulse 2.4s ease-in-out 1.6s infinite; }}
    .core {{ transform-origin: 8px 8px; animation: cpuBeat 2.6s ease-in-out infinite; }}
    .orb {{ transform-origin: 8px 8px; animation: orbGlow 2.8s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .glint, .n1, .n2, .n3, .core, .orb {{ animation: none; }}
    }}
  </style>

  <rect x="1" y="1" width="878" height="94" rx="11" fill="url(#focusBg_{mode})" stroke="{t["border_gold"]}" stroke-opacity="{t["border_gold_op"]}" stroke-width="1"/>
  <rect x="5.5" y="5.5" width="869" height="85" rx="7.5" fill="none" stroke="{t["border_gold"]}" stroke-opacity="{t["inset_op"]}" stroke-width="1"/>
  <g clip-path="url(#focusClip_{mode})">
    <rect x="1" y="1" width="878" height="94" fill="url(#focusGlow_{mode})"/>
    <rect class="glint" x="0" y="0.5" width="240" height="2" fill="url(#topGlint_{mode})"/>
  </g>
  {corners}
  {rosette}

  <g>
    <g transform="translate(28, 31)" fill="none" stroke="{t["gold"]}" stroke-width="1.5" stroke-linecap="round">
      <path d="M5.2 4h5.6M4.5 5.6l2.6 4.8M11.5 5.6L8.9 10.4" opacity="0.55"/>
      <circle cx="3.5" cy="4" r="1.9" fill="{t["gold"]}" class="n1"/>
      <circle cx="12.5" cy="4" r="1.9" fill="{t["gold"]}" class="n2"/>
      <circle cx="8" cy="12" r="2.0" fill="{t["cinnabar"]}" stroke="{t["cinnabar"]}" class="n3"/>
    </g>
    <text x="54" y="42" class="sans" font-size="13.2" font-weight="600" fill="{t["text"]}">AI Agent Engineering</text>
    <text x="54" y="62" class="sans" font-size="11.5" fill="{t["sub"]}">可验证工作流与技能检索</text>
  </g>

  <line x1="293.3" y1="22" x2="293.3" y2="74" stroke="{t["hairline"]}" stroke-width="1"/>

  <g>
    <g transform="translate(319, 31)" fill="none" stroke="{t["cinnabar_bright"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
      <rect x="4.2" y="4.2" width="7.6" height="7.6" rx="1.4"/>
      <rect x="6.2" y="6.2" width="3.6" height="3.6" rx="0.6" fill="{t["gold"]}" stroke="none" class="core"/>
      <path d="M6.3 2v2.2M9.7 2v2.2M6.3 11.8V14M9.7 11.8V14M2 6.3h2.2M2 9.7h2.2M11.8 6.3H14M11.8 9.7H14"/>
    </g>
    <text x="345" y="42" class="sans" font-size="13.2" font-weight="600" fill="{t["text"]}">Embedded &amp; Self-Hosted</text>
    <text x="345" y="62" class="sans" font-size="11.5" fill="{t["sub"]}">CSAPP · Linux · KVM-over-IP</text>
  </g>

  <line x1="586.7" y1="22" x2="586.7" y2="74" stroke="{t["hairline"]}" stroke-width="1"/>

  <g>
    <g transform="translate(612, 31)" fill="none" stroke="{t["gold"]}" stroke-width="1.45" stroke-linecap="round">
      <polygon points="8,1.8 14,5.2 14,10.8 8,14.2 2,10.8 2,5.2" stroke="{t["gold"]}"/>
      <path d="M8 1.8V8M14 5.2L8 8M2 5.2L8 8M8 8v6.2" stroke-opacity="0.45"/>
      <circle cx="8" cy="8" r="2.1" fill="{t["cinnabar"]}" stroke="none" class="orb"/>
    </g>
    <text x="638" y="42" class="sans" font-size="13.2" font-weight="600" fill="{t["text"]}">On-Device &amp; Web 3D</text>
    <text x="638" y="62" class="sans" font-size="11.5" fill="{t["sub"]}">端侧离线 AI 与 WebGL / Three.js</text>
  </g>
</svg>
'''


def render_project_card(proj: dict, idx: int, stars: int, mode: str) -> str:
    t = THEMES[mode]
    accent = t[proj["accent"]]
    primary_lang = proj["lang"].split("·")[0].strip()
    lang_dot_color = LANG_COLORS[mode].get(primary_lang, t["gold"])
    pill_text = f"★ {stars}" if stars > 0 else proj["tag"]
    pill_w = max(56, int(len(pill_text) * 7.2 + 18))
    pill_x = 410 - pill_w
    wave_delay = idx * 0.75
    sheen_delay = idx * 1.4
    corners = _corner_brackets(432, 134, t["border_gold"], t["cinnabar"], size=13, pad=5, op=0.62)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 432 134" width="432" height="134" role="img" aria-label="{escape(proj["name"])}">
  <defs>
    <linearGradient id="cbg_{proj["slug"]}_{mode}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["bg0"]}"/>
      <stop offset="58%" stop-color="{t["bg1"]}"/>
      <stop offset="100%" stop-color="{t["bg2"]}"/>
    </linearGradient>
    <linearGradient id="sheen_{proj["slug"]}_{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["sheen"]}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t["sheen"]}" stop-opacity="{t["sheen_op"]}"/>
      <stop offset="100%" stop-color="{t["sheen"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="cardClip_{proj["slug"]}_{mode}">
      <rect x="1" y="1" width="430" height="132" rx="10.5"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }}
    @keyframes barBreath {{
      0%, 100% {{ opacity: 0.45; }}
      50%      {{ opacity: 1.0; }}
    }}
    @keyframes foilSweep {{
      0%   {{ transform: translateX(-160px) skewX(-22deg); }}
      24%  {{ transform: translateX(520px) skewX(-22deg); }}
      100% {{ transform: translateX(520px) skewX(-22deg); }}
    }}
    @keyframes iconFloat {{
      0%, 100% {{ transform: translateY(0px); }}
      50%      {{ transform: translateY(-1.8px); }}
    }}
    @keyframes dotPulse {{
      0%, 100% {{ opacity: 0.6; }}
      50%      {{ opacity: 1; }}
    }}
    .bar   {{ animation: barBreath 4.2s ease-in-out {wave_delay:.2f}s infinite; }}
    .foil  {{ animation: foilSweep 8.4s ease-in-out {sheen_delay:.2f}s infinite; }}
    .iflt  {{ animation: iconFloat 3.8s ease-in-out {wave_delay:.2f}s infinite; }}
    .ldot  {{ animation: dotPulse 3.4s ease-in-out {wave_delay:.2f}s infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .bar, .foil, .iflt, .ldot {{ animation: none; }}
    }}
  </style>

  <rect x="1" y="1" width="430" height="132" rx="10.5" fill="url(#cbg_{proj["slug"]}_{mode})" stroke="{t["border_gold"]}" stroke-opacity="{t["border_gold_op"]}" stroke-width="1"/>
  <rect x="5" y="5" width="422" height="124" rx="7" fill="none" stroke="{t["border_gold"]}" stroke-opacity="{t["inset_op"]}" stroke-width="1"/>
  <g clip-path="url(#cardClip_{proj["slug"]}_{mode})">
    <rect class="foil" x="0" y="0" width="120" height="134" fill="url(#sheen_{proj["slug"]}_{mode})"/>
  </g>
  {corners}

  <rect class="bar" x="1" y="24" width="3" height="86" rx="1.5" fill="{accent}"/>

  <g transform="translate(21, 21)">
    <g class="iflt" fill="none" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
      {ICONS[proj["icon"]]}
    </g>
  </g>
  <text x="45" y="34" class="sans" font-size="14.5" font-weight="600" fill="{t["text"]}">{escape(proj["name"])}</text>

  <rect x="{pill_x}" y="18" width="{pill_w}" height="22" rx="11" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <text x="{pill_x + pill_w / 2:.1f}" y="32.5" text-anchor="middle" class="mono" font-size="10.5" fill="{t["gold"] if stars > 0 else t["sub"]}">{escape(pill_text)}</text>

  <text x="21" y="61" class="sans" font-size="11.8" fill="{t["text"]}" opacity="0.92">{escape(proj["en"])}</text>
  <text x="21" y="82" class="sans" font-size="11.3" fill="{t["sub"]}">{escape(proj["zh"])}</text>

  <line x1="21" y1="99" x2="411" y2="99" stroke="{t["hairline"]}" stroke-width="1"/>
  <circle class="ldot" cx="26" cy="114.5" r="3.8" fill="{lang_dot_color}"/>
  <text x="36" y="118" class="mono" font-size="10.8" fill="{t["sub"]}">{escape(proj["lang"])}</text>
  <text x="411" y="118" text-anchor="end" class="mono" font-size="10.3" fill="{t["muted"]}">{escape(proj["tag"]) if stars > 0 else "r-y-ren/" + escape(proj["slug"])}</text>
</svg>
'''


def render_metrics_ribbon(metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    corners = _corner_brackets(880, 126, t["border_gold"], t["cinnabar"], size=18, pad=5.5, op=0.72)
    seal = _seal_stamp(16, 13, 18, "录", t)

    kpis = [
        (f'{metrics["total_contributions"]:,}', "Contributions (1Y)", t["gold"]),
        (f'{metrics["commits_year"]:,}', "Commits (1Y)", t["text"]),
        (f'{metrics["longest_streak"]}d', f'Best Streak · {metrics["current_streak"]}d now', t["cinnabar_bright"]),
        (f'{metrics["public_repos"]}', f'Public Repos · {metrics["active_days"]}d active', t["text"]),
    ]

    kpi_parts = []
    col_w = 880 / 4.0
    for idx, (val, label, color) in enumerate(kpis):
        x0 = idx * col_w
        cx = x0 + col_w / 2.0
        if idx > 0:
            kpi_parts.append(
                f'<line x1="{x0:.1f}" y1="22" x2="{x0:.1f}" y2="66" stroke="{t["hairline"]}" stroke-width="1"/>'
            )
        kpi_parts.append(
            f'<g>'
            f'<text x="{cx:.1f}" y="46" text-anchor="middle" class="serif" font-size="25" font-weight="700" fill="{color}">{escape(val)}</text>'
            f'<text x="{cx:.1f}" y="64" text-anchor="middle" class="sans" font-size="11" fill="{t["muted"]}">{escape(label)}</text>'
            f'</g>'
        )

    bar_x = 26.0
    bar_w = 828.0
    cursor = bar_x
    segs = []
    legend_items = []
    langs = metrics["top_langs"]
    palette = LANG_COLORS[mode]
    for idx, item in enumerate(langs):
        color = palette.get(item["name"], palette["Other"])
        seg_w = (item["pct"] / 100.0) * bar_w
        if idx == len(langs) - 1:
            seg_w = max(0.0, bar_x + bar_w - cursor)
        gap = 2.0 if idx < len(langs) - 1 else 0.0
        draw_w = max(2.0, seg_w - gap)
        segs.append(f'<rect x="{cursor:.1f}" y="82" width="{draw_w:.1f}" height="6" fill="{color}"/>')
        cursor += seg_w

    # Guaranteed zero-overlap legend (max 6 items, clipped strictly below x=720)
    lx = 26.0
    for item in langs:
        color = palette.get(item["name"], palette["Other"])
        lbl = f'{item["name"]} {item["pct"]:.1f}%'
        item_w = len(lbl) * 6.5 + 28.0
        if lx + item_w > 716.0:
            break
        legend_items.append(
            f'<circle cx="{lx + 4:.1f}" cy="105" r="3.4" fill="{color}"/>'
            f'<text x="{lx + 12:.1f}" y="108.5" class="mono" font-size="10.5" fill="{t["sub"]}">{escape(lbl)}</text>'
        )
        lx += item_w

    kpi_svg = "\n  ".join(kpi_parts)
    seg_svg = "\n    ".join(segs)
    leg_svg = "\n  ".join(legend_items)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 126" width="880" height="126" role="img" aria-label="GitHub Activity Metrics and Language Spectrum">
  <defs>
    <linearGradient id="mbg_{mode}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["bg0"]}"/>
      <stop offset="56%" stop-color="{t["bg1"]}"/>
      <stop offset="100%" stop-color="{t["bg2"]}"/>
    </linearGradient>
    <clipPath id="ribbonBar_{mode}">
      <rect x="26" y="82" width="828" height="6" rx="3"/>
    </clipPath>
    <linearGradient id="barShine_{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#f3d8a1" stop-opacity="0"/>
      <stop offset="50%" stop-color="#f3d8a1" stop-opacity="0.62"/>
      <stop offset="100%" stop-color="#f3d8a1" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; }}
    .serif {{ font-family: Georgia, "Noto Serif SC", "Songti SC", serif; }}
    @keyframes shineSlide {{
      0%   {{ transform: translateX(-140px); }}
      42%  {{ transform: translateX(920px); }}
      100% {{ transform: translateX(920px); }}
    }}
    @keyframes livePulse {{
      0%, 100% {{ opacity: 0.35; }}
      50%      {{ opacity: 1; }}
    }}
    .bshine  {{ animation: shineSlide 5.2s ease-in-out infinite; }}
    .ldot    {{ animation: livePulse 2.4s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .bshine, .ldot {{ animation: none; }}
    }}
  </style>

  <rect x="1" y="1" width="878" height="124" rx="11" fill="url(#mbg_{mode})" stroke="{t["border_gold"]}" stroke-opacity="{t["border_gold_op"]}" stroke-width="1"/>
  <rect x="5.5" y="5.5" width="869" height="115" rx="7.5" fill="none" stroke="{t["border_gold"]}" stroke-opacity="{t["inset_op"]}" stroke-width="1"/>
  {corners}
  {seal}

  {kpi_svg}

  <rect x="26" y="82" width="828" height="6" rx="3" fill="{t["track"]}"/>
  <g clip-path="url(#ribbonBar_{mode})">
    {seg_svg}
    <rect class="bshine" x="0" y="82" width="140" height="6" fill="url(#barShine_{mode})"/>
  </g>

  {leg_svg}
  <circle class="ldot" cx="738" cy="105" r="3" fill="{t["live_dot"]}"/>
  <text x="854" y="108.5" text-anchor="end" class="mono" font-size="10" fill="{t["muted"]}">synced {escape(metrics["updated_date"])}</text>
</svg>
'''


def main() -> int:
    parser = argparse.ArgumentParser(description="Update time-dynamic r-y-ren profile assets")
    parser.add_argument("--input", type=Path, help="Optional cached GraphQL JSON file")
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    parser.add_argument("--assets-dir", type=Path, default=Path("assets"))
    parser.add_argument("--phase", default="auto", choices=["auto", "dawn", "day", "dusk", "night"])
    parser.add_argument("--skip-scene", action="store_true", help="Do not touch README banner or tagline SVGs (server mode)")
    args = parser.parse_args()

    phase = detect_phase(args.phase)

    if args.input:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            print("ERROR: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
            return 1
        data = fetch_graphql(USERNAME, token)

    metrics = compute_metrics(data)
    assets = args.assets_dir
    proj_dir = assets / "projects"
    proj_dir.mkdir(parents=True, exist_ok=True)

    readme_changed = False if args.skip_scene else update_readme_scene(args.readme, phase)

    for mode in ("dark", "light"):
        if not args.skip_scene:
            (assets / f"tagline-{mode}.svg").write_text(render_tagline_svg(phase, mode), encoding="utf-8")
        (assets / f"focus-{mode}.svg").write_text(render_focus_svg(mode), encoding="utf-8")
        (assets / f"metrics-{mode}.svg").write_text(render_metrics_ribbon(metrics, mode), encoding="utf-8")
        for idx, proj in enumerate(FEATURED_PROJECTS):
            stars = metrics["repo_map"].get(proj["name"], {}).get("stargazerCount", 0)
            (proj_dir / f'{proj["slug"]}-{mode}.svg').write_text(
                render_project_card(proj, idx, stars, mode), encoding="utf-8"
            )

    print(
        f"Updated profile assets for {USERNAME}: phase={phase}, skip_scene={args.skip_scene}, "
        f"readme_changed={readme_changed}, contributions={metrics['total_contributions']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
