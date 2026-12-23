#!/usr/bin/env python3
"""Dynamic Observatory Server for r-y-ren's GitHub Profile (往生堂观星阁).

Zero external dependencies (Python 3.12 stdlib only).
Serves real-time Nanjing (UTC+8) astronomical phase banners (Dawn / Day / Dusk / Night)
and live weather-aware animated SVG taglines with GitHub Camo cache-busting headers.

Endpoints:
  GET /banner.webp?phase=auto|dawn|day|dusk|night
  GET /tagline.svg?theme=dark|light&phase=auto|dawn|day|dusk|night
  GET /status.json
  GET /healthz
  GET /preview
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from xml.sax.saxutils import escape

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("observatory")

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
ASSETS_DIR = Path(os.environ.get("ASSETS_DIR", Path(__file__).resolve().parent.parent / "assets"))
SCENES_DIR = ASSETS_DIR / "scenes"

# Nanjing / NJUPT coordinates
LAT = float(os.environ.get("OBS_LAT", "32.0603"))
LON = float(os.environ.get("OBS_LON", "118.7969"))
CITY_EN = os.environ.get("OBS_CITY_EN", "NANJING")
CITY_ZH = os.environ.get("OBS_CITY_ZH", "南京")
WEATHER_TTL_SEC = int(os.environ.get("WEATHER_TTL_SEC", "900"))  # 15 minutes
DISABLE_WEATHER = os.environ.get("DISABLE_WEATHER", "0") == "1"

CST = dt.timezone(dt.timedelta(hours=8))

WMO_WEATHER = {
    0: ("Clear", "晴"),
    1: ("Mainly Clear", "晴朗"),
    2: ("Partly Cloudy", "少云"),
    3: ("Overcast", "阴"),
    45: ("Fog", "雾"),
    48: ("Rime Fog", "冻雾"),
    51: ("Light Drizzle", "细雨"),
    53: ("Drizzle", "小雨"),
    55: ("Dense Drizzle", "微雨"),
    56: ("Freezing Drizzle", "冻毛雨"),
    57: ("Freezing Drizzle", "冻雨"),
    61: ("Light Rain", "小雨"),
    63: ("Rain", "中雨"),
    65: ("Heavy Rain", "大雨"),
    66: ("Freezing Rain", "冻雨"),
    67: ("Heavy Freezing Rain", "强冻雨"),
    71: ("Light Snow", "小雪"),
    73: ("Snow", "中雪"),
    75: ("Heavy Snow", "大雪"),
    77: ("Snow Grains", "米雪"),
    80: ("Showers", "阵雨"),
    81: ("Rain Showers", "阵雨"),
    82: ("Heavy Showers", "强阵雨"),
    85: ("Snow Showers", "阵雪"),
    86: ("Heavy Snow Showers", "强阵雪"),
    95: ("Thunderstorm", "雷雨"),
    96: ("Thunderstorm", "雷阵雨"),
    99: ("Severe Storm", "强雷雨"),
}

PHASES = {
    "dawn": {
        "file": "banner-dawn.webp",
        "title_en": "Good Morning",
        "title_zh": "黎明晨曦",
        "status_zh": "晓雾拂梅，观星阁启新晨",
        "zh_x": 124,
    },
    "day": {
        "file": "banner-day.webp",
        "title_en": "Good Day",
        "title_zh": "清透白昼",
        "status_zh": "晴岚映檐，专注编码与系统打磨",
        "zh_x": 100,
    },
    "dusk": {
        "file": "banner-dusk.webp",
        "title_en": "Golden Hour",
        "title_zh": "绯霞暮色",
        "status_zh": "绯霞满水，提灯与朱檐渐次亮起",
        "zh_x": 120,
    },
    "night": {
        "file": "banner-night.webp",
        "title_en": "Starry Night",
        "title_zh": "星河夜檐",
        "status_zh": "星河垂檐，提灯映照代码与星轨",
        "zh_x": 124,
    },
}

THEMES = {
    "dark": {
        "sub": "#c2b3a3",
        "muted": "#8d7e73",
        "gold": "#e6c98f",
        "cinnabar": "#f06d5a",
        "pill_bg": "#221625",
        "pill_border": "#51383c",
    },
    "light": {
        "sub": "#5f4c48",
        "muted": "#8a766d",
        "gold": "#9e7334",
        "cinnabar": "#c43b31",
        "pill_bg": "#f3e8d7",
        "pill_border": "#dcc5a4",
    },
}

# Preload animated WebP banners into memory for instant zero-I/O responses
BANNER_CACHE: dict[str, bytes] = {}


def load_banners() -> None:
    for phase, info in PHASES.items():
        p = SCENES_DIR / info["file"]
        if not p.is_file():
            raise FileNotFoundError(f"Missing scene asset: {p}")
        BANNER_CACHE[phase] = p.read_bytes()
    log.info(
        "Loaded %d animated scenes from %s (%d KB total)",
        len(BANNER_CACHE),
        SCENES_DIR,
        sum(len(v) for v in BANNER_CACHE.values()) // 1024,
    )


class WeatherStore:
    """Thread-safe 15-minute TTL cache for Nanjing weather + astronomical sunrise/sunset."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._expires_at = 0.0
        self._data: dict | None = None

    def get(self) -> dict | None:
        if DISABLE_WEATHER:
            return None
        now = time.monotonic()
        with self._lock:
            if self._data is not None and now < self._expires_at:
                return self._data
        fetched = self._fetch()
        with self._lock:
            if fetched is not None:
                self._data = fetched
                self._expires_at = now + WEATHER_TTL_SEC
            else:
                self._expires_at = now + 120
            return self._data

    def _fetch(self) -> dict | None:
        url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={LAT}&longitude={LON}"
            f"&current=temperature_2m,weather_code,wind_speed_10m"
            f"&daily=sunrise,sunset"
            f"&timezone=Asia%2FShanghai&forecast_days=1"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "r-y-ren-observatory/2.0"})
        try:
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            cur = raw.get("current", {})
            daily = raw.get("daily", {})
            code = int(cur.get("weather_code", 0))
            label_en, label_zh = WMO_WEATHER.get(code, ("Clear", "晴"))
            sunrise_iso = (daily.get("sunrise") or [""])[0]
            sunset_iso = (daily.get("sunset") or [""])[0]
            return {
                "temp_c": round(float(cur.get("temperature_2m", 0.0))),
                "code": code,
                "label_en": label_en,
                "label_zh": label_zh,
                "sunrise": sunrise_iso[11:16] if len(sunrise_iso) >= 16 else None,
                "sunset": sunset_iso[11:16] if len(sunset_iso) >= 16 else None,
            }
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
            log.warning("Open-Meteo fetch failed (using fallback): %s", exc)
            return None


