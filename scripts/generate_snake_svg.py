#!/usr/bin/env python3
"""
Fetches Oscar's real GitHub contribution calendar and generates classic
Nokia 3310-style animated Snake SVGs (dark & light themes):
- Crisp discrete cell-by-cell movement (CSS steps(1, end))
- Classic Nokia segmented pixel-block snake that GROWS as it eats commits
- Authentic Nokia LCD header with live ticking SCORE counter
- Pure SVG + CSS @keyframes (zero JS, 100% GitHub-compatible)
"""

import re
import urllib.request
from datetime import datetime
from pathlib import Path

USERNAME = "oscarmmi"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

THEMES = {
    "dark": {
        "frame_bg": "#0d1117",
        "frame_border": "#238636",
        "lcd_bg": "#0b140e",
        "lcd_border": "#1f3d28",
        "header_line": "#1f3d28",
        "text": "#39d353",
        "text_muted": "#2ea043",
        "levels": ["#132219", "#174728", "#1f6f3b", "#2ea043", "#39d353"],
        "snake_head": "#7ee787",
        "snake_body": "#39d353",
        "snake_inner": "#0b140e",
        "snake_eye": "#0b140e",
    },
    "light": {
        # Authentic Nokia 3310 LCD palette!
        "frame_bg": "#9bbc0f",
        "frame_border": "#0f380f",
        "lcd_bg": "#9bbc0f",
        "lcd_border": "#0f380f",
        "header_line": "#0f380f",
        "text": "#0f380f",
        "text_muted": "#306230",
        "levels": ["#8bac0f", "#6b8e23", "#4a7023", "#306230", "#0f380f"],
        "snake_head": "#0f380f",
        "snake_body": "#0f380f",
        "snake_inner": "#9bbc0f",
        "snake_eye": "#9bbc0f",
    },
}


def fetch_contributions(username: str):
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    pairs = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    if not pairs:
        raise RuntimeError("Could not parse contribution cells from GitHub")

    entries = sorted(
        [(datetime.strptime(d, "%Y-%m-%d").date(), int(lvl)) for d, lvl in pairs],
        key=lambda x: x[0],
    )

    first_date = entries[0][0]
    start_row = (first_date.weekday() + 1) % 7

    grid = {}
    max_col = 0
    for idx, (dt, lvl) in enumerate(entries):
        offset = idx + start_row
        col = offset // 7
        row = offset % 7
        grid[(col, row)] = lvl
        if col > max_col:
            max_col = col

    cols = max_col + 1
    rows = 7
    matrix = [[grid.get((c, r), 0) for c in range(cols)] for r in range(rows)]
    return matrix, cols, rows


def build_snake_path(matrix, cols: int, rows: int):
    """Build a crisp Manhattan grid path eating all active contribution cells."""
    targets = [(c, r) for c in range(cols) for r in range(rows) if matrix[r][c] > 0]
    if not targets:
        return [(c, r) for c in range(cols) for r in (range(rows) if c % 2 == 0 else range(rows - 1, -1, -1))]

    # Start at far left edge on the row of the first target so it enters naturally
    first_target = min(targets, key=lambda p: (p[0], p[1]))
    cur = (0, first_target[1])
    remaining = set(targets)
    remaining.discard(cur)
    path = [cur]

    while remaining:
        nxt = min(
            remaining,
            key=lambda p: (abs(p[0] - cur[0]) * 1.2 + abs(p[1] - cur[1]), p[0], p[1]),
        )
        cx, cy = cur
        tx, ty = nxt
        while cx != tx:
            cx += 1 if tx > cx else -1
            path.append((cx, cy))
            remaining.discard((cx, cy))
        while cy != ty:
            cy += 1 if ty > cy else -1
            path.append((cx, cy))
            remaining.discard((cx, cy))
        cur = (cx, cy)

    return path


