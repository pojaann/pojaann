#!/usr/bin/env python3
"""Fetch real GitHub contribution data for @pojaann and regenerate pixel-art SVGs.

Uses only Python stdlib (zero pip dependencies).
Environment variables:
  GITHUB_TOKEN     Token for GitHub GraphQL API (provided automatically in GitHub Actions)
  GITHUB_USERNAME  GitHub login to fetch (defaults to "pojaann")

Flags:
  --sample         Generate SVGs using sample data (matches 17 active / 3 longest / 1 current)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            weekday
          }
        }
      }
    }
  }
}
"""

# ---------------------------------------------------------------------------
# 5x7 Pixel Bitmap Font (100% cross-platform, crisp on GitHub camo proxy)
# ---------------------------------------------------------------------------
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", "..#..", "..#.."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    "&": [".##..", "#..#.", ".##..", ".#.#.", "#...#", "#..#.", ".##.#"],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}


def pixel_text_width(text: str, scale: int = 3, gap: int = 1) -> int:
    return len(text) * (5 + gap) * scale - gap * scale if text else 0


def render_pixel_text(
    text: str,
    x: int,
    y: int,
    scale: int = 3,
    fill: str = "#F4F4F4",
    shadow: str | None = None,
    gap: int = 1,
    align: str = "left",
) -> str:
    text = text.upper()
    w = pixel_text_width(text, scale=scale, gap=gap)
    if align == "center":
        x -= w // 2
    elif align == "right":
        x -= w

    rects: list[str] = []
    if shadow:
        cx = x + scale
        sy = y + scale
        for ch in text:
            for r_idx, row in enumerate(FONT.get(ch, FONT[" "])):
                for c_idx, cell in enumerate(row):
                    if cell == "#":
                        rects.append(
                            f'<rect x="{cx + c_idx * scale}" y="{sy + r_idx * scale}" '
                            f'width="{scale}" height="{scale}" fill="{shadow}"/>'
                        )
            cx += (5 + gap) * scale

    cx = x
    for ch in text:
        for r_idx, row in enumerate(FONT.get(ch, FONT[" "])):
            for c_idx, cell in enumerate(row):
                if cell == "#":
                    rects.append(
                        f'<rect x="{cx + c_idx * scale}" y="{y + r_idx * scale}" '
                        f'width="{scale}" height="{scale}" fill="{fill}"/>'
                    )
        cx += (5 + gap) * scale

    return "\n    ".join(rects)


def render_sprite(grid: list[str], palette: dict[str, str], ox: int, oy: int, px: int = 4) -> str:
    rects: list[str] = []
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            color = palette.get(ch)
            if color:
                rects.append(
                    f'<rect x="{ox + c * px}" y="{oy + r * px}" '
                    f'width="{px}" height="{px}" fill="{color}"/>'
                )
    return "\n    ".join(rects)


# ---------------------------------------------------------------------------
# Sprite Matrices
# ---------------------------------------------------------------------------
ICON_PAL = {
    "k": "#0D0E17",
    "y": "#FFF3B0",
    "o": "#FF9800",
    "r": "#EF5350",
    "R": "#B13E53",
    "g": "#FFCD75",
    "G": "#D49B35",
    "e": "#38B764",
    "E": "#73EFF7",
    "s": "#94B0C2",
    "l": "#F4F4F4",
}
FLAME_ICON = [
    "....o....",
    "...oyo...",
    "..oryro..",
    ".oroyoro.",
    ".oryyyro.",
    ".oroyyro.",
    "..rrRrr..",
    "...kkk...",
]
CROWN_ICON = [
    ".g..g..g.",
    ".gk.g.kg.",
    "ggg.g.ggg",
    "ggggggggg",
    "gGrGgGrGg",
    "ggggggggg",
    "GGGGGGGGG",
    "kkkkkkkkk",
]
SHIELD_ICON = [
    ".kkkkkkk.",
    "kllsssddk",
    "klseeesdk",
    "klseEesdk",
    "ksseeessk",
    ".ksseesk.",
    "..kssdk..",
    "...kkk...",
]