WEATHER = WeatherStore()


def _hhmm_to_minutes(hhmm: str | None) -> int | None:
    if not hhmm or ":" not in hhmm:
        return None
    try:
        h, m = hhmm.split(":", 1)
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def resolve_phase(now_cst: dt.datetime, weather: dict | None, override: str | None = None) -> str:
    if override in PHASES:
        return override

    mins = now_cst.hour * 60 + now_cst.minute
    sr = _hhmm_to_minutes(weather["sunrise"]) if weather else None
    ss = _hhmm_to_minutes(weather["sunset"]) if weather else None

    if sr is not None and ss is not None:
        if sr - 45 <= mins < sr + 75:
            return "dawn"
        if sr + 75 <= mins < ss - 45:
            return "day"
        if ss - 45 <= mins < ss + 45:
            return "dusk"
        return "night"

    h = now_cst.hour
    if 5 <= h < 9:
        return "dawn"
    if 9 <= h < 17:
        return "day"
    if 17 <= h < 20:
        return "dusk"
    return "night"


def _plum_rosette(cx: float, cy: float, scale: float, cinnabar: str, gold: str) -> str:
    petals = "".join(
        f'<ellipse cx="0" cy="-5.2" rx="2.9" ry="3.8" fill="{cinnabar}" fill-opacity="0.92" transform="rotate({deg})"/>'
        for deg in (0, 72, 144, 216, 288)
    )
    return (
        f'<g transform="translate({cx:.1f} {cy:.1f}) scale({scale:.2f})">'
        f'{petals}'
        f'<circle cx="0" cy="0" r="1.9" fill="{gold}"/>'
        f'<circle cx="0" cy="0" r="0.8" fill="{cinnabar}"/>'
        f'</g>'
    )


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
    if phase == "dusk":
        return (
            f'<g class="celestial" fill="none" stroke="{gold}" stroke-width="1.45" stroke-linecap="round">'
            f'<path d="M5.2 18.2a4.8 4.8 0 0 1 9.6 0" stroke="{cinnabar}"/>'
            f'<line x1="2.5" y1="18.2" x2="17.5" y2="18.2"/>'
            f'<line x1="5.5" y1="21.2" x2="14.5" y2="21.2" opacity="0.65"/>'
            f'</g>'
        )
    return f'<g class="celestial">{_plum_rosette(10, 16.5, 0.85, cinnabar, gold)}</g>'


