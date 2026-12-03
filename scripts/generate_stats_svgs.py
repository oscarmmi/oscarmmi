#!/usr/bin/env python3
"""
Fetches Oscar's real GitHub profile, repository languages, and contribution stats,
and generates self-hosted, never-broken GitHub Stats & Top Languages SVGs
(dark & light themes) for the profile README.
"""

import json
import os
import re
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "oscarmmi"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

LANG_COLORS = {
    "PHP": "#4F5D95",
    "Vue": "#41b883",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "CSS": "#663399",
    "HTML": "#e34c26",
    "Blade": "#f7523f",
    "SCSS": "#c6538c",
    "Shell": "#89e051",
    "Java": "#b07219",
    "C#": "#178600",
    "SQL": "#e38c00",
    "Other": "#8b949e",
}

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "title": "#58a6ff",
        "label": "#c9d1d9",
        "value": "#f0f6fc",
        "muted": "#8b949e",
        "accent": "#39d353",
        "ring_bg": "#21262d",
        "ring_fg": "#39d353",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "title": "#0969da",
        "label": "#24292f",
        "value": "#1f2328",
        "muted": "#57606a",
        "accent": "#1a7f37",
        "ring_bg": "#eaeef2",
        "ring_fg": "#1a7f37",
    },
}


def api_get(url: str):
    headers = {"User-Agent": "oscarmmi-profile-generator"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_contribution_metrics(username: str):
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    pairs = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    entries = sorted(
        [(datetime.strptime(d, "%Y-%m-%d").date(), int(lvl)) for d, lvl in pairs],
        key=lambda x: x[0],
    )
    active_days = sum(1 for _, lvl in entries if lvl > 0)
    longest_streak = 0
    cur = 0
    for _, lvl in entries:
        if lvl > 0:
            cur += 1
            if cur > longest_streak:
                longest_streak = cur
        else:
            cur = 0

    # Also grab total contributions text if present
    m = re.search(r'([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year', html, re.IGNORECASE)
    total_contribs = m.group(1) if m else str(active_days)
    return active_days, longest_streak, total_contribs


def fetch_data(username: str):
    user = api_get(f"https://api.github.com/users/{username}")
    # Fetch up to 200 public repos (2 pages of 100)
    repos = []
    for page in (1, 2):
        batch = api_get(f"https://api.github.com/users/{username}/repos?per_page=100&page={page}&sort=pushed")
        if not batch:
            break
        repos.extend(batch)

    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    lang_counts = Counter()
    for r in repos:
        if r.get("fork"):
            continue
        lang = r.get("language")
        if lang:
            lang_counts[lang] += 1

    active_days, longest_streak, total_contribs = fetch_contribution_metrics(username)

    return {
        "public_repos": user.get("public_repos", len(repos)),
        "followers": user.get("followers", 0),
        "stars": stars,
        "forks": forks,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "total_contribs": total_contribs,
        "langs": lang_counts.most_common(6),
    }


def render_stats_svg(t: dict, data: dict) -> str:
    w, h = 440, 175
    rows = [
        ("Contributions (Last Year)", str(data["total_contribs"])),
        ("Public Repositories", str(data["public_repos"])),
        ("Active Coding Days", f'{data["active_days"]} days'),
        ("Longest Streak (12m)", f'{data["longest_streak"]} days'),
        ("GitHub Followers", str(data["followers"])),
    ]

    rows_svg = []
    for i, (label, val) in enumerate(rows):
        y = 60 + i * 23
        rows_svg.append(
            f'  <text x="24" y="{y}" class="lbl">{escape(label)}</text>\n'
            f'  <text x="280" y="{y}" text-anchor="end" class="val">{escape(val)}</text>'
        )

    # Decorative progress ring on the right
    cx, cy, r = 362, 98, 42
    circ = 2 * 3.14159 * r
    dash = circ * 0.84

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="GitHub Stats for @{USERNAME}">
  <style><![CDATA[
    .title {{ font: 700 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["title"]}; }}
    .lbl   {{ font: 500 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["label"]}; }}
    .val   {{ font: 700 12.5px 'Cascadia Code', Consolas, monospace; fill: {t["value"]}; }}
    .rank  {{ font: 800 22px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["value"]}; }}
    .sub   {{ font: 600 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; letter-spacing: 0.8px; }}
  ]]></style>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="8" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1.5"/>
  <text x="24" y="32" class="title">Oscar Muñoz's GitHub Stats</text>
{chr(10).join(rows_svg)}
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["ring_bg"]}" stroke-width="6"/>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["ring_fg"]}" stroke-width="6"
          stroke-dasharray="{dash:.1f} {circ:.1f}" stroke-linecap="round"
          transform="rotate(-90 {cx} {cy})"/>
  <text x="{cx}" y="{cy + 5}" text-anchor="middle" class="rank">9+y</text>
  <text x="{cx}" y="{cy + 20}" text-anchor="middle" class="sub">SENIOR</text>
</svg>
'''


def render_langs_svg(t: dict, data: dict) -> str:
    w, h = 440, 175
    langs = data["langs"]
    total = sum(cnt for _, cnt in langs) or 1

    # Stacked horizontal bar
    bar_x, bar_y, bar_w, bar_h = 24, 48, w - 48, 10
    segs = []
    cur_x = bar_x
    for idx, (lang, cnt) in enumerate(langs):
        seg_w = (cnt / total) * bar_w
        if idx == len(langs) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        col = LANG_COLORS.get(lang, LANG_COLORS["Other"])
        segs.append(f'    <rect x="{cur_x:.2f}" y="{bar_y}" width="{max(0, seg_w):.2f}" height="{bar_h}" fill="{col}"/>')
        cur_x += seg_w

    # 2-column legend
    legend_svg = []
    for idx, (lang, cnt) in enumerate(langs):
        pct = (cnt / total) * 100.0
        col = LANG_COLORS.get(lang, LANG_COLORS["Other"])
        col_i = idx % 2
        row_i = idx // 2
        lx = 24 + col_i * 204
        ly = 86 + row_i * 28
        legend_svg.append(
            f'  <circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{col}"/>\n'
            f'  <text x="{lx + 16}" y="{ly}" class="lbl">{escape(lang)}</text>\n'
            f'  <text x="{lx + 180}" y="{ly}" text-anchor="end" class="val">{pct:.1f}%</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Most Used Languages for @{USERNAME}">
  <defs>
    <clipPath id="bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/>
    </clipPath>
  </defs>
  <style><![CDATA[
    .title {{ font: 700 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["title"]}; }}
    .lbl   {{ font: 500 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["label"]}; }}
    .val   {{ font: 700 12px 'Cascadia Code', Consolas, monospace; fill: {t["muted"]}; }}
  ]]></style>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="8" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1.5"/>
  <text x="24" y="32" class="title">Most Used Languages</text>
  <g clip-path="url(#bar-clip)">
{chr(10).join(segs)}
  </g>
{chr(10).join(legend_svg)}
</svg>
'''


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = fetch_data(USERNAME)
    print("Fetched GitHub stats:", data)
    for name, theme in THEMES.items():
        stats_path = OUT_DIR / f"stats-{name}.svg"
        langs_path = OUT_DIR / f"langs-{name}.svg"
        stats_path.write_text(render_stats_svg(theme, data), encoding="utf-8")
        langs_path.write_text(render_langs_svg(theme, data), encoding="utf-8")
        print(f"Generated {stats_path.name} and {langs_path.name}")


if __name__ == "__main__":
    main()