DRAGON_PAL = {
    "k": "#0D0E17",
    "D": "#5E111B",
    "d": "#8E1B28",
    "r": "#C62828",
    "R": "#EF5350",
    "h": "#FF8A65",
    "b": "#FFCD75",
    "B": "#D49B35",
    "w": "#F4F4F4",
    "e": "#FFF3B0",
}
DRAGON_FRAME_UP = [
    "........kk............................",
    ".......khhk..kk.......................",
    "......khRhk.khhk......................",
    ".....khRRDDkkRRk..............kk..kk..",
    ".....kDRRDDDRRdk.............kwwkkwk..",
    "......kDRRDRRRdk............kwwkRdk...",
    ".......kDRRRRRdk...........kRhRRRddk..",
    "........kDRRRrdk..........kRRkeRRRRdk.",
    ".........kdRrrdk..kk.kk..kRRRRRRRRRRk.",
    ".........kdrrrdkkkrRkrrkkRRRRdddrrddk.",
    ".kk.......kddrrrrrrrrRRRRRRbbk..kwwkk.",
    "kRwk.......kddrrrrrrrrRRRrrbbk...kkk..",
    ".kdk..kkk..kdddrrrrrrRRRRrrbbk........",
    "..kdkkrrrkkkdddrrrrrrRRRRrbbbdk.......",
    "...kddrrrrrddddrrrrrrrrrbbBddk........",
    "....kkkdddrrrrrrdddddrrbbbdkk.........",
    ".......kkkddrrddk..kkddbbdk...........",
    "..........kddk......kddkdk............",
    ".........kdwk......kdwkdwk............",
    ".........kkkk......kkkkkkk............",
]
DRAGON_FRAME_DOWN = [
    "......................................",
    "..............................kk..kk..",
    ".............................kwwkkwk..",
    "............................kwwkRdk...",
    "...........................kRhRRRddk..",
    "..........................kRRkeRRRRdk.",
    ".........kk..kk..kk..kk..kRRRRRRRRRRk.",
    "........krrkkrrkkrrkkrrkkRRRRdddrrddk.",
    ".kk....kdddrrrrrrrrRRRRRRRRbbk..kwwkk.",
    "kRwk...kddrrrRRRRRRRRRRRrrrbbk...kkk..",
    ".kdk..kddrrrRRRRRRRRRRrrrbbdk.........",
    "..kdkkdddrrRRRRRRDRRRrrrrbbdk.........",
    "...kddrrrrrRRRhRDRRDRrrrbbbdk.........",
    "....kkkdddrrRhhDRRDRRrrbbbdkk.........",
    ".......kDRRRhhDDRRDDRddbbdk...........",
    "......kDRRRRRDDDRkDDRddkdk............",
    ".....kDRRRDDDRRk...kkddkdk............",
    ".....kDRDDk..kk....kdwkdwk............",
    "......kkkk.........kkkkkkk............",
    "......................................",
]
FIRE_PAL = {"y": "#FFF3B0", "o": "#FF9800", "r": "#EF5350", "d": "#C62828"}
FIRE_PLUME = [
    "..........r...d..",
    "......r..ooyor...",
    "...rooyoyyyyoor..",
    "yoyyyyyyyyyyooord",
    "oyyyyyyyyyyooord.",
    "...rooyoyyyyoor..",
    "......r..ooyor...",
    "..........r...d..",
]