def render_live_tagline_svg(phase: str, mode: str, now_cst: dt.datetime, weather: dict | None) -> str:
    t = THEMES.get(mode, THEMES["dark"])
    info = PHASES[phase]
    time_str = now_cst.strftime("%H:%M")

    if weather:
        greeting_zh = f'{info["title_zh"]} · {CITY_ZH} {weather["temp_c"]}°C {weather["label_zh"]} · {info["status_zh"]}'
        badge_raw = f'{CITY_EN} · {time_str} CST · {weather["temp_c"]}°C {weather["label_en"].upper()}'
    else:
        greeting_zh = f'{info["title_zh"]} · {info["status_zh"]}'
        badge_raw = f'{CITY_EN} · {time_str} CST · {phase.upper()}'

    lines = [
        (info["title_en"], greeting_zh, info["zh_x"]),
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
    phase_icon = render_phase_icon(phase, t["gold"], t["cinnabar"])
    badge_w = int(len(badge_raw) * 6.2 + 28)
    badge_x = 878 - badge_w
    clip_w = max(200, badge_x - 38)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 34" width="880" height="34" role="img" aria-label="Live Nanjing observatory status and role tagline">
  <defs>
    <clipPath id="liveTagClip_{mode}">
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
  <g clip-path="url(#liveTagClip_{mode})">
    {slides}
  </g>
  <rect x="{badge_x}" y="6" width="{badge_w}" height="22" rx="11" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>
  <circle class="pdot" cx="{badge_x + 11.5}" cy="17" r="2.6" fill="{t["cinnabar"]}"/>
  <text x="{badge_x + 20}" y="20.5" class="mono" font-size="9.8" fill="{t["gold"]}">{escape(badge_raw)}</text>
</svg>
'''


PREVIEW_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>r-y-ren · 往生堂观星阁 Dynamic Observatory</title>
<style>
  body { margin: 0; padding: 30px 24px; background: radial-gradient(120% 90% at 100% 0%, #2a1522 0%, #120d17 55%, #0c0912 100%); color: #f3ead8; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif; min-height: 100vh; box-sizing: border-box; transition: background 0.25s ease, color 0.25s ease; }
  body.light { background: #fbf7ef; color: #24171a; }
  .wrap { max-width: 900px; margin: 0 auto; }
  .head { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; }
  .seal { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 5px; background: #9e2a23; border: 1px solid #e6c98f; color: #faf2e4; font-family: Georgia, "Noto Serif SC", serif; font-weight: 700; font-size: 13px; }
  .title { font-family: Georgia, "Noto Serif SC", serif; font-size: 17px; letter-spacing: 0.08em; }
  .bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between; margin-bottom: 16px; }
  button { background: #221625; color: #f3ead8; border: 1px solid #51383c; border-radius: 8px; padding: 6px 12px; cursor: pointer; font-size: 12.5px; transition: all 0.2s ease; }
  body.light button { background: #f3e8d7; color: #24171a; border-color: #dcc5a4; }
  button.active { border-color: #e6c98f; color: #e6c98f; box-shadow: 0 0 12px rgba(216,74,62,0.22); }
  body.light button.active { border-color: #c43b31; color: #c43b31; }
  img { width: 100%; display: block; border-radius: 12px; }
  pre { background: #15101d; border: 1px solid rgba(230,201,143,0.34); border-radius: 10px; padding: 14px; font-size: 12px; overflow-x: auto; color: #c2b3a3; }
  body.light pre { background: #f7f0e4; border-color: #d4bf9d; color: #5f4c48; }
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <span class="seal">观</span>
    <span class="title">往生堂观星阁 · r-y-ren Live Observatory</span>
  </div>
  <div class="bar">
    <div>
      <button onclick="setPhase('auto')" id="p-auto" class="active">Auto (Live CST)</button>
      <button onclick="setPhase('dawn')" id="p-dawn">Dawn · 晨曦</button>
      <button onclick="setPhase('day')" id="p-day">Day · 白昼</button>
      <button onclick="setPhase('dusk')" id="p-dusk">Dusk · 绯霞</button>
      <button onclick="setPhase('night')" id="p-night">Night · 星河</button>
    </div>
    <div>
      <button onclick="setTheme('dark')" id="t-dark" class="active">Dark · 黑曜朱金</button>
      <button onclick="setTheme('light')" id="t-light">Light · 宣纸朱墨</button>
    </div>
  </div>
  <img id="banner" src="/banner.webp" alt="live banner" style="margin-bottom:14px" />
  <img id="tagline" src="/tagline.svg?theme=dark" alt="live tagline" style="margin-bottom:16px;border-radius:0" />
  <pre id="status">Loading /status.json ...</pre>
</div>
<script>
  let curPhase = 'auto', curTheme = 'dark';
  function refresh() {
    const q = Date.now();
    document.getElementById('banner').src = `/banner.webp?phase=${curPhase}&_=${q}`;
    document.getElementById('tagline').src = `/tagline.svg?theme=${curTheme}&phase=${curPhase}&_=${q}`;
    fetch(`/status.json?phase=${curPhase}`).then(r => r.json()).then(d => {
      document.getElementById('status').textContent = JSON.stringify(d, null, 2);
    });
  }
  function setPhase(p) {
    curPhase = p;
    ['auto','dawn','day','dusk','night'].forEach(k => document.getElementById('p-'+k).classList.toggle('active', k===p));
    refresh();
  }
  function setTheme(t) {
    curTheme = t;
    document.body.classList.toggle('light', t === 'light');
    ['dark','light'].forEach(k => document.getElementById('t-'+k).classList.toggle('active', k===t));
    refresh();
  }
  refresh();
</script>
</body>
</html>
"""


class ObservatoryHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        log.info("%s - %s", self.address_string(), fmt % args)

    def _send_bytes(self, body: bytes, content_type: str, etag: str | None = None, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0, s-maxage=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("X-Content-Type-Options", "nosniff")
        if etag:
            self.send_header("ETag", f'"{etag}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        raw_phase = (qs.get("phase") or ["auto"])[0].lower()
        override = raw_phase if raw_phase in PHASES else None
        raw_theme = (qs.get("theme") or ["dark"])[0].lower()
        theme = raw_theme if raw_theme in THEMES else "dark"

        now_cst = dt.datetime.now(CST)
        weather = WEATHER.get()
        phase = resolve_phase(now_cst, weather, override)

        if path in ("/healthz", "/health"):
            body = json.dumps({"ok": True, "phase": phase}).encode("utf-8")
            self._send_bytes(body, "application/json; charset=utf-8")
            return

        if path == "/status.json":
            payload = {
                "status": "ok",
                "city": CITY_EN,
                "time_cst": now_cst.strftime("%Y-%m-%d %H:%M:%S CST"),
                "phase": phase,
                "phase_zh": PHASES[phase]["title_zh"],
                "weather": weather,
            }
            self._send_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            return

        if path in ("/banner.webp", "/banner"):
            data = BANNER_CACHE[phase]
            etag = f"{phase}-{now_cst.strftime('%Y%m%d%H%M')}"
            self._send_bytes(data, "image/webp", etag=etag)
            return

        if path in ("/tagline.svg", "/tagline"):
            svg = render_live_tagline_svg(phase, theme, now_cst, weather).encode("utf-8")
            etag = hashlib.sha256(svg).hexdigest()[:16]
            self._send_bytes(svg, "image/svg+xml; charset=utf-8", etag=etag)
            return

        if path in ("/", "/preview"):
            self._send_bytes(PREVIEW_HTML.encode("utf-8"), "text/html; charset=utf-8")
            return

        self._send_bytes(b'{"error":"not_found"}', "application/json; charset=utf-8", status=HTTPStatus.NOT_FOUND)


def main() -> None:
    load_banners()
    server = ThreadingHTTPServer((HOST, PORT), ObservatoryHandler)
    server.daemon_threads = True
    log.info("Observatory dynamic server listening on http://%s:%d", HOST, PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down Observatory server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