def render_nokia_snake_svg(theme_name: str, t: dict, matrix, cols: int, rows: int, path) -> str:
    cell = 13
    gap = 3
    step = cell + gap
    pad_x = 18
    header_h = 30
    pad_top = header_h + 12
    pad_bottom = 14
    width = pad_x * 2 + cols * step - gap
    height = pad_top + rows * step - gap + pad_bottom

    total_steps = len(path)
    # Snappy classic Nokia tick rate (~0.105s per cell)
    duration = max(14.0, min(26.0, total_steps * 0.105))

    # Track when each active cell gets eaten and cumulative score at each step
    eaten_at = {}
    score_at_step = []
    score = 0
    for i, pos in enumerate(path):
        c, r = pos
        if matrix[r][c] > 0 and pos not in eaten_at:
            eaten_at[pos] = i
            score += 10
        score_at_step.append(score)

    # Snake grows from 4 segments up to 12 segments as it eats!
    init_len = 4
    max_len = 12
    # Determine the step at which each extra tail segment activates
    eat_steps = sorted(eaten_at.values())
    seg_unlock_step = [0] * init_len
    for extra in range(max_len - init_len):
        # Unlock one new segment every ~6 eaten commits
        idx = min(len(eat_steps) - 1, (extra + 1) * 5) if eat_steps else 0
        seg_unlock_step.append(eat_steps[idx] if eat_steps else 0)

    # Build discrete step-by-step CSS keyframes for each snake segment
    seg_styles = []
    for s in range(max_len):
        unlock = seg_unlock_step[s]
        kf_lines = []
        for i in range(total_steps):
            pct = (i / total_steps) * 100.0
            if i < unlock or i < s:
                # Hidden off-grid until unlocked
                kf_lines.append(f"      {pct:.2f}% {{ transform: translate(-40px, -40px); opacity: 0; }}")
            else:
                c, r = path[i - s]
                x = pad_x + c * step
                y = pad_top + r * step
                kf_lines.append(f"      {pct:.2f}% {{ transform: translate({x}px, {y}px); opacity: 1; }}")
        kf_lines.append("      100% { transform: translate(-40px, -40px); opacity: 0; }")
        seg_styles.append(f"    @keyframes seg{s} {{\n" + "\n".join(kf_lines) + "\n    }")
        # steps(1, end) is the secret to authentic crisp Nokia grid movement!
        seg_styles.append(
            f"    .s{s} {{ animation: seg{s} {duration:.2f}s steps(1, end) infinite; }}"
        )

    # Build discrete eaten-cell CSS animations
    cell_css = []
    cell_rects = []
    for r in range(rows):
        for c in range(cols):
            x = pad_x + c * step
            y = pad_top + r * step
            lvl = matrix[r][c]
            base_fill = t["levels"][0]
            if lvl == 0:
                cell_rects.append(
                    f'    <rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="1" fill="{base_fill}"/>'
                )
            else:
                active_fill = t["levels"][lvl]
                eat_step = eaten_at.get((c, r))
                if eat_step is not None:
                    eat_pct = (eat_step / total_steps) * 100.0
                    cls = f"c-{c}-{r}"
                    cell_css.append(
                        f"    @keyframes k-{c}-{r} {{"
                        f" 0% {{ fill: {active_fill}; }}"
                        f" {eat_pct:.2f}% {{ fill: {base_fill}; }}"
                        f" 99% {{ fill: {base_fill}; }}"
                        f" 100% {{ fill: {active_fill}; }} }}"
                    )
                    cell_css.append(
                        f"    .{cls} {{ animation: k-{c}-{r} {duration:.2f}s steps(1, end) infinite; }}"
                    )
                    cell_rects.append(
                        f'    <rect class="{cls}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="1" fill="{active_fill}"/>'
                    )
                else:
                    cell_rects.append(
                        f'    <rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="1" fill="{active_fill}"/>'
                    )

    # Live ticking SCORE milestones (10 clean steps from 0000 to final score)
    max_score = score_at_step[-1] if score_at_step else 0
    score_milestones = []
    num_ticks = 10
    for k in range(num_ticks + 1):
        step_idx = min(total_steps - 1, int((k / num_ticks) * (total_steps - 1)))
        val = score_at_step[step_idx] if score_at_step else 0
        start_pct = (k / (num_ticks + 1)) * 100.0
        end_pct = ((k + 1) / (num_ticks + 1)) * 100.0
        score_milestones.append((k, val, start_pct, end_pct))

    score_css = []
    score_texts = []
    for k, val, sp, ep in score_milestones:
        if k == 0:
            score_css.append(
                f"    @keyframes sc{k} {{ 0% {{ opacity: 1; }} {ep:.2f}% {{ opacity: 0; }} 100% {{ opacity: 0; }} }}"
            )
        elif k == num_ticks:
            score_css.append(
                f"    @keyframes sc{k} {{ 0% {{ opacity: 0; }} {sp:.2f}% {{ opacity: 1; }} 100% {{ opacity: 1; }} }}"
            )
        else:
            score_css.append(
                f"    @keyframes sc{k} {{ 0% {{ opacity: 0; }} {sp:.2f}% {{ opacity: 1; }} {ep:.2f}% {{ opacity: 0; }} 100% {{ opacity: 0; }} }}"
            )
        score_css.append(
            f"    .sc{k} {{ animation: sc{k} {duration:.2f}s steps(1, end) infinite; opacity: 0; }}"
        )
        score_texts.append(
            f'    <text x="{width - pad_x}" y="22" text-anchor="end" class="hud sc{k}">{val:04d}</text>'
        )

    # Classic Nokia 3310 segmented pixel-art Snake segments
    snake_elements = []
    for s in range(max_len - 1, -1, -1):
        if s == 0:
            # Classic blocky Nokia head with 2 crisp pixel eyes
            snake_elements.append(
                f'    <g class="s0">\n'
                f'      <rect x="0" y="0" width="13" height="13" rx="1" fill="{t["snake_head"]}"/>\n'
                f'      <rect x="2" y="2" width="3" height="3" fill="{t["snake_eye"]}"/>\n'
                f'      <rect x="8" y="2" width="3" height="3" fill="{t["snake_eye"]}"/>\n'
                f'      <rect x="3" y="8" width="7" height="2" fill="{t["snake_eye"]}"/>\n'
                f'    </g>'
            )
        elif s >= max_len - 2:
            # Slightly narrower pixel tail tip (classic Nokia tapered tail)
            snake_elements.append(
                f'    <g class="s{s}">\n'
                f'      <rect x="2" y="2" width="9" height="9" rx="0.5" fill="{t["snake_body"]}"/>\n'
                f'      <rect x="5" y="5" width="3" height="3" fill="{t["snake_inner"]}"/>\n'
                f'    </g>'
            )
        else:
            # Iconic Nokia 3310 body block: solid pixel square with crisp inner dot/notch
            snake_elements.append(
                f'    <g class="s{s}">\n'
                f'      <rect x="0.5" y="0.5" width="12" height="12" rx="0.5" fill="{t["snake_body"]}"/>\n'
                f'      <rect x="4" y="4" width="5" height="5" fill="{t["snake_inner"]}"/>\n'
                f'      <rect x="5.5" y="5.5" width="2" height="2" fill="{t["snake_body"]}"/>\n'
                f'    </g>'
            )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Classic Nokia Contribution Snake — @oscarmmi">
  <style><![CDATA[
    .hud {{
      font-family: 'Cascadia Code', 'Fira Code', 'JetBrains Mono', Consolas, 'Courier New', monospace;
      font-size: 13px;
      font-weight: 800;
      letter-spacing: 1.5px;
      fill: {t["text"]};
    }}
    .hud-sub {{
      font-family: 'Cascadia Code', 'Fira Code', 'JetBrains Mono', Consolas, 'Courier New', monospace;
      font-size: 10.5px;
      font-weight: 700;
      letter-spacing: 1.2px;
      fill: {t["text_muted"]};
    }}
{chr(10).join(seg_styles)}
{chr(10).join(cell_css)}
{chr(10).join(score_css)}
  ]]></style>

  <!-- Classic Nokia LCD Frame -->
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="8" fill="{t["frame_bg"]}" stroke="{t["frame_border"]}" stroke-width="2"/>
  <rect x="8" y="34" width="{width - 16}" height="{height - 42}" rx="3" fill="{t["lcd_bg"]}" stroke="{t["lcd_border"]}" stroke-width="1.5"/>

  <!-- Nokia Top Status Bar -->
  <text x="{pad_x}" y="22" class="hud">SNAKE II</text>
  <text x="{pad_x + 92}" y="22" class="hud-sub">// @{USERNAME} · {len(eaten_at)} COMMITS</text>
  <text x="{width - pad_x - 54}" y="22" text-anchor="end" class="hud-sub">SCORE</text>
{chr(10).join(score_texts)}

  <!-- Real GitHub 53x7 Contribution Grid -->
  <g>
{chr(10).join(cell_rects)}
  </g>

  <!-- Classic Nokia Pixel Snake -->
  <g>
{chr(10).join(snake_elements)}
  </g>
</svg>
'''
    return svg


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    matrix, cols, rows = fetch_contributions(USERNAME)
    active_count = sum(1 for r in range(rows) for c in range(cols) if matrix[r][c] > 0)
    path = build_snake_path(matrix, cols, rows)
    print(f"Grid: {cols}x{rows}, active days: {active_count}, snake path steps: {len(path)}")
    for name, theme in THEMES.items():
        svg = render_nokia_snake_svg(name, theme, matrix, cols, rows, path)
        out_path = OUT_DIR / f"snake-{name}.svg"
        out_path.write_text(svg, encoding="utf-8")
        print(f"Generated {out_path} ({len(svg):,} bytes)")


if __name__ == "__main__":
    main()