def pixel_panel(x: int, y: int, w: int, h: int, bg: str = "#262B44", outer: str = "#94B0C2", inner: str = "#0D0E17", accent: str = "#5B658D") -> str:
    return f"""
    <rect x="{x + 4}" y="{y + 4}" width="{w}" height="{h}" fill="#0D0E17" opacity="0.55"/>
    <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{inner}"/>
    <rect x="{x + 3}" y="{y + 3}" width="{w - 6}" height="{h - 6}" fill="{outer}"/>
    <rect x="{x + 6}" y="{y + 6}" width="{w - 12}" height="{h - 12}" fill="{inner}"/>
    <rect x="{x + 9}" y="{y + 9}" width="{w - 18}" height="{h - 18}" fill="{bg}"/>
    <rect x="{x + 9}" y="{y + 9}" width="{w - 18}" height="3" fill="{accent}" opacity="0.45"/>
    """


# ---------------------------------------------------------------------------
# GitHub GraphQL Fetch & Streak Calculation
# ---------------------------------------------------------------------------
def fetch_contributions(username: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "pojaann-pixel-dragon-readme",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {detail}") from exc

    if body.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")

    user = (body.get("data") or {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user '{username}' not found.")

    return user["contributionsCollection"]["contributionCalendar"]


def sample_calendar() -> dict:
    """Offline sample calendar matching 17 active days, 3-day longest, 1-day current."""
    today = dt.date.today()
    start = today - dt.timedelta(days=363)
    # Build 52 full weeks anchored on Sunday
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)

    active_offsets = {
        23: 1, 47: 2, 71: 1, 101: 2, 130: 1, 154: 3, 184: 1, 208: 2,
        227: 2, 246: 1, 270: 2, 293: 1, 303: 2,
        323: 2, 324: 4, 325: 7,  # 3-day longest streak
        (today - start).days: 6,  # 1-day current streak
    }

    weeks = []
    cur = start
    total = 0
    while cur <= today:
        days = []
        for _ in range(7):
            if cur > today:
                break
            offset = (cur - start).days
            count = active_offsets.get(offset, 0)
            total += count
            days.append({
                "date": cur.isoformat(),
                "contributionCount": count,
                "weekday": (cur.weekday() + 1) % 7,  # 0=Sun..6=Sat
            })
            cur += dt.timedelta(days=1)
        weeks.append({"contributionDays": days})

    return {"totalContributions": total, "weeks": weeks}


def compute_stats(calendar: dict) -> tuple[int, int, int, int, dict[tuple[int, int], int]]:
    """Return (current_streak, longest_streak, active_days, total_contributions, grid_levels)."""
    all_days = []
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            all_days.append(day)

    all_days.sort(key=lambda d: d["date"])
    active_days = sum(1 for d in all_days if d["contributionCount"] > 0)
    total = int(calendar.get("totalContributions", sum(d["contributionCount"] for d in all_days)))

    # Longest streak across the year
    longest = 0
    run = 0
    for d in all_days:
        if d["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    # Current streak ending today (or yesterday if no commit yet today)
    current = 0
    if all_days:
        idx = len(all_days) - 1
        if all_days[idx]["contributionCount"] == 0 and idx > 0 and all_days[idx - 1]["contributionCount"] > 0:
            idx -= 1
        while idx >= 0 and all_days[idx]["contributionCount"] > 0:
            current += 1
            idx -= 1

    # Map last 52 weeks onto 52x7 pixel board with adaptive thresholds
    weeks_52 = calendar["weeks"][-52:]
    nonzero_counts = [
        d["contributionCount"]
        for w in weeks_52
        for d in w["contributionDays"]
        if d["contributionCount"] > 0
    ]
    max_count = max(nonzero_counts) if nonzero_counts else 1

    def to_level(count: int) -> int:
        if count <= 0:
            return 0
        if max_count <= 4:
            return min(count, 4)
        ratio = count / max_count
        if ratio <= 0.25:
            return 1
        if ratio <= 0.50:
            return 2
        if ratio <= 0.78:
            return 3
        return 4

    col_offset = max(0, 52 - len(weeks_52))
    grid_levels: dict[tuple[int, int], int] = {}
    for w_idx, week in enumerate(weeks_52):
        col = col_offset + w_idx
        for day in week["contributionDays"]:
            row = int(day["weekday"])
            grid_levels[(col, row)] = to_level(int(day["contributionCount"]))

    return current, longest, active_days, total, grid_levels


def day_label(n: int) -> str:
    return f"{n} DAY" if n == 1 else f"{n} DAYS"


# ---------------------------------------------------------------------------
# SVG Builders
# ---------------------------------------------------------------------------
def build_streak_svg(current: int, longest: int, active: int) -> str:
    header = render_pixel_text("LEARNING STREAK", 480, 14, scale=3, fill="#FFCD75", shadow="#0D0E17", gap=1, align="center")
    slots = [
        (36, 48, 280, 82, FLAME_ICON, "CURRENT", day_label(current), "#EF5350"),
        (340, 48, 280, 82, CROWN_ICON, "LONGEST", day_label(longest), "#FFCD75"),
        (644, 48, 280, 82, SHIELD_ICON, "ACTIVE", day_label(active), "#38B764"),
    ]
    panels = []
    for sx, sy, sw, sh, icon, label, val, accent in slots:
        # Shrink scale slightly if number has 4+ digits (e.g. "1000 DAYS") so it never overflows
        val_scale = 2 if pixel_text_width(val, scale=3, gap=1) > 184 else 3
        val_y = sy + 48 if val_scale == 2 else sy + 44
        panels.append(pixel_panel(sx, sy, sw, sh, bg="#262B44", outer="#94B0C2", inner="#0D0E17", accent=accent))
        panels.append(f'<rect x="{sx + 18}" y="{sy + 18}" width="48" height="48" fill="#1A1C2C"/>')
        panels.append(f'<rect x="{sx + 18}" y="{sy + 18}" width="48" height="3" fill="{accent}"/>')
        panels.append(render_sprite(icon, ICON_PAL, sx + 24, sy + 24, px=4))
        panels.append(render_pixel_text(label, sx + 82, sy + 22, scale=2, fill="#94B0C2", shadow="#0D0E17", gap=1))
        panels.append(render_pixel_text(val, sx + 82, val_y, scale=val_scale, fill=accent, shadow="#0D0E17", gap=1))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="148" viewBox="0 0 960 148" shape-rendering="crispEdges" role="img" aria-label="Learning Streak - Current {day_label(current)}, Longest {day_label(longest)}, Active {day_label(active)}">
  <defs>
    <clipPath id="stClip"><rect x="0" y="0" width="960" height="148" rx="6"/></clipPath>
  </defs>
  <g clip-path="url(#stClip)">
    <rect width="960" height="148" fill="#1A1C2C"/>
    <rect x="36" y="24" width="268" height="4" fill="#333C57"/>
    <rect x="656" y="24" width="268" height="4" fill="#333C57"/>
    {header}
    {"".join(panels)}
    <rect x="0" y="0" width="960" height="3" fill="#5B658D"/>
    <rect x="0" y="145" width="960" height="3" fill="#0D0E17"/>
    <rect x="0" y="0" width="3" height="148" fill="#5B658D"/>
    <rect x="957" y="0" width="3" height="148" fill="#0D0E17"/>
  </g>
</svg>
"""


def build_contribution_dragon_svg(username: str, active: int, total: int, grid_levels: dict[tuple[int, int], int]) -> str:
    cols, rows = 52, 7
    cell, gap = 13, 4
    grid_w = cols * (cell + gap) - gap
    grid_h = rows * (cell + gap) - gap
    gx = (960 - grid_w) // 2
    gy = 92

    level_colors = {
        0: "#242A44",
        1: "#1D5E46",
        2: "#2C8E59",
        3: "#38B764",
        4: "#FFCD75",
    }

    empty_tiles = []
    revealed_tiles = []
    for c in range(cols):
        for r in range(rows):
            tx = gx + c * (cell + gap)
            ty = gy + r * (cell + gap)
            empty_tiles.append(f'<rect x="{tx}" y="{ty}" width="{cell}" height="{cell}" fill="#1D2238"/>')
            lvl = grid_levels.get((c, r), 0)
            col = level_colors[lvl]
            revealed_tiles.append(f'<rect x="{tx}" y="{ty}" width="{cell}" height="{cell}" fill="{col}"/>')
            if lvl > 0:
                revealed_tiles.append(f'<rect x="{tx}" y="{ty}" width="{cell}" height="3" fill="#F4F4F4" opacity="0.28"/>')

    dragon_up_svg = render_sprite(DRAGON_FRAME_UP, DRAGON_PAL, 0, 0, px=5)
    dragon_down_svg = render_sprite(DRAGON_FRAME_DOWN, DRAGON_PAL, 0, 0, px=5)
    fire_svg = render_sprite(FIRE_PLUME, FIRE_PAL, 186, 30, px=5)

    title = render_pixel_text("CONTRIBUTION GRAPH", 40, 26, scale=3, fill="#FFCD75", shadow="#0D0E17", gap=1)
    subtitle_text = f"{total} CONTRIBUTIONS" if total > 0 else f"{active} ACTIVE DAYS"
    subtitle = render_pixel_text(subtitle_text, 920, 30, scale=2, fill="#38B764", shadow="#0D0E17", gap=1, align="right")

    legend = [render_pixel_text("LESS", 756, 229, scale=2, fill="#94B0C2", gap=1, align="right")]
    for i, lc in enumerate(["#242A44", "#1D5E46", "#2C8E59", "#38B764", "#FFCD75"]):
        legend.append(f'<rect x="{766 + i * 18}" y="229" width="12" height="12" fill="{lc}"/>')
    legend.append(render_pixel_text("MORE", 864, 229, scale=2, fill="#94B0C2", gap=1))

    hint = render_pixel_text(f"LIVE: {username.upper()}", 40, 229, scale=2, fill="#EF5350", gap=1)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="268" viewBox="0 0 960 268" shape-rendering="crispEdges" role="img" aria-label="Live Contribution Graph for {username} ({total} contributions, {active} active days) revealed by a Red Medieval Pixel Dragon">
  <defs>
    <clipPath id="cgClip"><rect x="0" y="0" width="960" height="268" rx="6"/></clipPath>
    <clipPath id="revealClip">
      <rect id="revealRect" x="{gx}" y="{gy - 8}" width="{grid_w + 16}" height="{grid_h + 16}" class="revealMask"/>
    </clipPath>
    <style>
      @keyframes sweepReveal {{
        0%   {{ width: 0px; }}
        62%  {{ width: {grid_w + 16}px; }}
        88%  {{ width: {grid_w + 16}px; }}
        96%  {{ width: 0px; }}
        100% {{ width: 0px; }}
      }}
      @keyframes dragonFly {{
        0%   {{ transform: translate(-240px, 92px); }}
        15%  {{ transform: translate(80px, 80px); }}
        31%  {{ transform: translate(330px, 94px); }}
        46%  {{ transform: translate(580px, 78px); }}
        62%  {{ transform: translate(850px, 90px); }}
        76%  {{ transform: translate(1020px, 76px); }}
        100% {{ transform: translate(1020px, 76px); }}
      }}
      @keyframes flapUp {{
        0%, 49% {{ opacity: 1; }}
        50%, 100% {{ opacity: 0; }}
      }}
      @keyframes flapDown {{
        0%, 49% {{ opacity: 0; }}
        50%, 100% {{ opacity: 1; }}
      }}
      @keyframes firePulse {{
        0%, 100% {{ opacity: 1; transform: scaleX(1); }}
        50% {{ opacity: 0.78; transform: scaleX(0.88); }}
      }}
      @keyframes sparkFall {{
        0%   {{ opacity: 0; transform: translateY(0px); }}
        25%  {{ opacity: 1; }}
        100% {{ opacity: 0; transform: translateY(34px); }}
      }}
      .revealMask {{
        width: {int(grid_w * 0.86)}px;
        animation: sweepReveal 9.5s linear infinite;
      }}
      .dragonMover {{
        transform: translate(604px, 84px);
        animation: dragonFly 9.5s linear infinite;
      }}
      .wingUp {{ animation: flapUp 0.48s steps(1, end) infinite; }}
      .wingDown {{ opacity: 0; animation: flapDown 0.48s steps(1, end) infinite; }}
      .fireBreath {{
        transform-origin: 186px 48px;
        animation: firePulse 0.32s steps(2, end) infinite;
      }}
      .spark {{
        animation: sparkFall 0.85s steps(3, end) infinite;
      }}
      @media (prefers-reduced-motion: reduce) {{
        .revealMask {{ animation: none; width: {grid_w + 16}px; }}
        .dragonMover {{ animation: none; transform: translate(612px, 84px); }}
        .wingUp {{ animation: none; opacity: 1; }}
        .wingDown {{ animation: none; opacity: 0; }}
        .fireBreath, .spark {{ animation: none; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#cgClip)">
    <rect width="960" height="268" fill="#1A1C2C"/>
    <rect x="24" y="72" width="912" height="148" fill="#0D0E17"/>
    <rect x="27" y="75" width="906" height="142" fill="#444C6D"/>
    <rect x="30" y="78" width="900" height="136" fill="#0D0E17"/>
    <rect x="33" y="81" width="894" height="130" fill="#141726"/>

    {title}
    {subtitle}

    <g>{"".join(empty_tiles)}</g>
    <g clip-path="url(#revealClip)">
      {"".join(revealed_tiles)}
    </g>

    <g class="dragonMover">
      <g class="fireBreath">{fire_svg}</g>
      <g class="wingUp">{dragon_up_svg}</g>
      <g class="wingDown">{dragon_down_svg}</g>
      <rect x="218" y="64" width="5" height="5" fill="#FFF3B0" class="spark"/>
      <rect x="244" y="54" width="4" height="4" fill="#FF9800" class="spark" style="animation-delay:0.25s"/>
      <rect x="200" y="68" width="5" height="5" fill="#EF5350" class="spark" style="animation-delay:0.5s"/>
    </g>

    {hint}
    {"".join(legend)}

    <rect x="0" y="0" width="960" height="3" fill="#5B658D"/>
    <rect x="0" y="265" width="960" height="3" fill="#0D0E17"/>
    <rect x="0" y="0" width="3" height="268" fill="#5B658D"/>
    <rect x="957" y="0" width="3" height="268" fill="#0D0E17"/>
  </g>
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Update pixel-art GitHub README SVGs.")
    parser.add_argument("--sample", action="store_true", help="Use offline sample calendar for local testing.")
    args = parser.parse_args()

    username = os.environ.get("GITHUB_USERNAME", "pojaann").strip() or "pojaann"
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    if args.sample:
        calendar = sample_calendar()
        print("Using offline sample calendar...")
    else:
        if not token:
            print("ERROR: GITHUB_TOKEN is required (or pass --sample for local testing).", file=sys.stderr)
            return 1
        print(f"Fetching live contributions for @{username}...")
        calendar = fetch_contributions(username, token)

    current, longest, active, total, grid_levels = compute_stats(calendar)
    print(f"Stats -> current={current}d, longest={longest}d, active={active}d, total={total}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "streak.svg").write_text(build_streak_svg(current, longest, active), encoding="utf-8")
    (OUT_DIR / "contribution-dragon.svg").write_text(
        build_contribution_dragon_svg(username, active, total, grid_levels), encoding="utf-8"
    )
    print(f"Updated {OUT_DIR / 'streak.svg'} and {OUT_DIR / 'contribution-dragon.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
