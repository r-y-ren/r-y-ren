#!/usr/bin/env python3
"""Generate time-dynamic & theme-adaptive animated editorial assets for r-y-ren.

Switches the panoramic coastal observatory banner and celestial greeting across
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
    "contest-compass-export",
}
EXCLUDED_LANGS = {"PowerShell", "Batchfile", "Makefile", "Dockerfile", "HTML", "CSS", "SCSS"}
PER_REPO_CAP_BYTES = 350_000

PHASES = {
    "dawn": {
        "banner": "./assets/scenes/banner-dawn.webp",
        "title_en": "Good Morning",
        "title_zh": "黎明晨曦",
        "status_zh": "晨雾未散，南京观测站开启新的一天",
        "badge": "NANJING · DAWN (UTC+8)",
        "zh_x": 124,
        "icon": "dawn",
    },
    "day": {
        "banner": "./assets/scenes/banner-day.webp",
        "title_en": "Good Day",
        "title_zh": "清透白昼",
        "status_zh": "海风晴空，专注编码与系统打磨",
        "badge": "NANJING · DAY (UTC+8)",
        "zh_x": 100,
        "icon": "day",
    },
    "dusk": {
        "banner": "./assets/scenes/banner-dusk.webp",
        "title_en": "Golden Hour",
        "title_zh": "琥珀暮色",
        "status_zh": "晚霞铺满海面，灯塔与提灯渐次亮起",
        "badge": "NANJING · DUSK (UTC+8)",
        "zh_x": 120,
        "icon": "dusk",
    },
    "night": {
        "banner": "./assets/scenes/banner-night.webp",
        "title_en": "Starry Night",
        "title_zh": "银河星夜",
        "status_zh": "深空观测时刻，提灯映照代码与星轨",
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
        "surface": "#111720",
        "border": "#222d3b",
        "hairline": "#1d2735",
        "text": "#e6edf5",
        "sub": "#95a3b5",
        "muted": "#6e7c8e",
        "slate": "#7fa4c8",
        "amber": "#dfb47a",
        "pill_bg": "#182230",
        "pill_border": "#273548",
        "track": "#1b2534",
        "sheen": "#ffffff",
        "sheen_op": "0.06",
        "live_dot": "#7fa4c8",
    },
    "light": {
        "surface": "#fbfcfe",
        "border": "#dce4ee",
        "hairline": "#e6ecf3",
        "text": "#1b2430",
        "sub": "#546375",
        "muted": "#758496",
        "slate": "#385878",
        "amber": "#9c6d32",
        "pill_bg": "#f1f5f9",
        "pill_border": "#d6e0eb",
        "track": "#e5ecf3",
        "sheen": "#9c6d32",
        "sheen_op": "0.07",
        "live_dot": "#385878",
    },
}

LANG_COLORS = {
    "Python": "#5889b5",
    "Java": "#c98549",
    "Kotlin": "#9b7ee0",
    "TypeScript": "#4a86cf",
    "JavaScript": "#d6b75c",
    "Go": "#4fa8c9",
    "Rust": "#cc8c6c",
    "Shell": "#72b862",
    "Astro": "#d97a5b",
    "Other": "#7c8a9b",
}

FEATURED_PROJECTS = [
    {
        "slug": "extra-conscious",
        "name": "extra-conscious",
        "en": "Verifiable AI reconnaissance & skill retrieval workflow",
        "zh": "六阶段可验证侦察与混合技能检索，突破 Agent 认知盲区",
        "lang": "Python",
        "lang_color": "#5889b5",
        "tag": "Agent Workflow",
        "accent": "slate",
        "icon": "compass",
    },
    {
        "slug": "fn-ladder",
        "name": "fn-ladder",
        "en": "Function-granular AI coding suite with hard stage gates",
        "zh": "「函数阶梯」AI 编程开发流技能套件，硬闸门防假完成",
        "lang": "Shell · Python",
        "lang_color": "#72b862",
        "tag": "Agent Skills",
        "accent": "amber",
        "icon": "layers",
    },
    {
        "slug": "Local-Album",
        "name": "Local-Album",
        "en": "Fully offline Android smart photo manager & on-device AI",
        "zh": "纯本地离线 Android 智能相册，索引搜索与 AI 零云端运行",
        "lang": "Kotlin · Java",
        "lang_color": "#9b7ee0",
        "tag": "On-Device AI",
        "accent": "amber",
        "icon": "photo",
    },
    {
        "slug": "kvmhub",
        "name": "kvmhub",
        "en": "Self-hosted KVM-over-IP & Headscale campus gateway",
        "zh": "LattePanda 3 Delta 自托管 KVM-over-IP 与离线组网盒子",
        "lang": "Go · Rust",
        "lang_color": "#4fa8c9",
        "tag": "Hardware",
        "accent": "slate",
        "icon": "cpu",
    },
    {
        "slug": "contest-compass",
        "name": "contest-compass",
        "en": "Competition intelligence KB & traceable doc/PPT pipeline",
        "zh": "「竞赛罗盘」赛事知识库自动化、参考方案与可溯源文档产线",
        "lang": "Python · Typst",
        "lang_color": "#5889b5",
        "tag": "Automation",
        "accent": "slate",
        "icon": "book",
    },
    {
        "slug": "renyxin",
        "name": "renyxin",
        "en": "Handcrafted personal observatory site · renyxin.cc",
        "zh": "从零打造的「星穹档案」个人主页，3D 星野与学习日志",
        "lang": "Astro · TypeScript",
        "lang_color": "#4a86cf",
        "tag": "renyxin.cc ↗",
        "accent": "amber",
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
    top_langs = []
    shown = 0
    for name, val in sorted_langs[:6]:
        top_langs.append({
            "name": name,
            "pct": val / total_lang * 100.0,
            "color": LANG_COLORS.get(name, "#7fa4c8"),
        })
        shown += val
    rest = total_lang - shown
    if rest > 0 and len(sorted_langs) > 6:
        top_langs.append({
            "name": "Other",
            "pct": rest / total_lang * 100.0,
            "color": LANG_COLORS["Other"],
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


def update_readme_scene(readme_path: Path, phase: str) -> bool:
    """Update the active panoramic scene path in README.md for 0-lag GitHub CDN switching."""
    info = PHASES[phase]
    content = readme_path.read_text(encoding="utf-8")
    scene_block = (
        f"<!-- SCENE:START -->\n"
        f'<p align="center">\n'
        f'  <a href="https://renyxin.cc" title="renyxin.cc · {info["title_en"]} · {info["title_zh"]} (UTC+8)">\n'
        f'    <img alt="renyxin · 千心の鱼 — {info["title_en"]} · {info["title_zh"]}" src="{info["banner"]}" width="100%" />\n'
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


def render_phase_icon(phase: str, color: str) -> str:
    if phase == "dawn":
        return (
            f'<g class="celestial" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round">'
            f'<path d="M5 19a5 5 0 0 1 10 0"/>'
            f'<line x1="2.5" y1="19" x2="17.5" y2="19"/>'
            f'<line x1="10" y1="9.5" x2="10" y2="11.5"/>'
            f'<line x1="5.2" y1="11.5" x2="6.6" y2="12.9"/>'
            f'<line x1="14.8" y1="11.5" x2="13.4" y2="12.9"/>'
            f'</g>'
        )
    if phase == "day":
        return (
            f'<g class="celestial" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round">'
            f'<circle cx="10" cy="16" r="3.4"/>'
            f'<path d="M10 9.6v1.6M10 20.8v1.6M3.6 16h1.6M14.8 16h1.6M5.5 11.5l1.1 1.1M13.4 19.4l1.1 1.1M14.5 11.5l-1.1 1.1M6.6 19.4l-1.1 1.1"/>'
            f'</g>'
        )
    if phase == "dusk":
        return (
            f'<g class="celestial" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round">'
            f'<path d="M5.2 18.2a4.8 4.8 0 0 1 9.6 0"/>'
            f'<line x1="2.5" y1="18.2" x2="17.5" y2="18.2"/>'
            f'<line x1="5.5" y1="21.2" x2="14.5" y2="21.2" opacity="0.6"/>'
            f'</g>'
        )
    # night
    return (
        f'<path class="celestial" d="M10 9 L11.5 14.5 L17 16 L11.5 17.5 L10 23 L8.5 17.5 L3 16 L8.5 14.5 Z" fill="{color}"/>'
    )


def render_tagline_svg(phase: str, mode: str) -> str:
    """Time-aware rotating greeting + role ribbon with Nanjing observatory phase pill."""
    t = THEMES[mode]
    info = PHASES[phase]
    lines = [
        (info["title_en"], f'{info["title_zh"]} · {info["status_zh"]}', info["zh_x"]),
        ("AI Agent Engineering", "构建可验证的多阶段工作流与技能检索", 184),
        ("Embedded & Self-Hosted", "CSAPP · Arch Linux · KVM-over-IP / Headscale", 200),
        ("On-Device Local AI", "零云端端侧离线智能与本地推理探索", 168),
    ]
    items_svg = []
    for idx, (en, zh, zh_x) in enumerate(lines):
        delay = idx * 4.0 - 0.6
        items_svg.append(
            f'<g class="slide" style="animation-delay:{delay:.1f}s">'
            f'<text x="26" y="21" class="mono" font-size="12.5" font-weight="600" fill="{t["amber"]}">{escape(en)}</text>'
            f'<text x="{zh_x}" y="21" class="sans" font-size="12.5" fill="{t["sub"]}">·  {escape(zh)}</text>'
            f'</g>'
        )
    slides = "\n  ".join(items_svg)
    phase_icon = render_phase_icon(phase, t["amber"])
    badge_text = escape(info["badge"])
    badge_w = int(len(info["badge"]) * 6.4 + 26)
    badge_x = 878 - badge_w

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 34" width="880" height="34" role="img" aria-label="Dynamic Nanjing observatory greeting and role tagline">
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
      0%, 100% {{ opacity: 0.55; transform: scale(0.94); }}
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
      transform-origin: 10px 16px;
      animation: celestialBreath 3.4s ease-in-out infinite;
    }}
    .pdot {{
      animation: dotBeat 2.6s ease-in-out infinite;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .slide {{ animation: none; }}
      .slide:first-of-type {{ opacity: 1; }}
      .celestial, .pdot {{ animation: none; opacity: 0.9; }}
    }}
  </style>
  {phase_icon}
  {slides}
  <!-- Subtle right-aligned current Nanjing phase pill -->
  <rect x="{badge_x}" y="6" width="{badge_w}" height="21" rx="10.5" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <circle class="pdot" cx="{badge_x + 11}" cy="16.5" r="2.6" fill="{t["amber"]}"/>
  <text x="{badge_x + 19}" y="20" class="mono" font-size="9.8" fill="{t["muted"]}">{badge_text}</text>
</svg>
'''


def render_focus_svg(mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 86" width="880" height="86" role="img" aria-label="Core Focus Areas">
  <defs>
    <linearGradient id="topGlint_{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["slate"]}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t["amber"]}" stop-opacity="0.82"/>
      <stop offset="100%" stop-color="{t["slate"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="focusClip_{mode}">
      <rect x="1" y="1" width="878" height="84" rx="12"/>
    </clipPath>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }}
    @keyframes topSweep {{
      0%   {{ transform: translateX(-260px); opacity: 0; }}
      15%  {{ opacity: 1; }}
      85%  {{ opacity: 1; }}
      100% {{ transform: translateX(940px); opacity: 0; }}
    }}
    @keyframes nodePulse {{
      0%, 100% {{ opacity: 0.35; }}
      50%      {{ opacity: 1; }}
    }}
    @keyframes cpuBeat {{
      0%, 100% {{ opacity: 0.2; transform: scale(0.75); }}
      50%      {{ opacity: 0.95; transform: scale(1.12); }}
    }}
    @keyframes scanLine {{
      0%, 100% {{ transform: translateY(0px); opacity: 0.3; }}
      50%      {{ transform: translateY(7px); opacity: 1; }}
    }}
    .glint {{ animation: topSweep 6.8s ease-in-out infinite; }}
    .n1 {{ animation: nodePulse 2.4s ease-in-out 0.0s infinite; }}
    .n2 {{ animation: nodePulse 2.4s ease-in-out 0.8s infinite; }}
    .n3 {{ animation: nodePulse 2.4s ease-in-out 1.6s infinite; }}
    .core {{ transform-origin: 8px 8px; animation: cpuBeat 2.6s ease-in-out infinite; }}
    .scan {{ animation: scanLine 2.4s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .glint, .n1, .n2, .n3, .core, .scan {{ animation: none; }}
    }}
  </style>

  <rect x="1" y="1" width="878" height="84" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <g clip-path="url(#focusClip_{mode})">
    <rect class="glint" x="0" y="0.5" width="240" height="2" fill="url(#topGlint_{mode})"/>
  </g>

  <g>
    <g transform="translate(22, 26)" fill="none" stroke="{t["slate"]}" stroke-width="1.5" stroke-linecap="round">
      <path d="M5.2 4h5.6M4.5 5.6l2.6 4.8M11.5 5.6L8.9 10.4" opacity="0.55"/>
      <circle cx="3.5" cy="4" r="1.9" fill="{t["slate"]}" class="n1"/>
      <circle cx="12.5" cy="4" r="1.9" fill="{t["slate"]}" class="n2"/>
      <circle cx="8" cy="12" r="1.9" fill="{t["amber"]}" stroke="{t["amber"]}" class="n3"/>
    </g>
    <text x="48" y="37" class="sans" font-size="13" font-weight="600" fill="{t["text"]}">AI Agent Engineering</text>
    <text x="48" y="57" class="sans" font-size="11.5" fill="{t["sub"]}">可验证工作流与技能检索</text>
  </g>

  <line x1="293.3" y1="18" x2="293.3" y2="68" stroke="{t["hairline"]}" stroke-width="1"/>

  <g>
    <g transform="translate(315, 26)" fill="none" stroke="{t["amber"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
      <rect x="4.2" y="4.2" width="7.6" height="7.6" rx="1.4"/>
      <rect x="6.2" y="6.2" width="3.6" height="3.6" rx="0.6" fill="{t["amber"]}" stroke="none" class="core"/>
      <path d="M6.3 2v2.2M9.7 2v2.2M6.3 11.8V14M9.7 11.8V14M2 6.3h2.2M2 9.7h2.2M11.8 6.3H14M11.8 9.7H14"/>
    </g>
    <text x="341" y="37" class="sans" font-size="13" font-weight="600" fill="{t["text"]}">Embedded &amp; Self-Hosted</text>
    <text x="341" y="57" class="sans" font-size="11.5" fill="{t["sub"]}">CSAPP · Linux · KVM-over-IP</text>
  </g>

  <line x1="586.7" y1="18" x2="586.7" y2="68" stroke="{t["hairline"]}" stroke-width="1"/>

  <g>
    <g transform="translate(609, 26)" fill="none" stroke="{t["slate"]}" stroke-width="1.5" stroke-linecap="round">
      <rect x="4" y="1.8" width="8" height="12.4" rx="1.8"/>
      <line x1="5.6" y1="4.2" x2="10.4" y2="4.2" stroke="{t["amber"]}" stroke-width="1.2" class="scan"/>
      <line x1="7" y1="12.2" x2="9" y2="12.2"/>
    </g>
    <text x="635" y="37" class="sans" font-size="13" font-weight="600" fill="{t["text"]}">On-Device Local AI</text>
    <text x="635" y="57" class="sans" font-size="11.5" fill="{t["sub"]}">零云端离线智能与端侧推理</text>
  </g>
</svg>
'''


def render_project_card(proj: dict, idx: int, stars: int, mode: str) -> str:
    t = THEMES[mode]
    accent = t[proj["accent"]]
    pill_text = f"★ {stars}" if stars > 0 else proj["tag"]
    pill_w = max(54, int(len(pill_text) * 7.2 + 18))
    pill_x = 412 - pill_w
    wave_delay = idx * 0.75
    sheen_delay = idx * 1.4

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 432 128" width="432" height="128" role="img" aria-label="{escape(proj["name"])}">
  <defs>
    <linearGradient id="sheen_{proj["slug"]}_{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["sheen"]}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t["sheen"]}" stop-opacity="{t["sheen_op"]}"/>
      <stop offset="100%" stop-color="{t["sheen"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="cardClip_{proj["slug"]}_{mode}">
      <rect x="1" y="1" width="430" height="126" rx="11"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }}
    @keyframes barBreath {{
      0%, 100% {{ opacity: 0.42; }}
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

  <rect x="1" y="1" width="430" height="126" rx="11" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <g clip-path="url(#cardClip_{proj["slug"]}_{mode})">
    <rect class="foil" x="0" y="0" width="120" height="128" fill="url(#sheen_{proj["slug"]}_{mode})"/>
  </g>

  <rect class="bar" x="1" y="18" width="3" height="92" rx="1.5" fill="{accent}"/>

  <g transform="translate(20, 19)">
    <g class="iflt" fill="none" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
      {ICONS[proj["icon"]]}
    </g>
  </g>
  <text x="44" y="32" class="sans" font-size="14.5" font-weight="600" fill="{t["text"]}">{escape(proj["name"])}</text>

  <rect x="{pill_x}" y="16" width="{pill_w}" height="22" rx="11" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <text x="{pill_x + pill_w / 2:.1f}" y="30.5" text-anchor="middle" class="mono" font-size="10.5" fill="{t["amber"] if stars > 0 else t["sub"]}">{escape(pill_text)}</text>

  <text x="20" y="59" class="sans" font-size="12" fill="{t["text"]}" opacity="0.9">{escape(proj["en"])}</text>
  <text x="20" y="80" class="sans" font-size="11.5" fill="{t["sub"]}">{escape(proj["zh"])}</text>

  <line x1="20" y1="96" x2="412" y2="96" stroke="{t["hairline"]}" stroke-width="1"/>
  <circle class="ldot" cx="25" cy="111" r="3.8" fill="{proj["lang_color"]}"/>
  <text x="35" y="114.5" class="mono" font-size="11" fill="{t["sub"]}">{escape(proj["lang"])}</text>
  <text x="412" y="114.5" text-anchor="end" class="mono" font-size="10.5" fill="{t["muted"]}">{escape(proj["tag"]) if stars > 0 else "r-y-ren/" + escape(proj["slug"])}</text>
</svg>
'''


def render_metrics_ribbon(metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    kpis = [
        (f'{metrics["total_contributions"]:,}', "Contributions (1Y)", t["amber"]),
        (f'{metrics["commits_year"]:,}', "Commits (1Y)", t["text"]),
        (f'{metrics["longest_streak"]}d', f'Best Streak · {metrics["current_streak"]}d now', t["slate"]),
        (f'{metrics["public_repos"]}', f'Public Repos · {metrics["active_days"]}d active', t["text"]),
    ]

    kpi_parts = []
    col_w = 880 / 4.0
    for idx, (val, label, color) in enumerate(kpis):
        x0 = idx * col_w
        cx = x0 + col_w / 2.0
        if idx > 0:
            kpi_parts.append(
                f'<line x1="{x0:.1f}" y1="18" x2="{x0:.1f}" y2="62" stroke="{t["hairline"]}" stroke-width="1"/>'
            )
        kpi_parts.append(
            f'<g>'
            f'<text x="{cx:.1f}" y="42" text-anchor="middle" class="serif" font-size="25" font-weight="700" fill="{color}">{escape(val)}</text>'
            f'<text x="{cx:.1f}" y="60" text-anchor="middle" class="sans" font-size="11" fill="{t["muted"]}">{escape(label)}</text>'
            f'</g>'
        )

    bar_x = 24.0
    bar_w = 832.0
    cursor = bar_x
    segs = []
    legend_items = []
    langs = metrics["top_langs"]
    for idx, item in enumerate(langs):
        seg_w = (item["pct"] / 100.0) * bar_w
        if idx == len(langs) - 1:
            seg_w = max(0.0, bar_x + bar_w - cursor)
        gap = 2.0 if idx < len(langs) - 1 else 0.0
        draw_w = max(2.0, seg_w - gap)
        segs.append(f'<rect x="{cursor:.1f}" y="78" width="{draw_w:.1f}" height="6" fill="{item["color"]}"/>')
        cursor += seg_w

    lx = 24.0
    for item in langs:
        lbl = f'{item["name"]} {item["pct"]:.1f}%'
        legend_items.append(
            f'<circle cx="{lx + 4:.1f}" cy="99" r="3.4" fill="{item["color"]}"/>'
            f'<text x="{lx + 12:.1f}" y="102.5" class="mono" font-size="10.5" fill="{t["sub"]}">{escape(lbl)}</text>'
        )
        lx += len(lbl) * 6.4 + 26.0

    kpi_svg = "\n  ".join(kpi_parts)
    seg_svg = "\n    ".join(segs)
    leg_svg = "\n  ".join(legend_items)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 116" width="880" height="116" role="img" aria-label="GitHub Activity Metrics and Language Spectrum">
  <defs>
    <clipPath id="ribbonBar_{mode}">
      <rect x="24" y="78" width="832" height="6" rx="3"/>
    </clipPath>
    <linearGradient id="barShine_{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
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
      0%, 100% {{ opacity: 0.3; }}
      50%      {{ opacity: 1; }}
    }}
    .bshine  {{ animation: shineSlide 5.2s ease-in-out infinite; }}
    .ldot    {{ animation: livePulse 2.4s ease-in-out infinite; }}
    @media (prefers-reduced-motion: reduce) {{
      .bshine, .ldot {{ animation: none; }}
    }}
  </style>

  <rect x="1" y="1" width="878" height="114" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>

  {kpi_svg}

  <rect x="24" y="78" width="832" height="6" rx="3" fill="{t["track"]}"/>
  <g clip-path="url(#ribbonBar_{mode})">
    {seg_svg}
    <rect class="bshine" x="0" y="78" width="140" height="6" fill="url(#barShine_{mode})"/>
  </g>

  {leg_svg}
  <circle class="ldot" cx="748" cy="99" r="3" fill="{t["live_dot"]}"/>
  <text x="856" y="102.5" text-anchor="end" class="mono" font-size="10" fill="{t["muted"]}">synced {escape(metrics["updated_date"])}</text>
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
