#!/usr/bin/env python3
"""Sync local Antigravity (agy) token usage to GitHub Milestokens repo & render AGY Pixel Cat SVGs."""

import datetime as dt
import glob
import hashlib
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

BRAIN_GLOB = os.environ.get(
    "AGY_TRANSCRIPT_GLOB",
    os.path.expanduser("~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl"),
)
REPO_DIR = Path(os.environ.get("MILESTOKENS_REPO_DIR", str(Path(__file__).resolve().parent / "repo")))
DEVICE_NAME = os.environ.get("MILESTOKENS_CURR_DEVICE", "my-device")
PRICE_VERSION = "agy-2026-12"

# Per-1M token list-price estimates (USD): (input, cache_read, output)
PRICES = {
    "claude-opus": (15.0, 1.5, 75.0),
    "claude-sonnet": (3.0, 0.3, 15.0),
    "claude": (3.0, 0.3, 15.0),
    "gemini-4-argon": (2.5, 0.25, 15.0),
    "gemini-4-neon": (1.25, 0.125, 10.0),
    "gemini-4-hydrogen": (0.3, 0.03, 2.5),
    "gemini": (1.25, 0.125, 10.0),
}


def estimate_usd(model: str, inp: int, cache: int, out: int) -> float:
    ml = model.lower()
    rate = (1.25, 0.125, 10.0)
    for prefix, r in PRICES.items():
        if prefix in ml:
            rate = r
            break
    return round(
        (inp * rate[0] + cache * rate[1] + out * rate[2]) / 1_000_000.0, 4
    )


def scan_agy_logs() -> dict:
    """Return {date_str: {model: {input, output, cache_read, cache_write_5m, cache_write_1h, requests, usd}}}."""
    by_day = defaultdict(
        lambda: defaultdict(
            lambda: {
                "input": 0,
                "output": 0,
                "cache_read": 0,
                "cache_write_5m": 0,
                "cache_write_1h": 0,
                "requests": 0,
            }
        )
    )
    for path in glob.glob(BRAIN_GLOB):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if '"PLANNER_RESPONSE"' not in line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    if obj.get("type") != "PLANNER_RESPONSE":
                        continue
                    i = int(obj.get("input_tokens") or 0)
                    c = int(obj.get("cache_read_tokens") or 0)
                    o = int(obj.get("output_tokens") or 0)
                    if not (i or c or o):
                        continue
                    created = obj.get("created_at") or ""
                    if len(created) < 10:
                        continue
                    day = created[:10]
                    model = obj.get("model") or "unknown"
                    b = by_day[day][model]
                    b["input"] += i
                    b["cache_read"] += c
                    b["output"] += o
                    b["requests"] += 1
        except OSError:
            continue

    price_hash = hashlib.sha256(PRICE_VERSION.encode()).hexdigest()[:12]
    result = {}
    for day, models in sorted(by_day.items()):
        m_out = {}
        for model, b in sorted(models.items()):
            b = dict(b)
            b["usd"] = estimate_usd(model, b["input"], b["cache_read"], b["output"])
            m_out[model] = b
        result[day] = {
            "date": day,
            "prices": price_hash,
            "usage": {"antigravity": m_out},
        }
    return result


def day_total(entry: dict) -> int:
    total = 0
    for models in entry.get("usage", {}).values():
        for b in models.values():
            total += (
                b.get("input", 0)
                + b.get("output", 0)
                + b.get("cache_read", 0)
                + b.get("cache_write_5m", 0)
                + b.get("cache_write_1h", 0)
            )
    return total


def merge_ledger(ledger_path: Path, scanned: dict) -> bool:
    existing = {}
    if ledger_path.exists():
        with open(ledger_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                existing[obj["date"]] = obj

    merged = dict(existing)
    for day, entry in scanned.items():
        if day not in merged or day_total(entry) > day_total(merged[day]):
            merged[day] = entry

    new_lines = [
        json.dumps(merged[d], ensure_ascii=False, separators=(",", ":"))
        for d in sorted(merged.keys())
    ]
    new_content = "\n".join(new_lines) + ("\n" if new_lines else "")
    old_content = ledger_path.read_text(encoding="utf-8") if ledger_path.exists() else ""
    if new_content != old_content:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = ledger_path.with_suffix(".jsonl.tmp")
        tmp.write_text(new_content, encoding="utf-8")
        tmp.replace(ledger_path)
        return True
    return False


def fmt_num(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


SPRITE_DIR = Path(os.environ.get("SPRITE_DIR", str(Path(__file__).resolve().parent / "sprite")))
SPRITE_FRAG_PATH = SPRITE_DIR / "agy_cat_sprite.svgfrag"
SPRITE_CSS_PATH = SPRITE_DIR / "agy_cat_sprite.css"


def build_pixel_cat_svg() -> tuple[str, str]:
    """Return (extra_css, sprite_svg_markup) using the custom 64x64 pixel-art AGY catgirl."""
    sprite_css = SPRITE_CSS_PATH.read_text(encoding="utf-8") if SPRITE_CSS_PATH.exists() else ""
    sprite_frag = SPRITE_FRAG_PATH.read_text(encoding="utf-8") if SPRITE_FRAG_PATH.exists() else ""

    # Four-pointed pixel sparkles echoing her star hairpins, gently floating upward
    sparkles = """
    <g class="tk-sparkle sp-1">
      <rect x="46" y="72" width="4" height="16" class="tk-bar"/>
      <rect x="40" y="78" width="16" height="4" class="tk-bar"/>
      <rect x="46" y="78" width="4" height="4" class="tk-bar-hi"/>
    </g>
    <g class="tk-sparkle sp-2">
      <rect x="330" y="64" width="4" height="16" class="tk-gemini"/>
      <rect x="324" y="70" width="16" height="4" class="tk-gemini"/>
      <rect x="330" y="70" width="4" height="4" class="cat-hi"/>
    </g>
    <g class="tk-sparkle sp-3">
      <rect x="42" y="290" width="6" height="6" class="tk-bar-hi"/>
      <rect x="48" y="284" width="4" height="4" class="tk-gemini"/>
    </g>
    <g class="tk-sparkle sp-4">
      <rect x="334" y="268" width="6" height="6" class="tk-bar"/>
      <rect x="340" y="262" width="4" height="4" class="tk-bar-hi"/>
    </g>
    """

    markup = f"""
    <defs>
      <clipPath id="agyStageClip">
        <rect x="28" y="28" width="332" height="338"/>
      </clipPath>
    </defs>
    <g clip-path="url(#agyStageClip)">
      {sparkles}
      <g class="agy-cat">
        {sprite_frag}
      </g>
    </g>
    """
    return sprite_css, markup


THEME_CSS = """
  :root {
    --bg: #fcf9f0; --frame: #d8cba9; --ink: #2e2618; --muted: #7d7058;
    --shadow: #ece3cc; --bar: #d4880f; --bar-hi: #ffc23a; --track: #efe4c8;
    --rule: #e6dcc3; --tile: #f6f0e0; --grid: #efe9da; --axis: #cdbf9e;
    --gemini: #6a4ce2; --claude: #c8581f; --other: #0f8a73;
    --cat-outline: #2e2618; --cat-fur: #fffdf7; --cat-shadow: #e4d9be;
    --cat-pink: #f48fb1; --cat-gem: #6a4ce2; --cat-hi: #e0d4ff;
    --cat-collar: #d4880f; --cat-bell: #ffc23a;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #2a1c12; --frame: #5c4027; --ink: #fbe8c2; --muted: #b39169;
      --shadow: #4b3320; --bar: #ffc933; --bar-hi: #fff0a0; --track: #47311f;
      --rule: #4a3322; --tile: #362417; --grid: #3b291b; --axis: #6a4a2e;
      --gemini: #9887ef; --claude: #e76624; --other: #00a888;
      --cat-outline: #140d08; --cat-fur: #fbf3e4; --cat-shadow: #d7c3a1;
      --cat-pink: #f48fb1; --cat-gem: #9887ef; --cat-hi: #ffffff;
      --cat-collar: #e09619; --cat-bell: #fff0a0;
    }
  }
  .tk-bg { fill: var(--bg); }
  .tk-frame { fill: var(--frame); }
  .tk-ink { fill: var(--ink); }
  .tk-muted { fill: var(--muted); }
  .tk-shadow { fill: var(--shadow); }
  .tk-bar { fill: var(--bar); }
  .tk-bar-hi { fill: var(--bar-hi); }
  .tk-track { fill: var(--track); }
  .tk-rule { fill: var(--rule); }
  .tk-tile { fill: var(--tile); }
  .tk-grid { fill: var(--grid); }
  .tk-axis { fill: var(--axis); }
  .tk-gemini { fill: var(--gemini); }
  .tk-claude { fill: var(--claude); }
  .tk-other { fill: var(--other); }
  .cat-outline { fill: var(--cat-outline); }
  .cat-fur { fill: var(--cat-fur); }
  .cat-shadow { fill: var(--cat-shadow); }
  .cat-pink { fill: var(--cat-pink); }
  .cat-gem { fill: var(--cat-gem); }
  .cat-hi { fill: var(--cat-hi); }
  .cat-collar { fill: var(--cat-collar); }
  .cat-bell { fill: var(--cat-bell); }
  text { font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, 'Liberation Mono', monospace; }
"""


def render_cards(data_dir: Path, out_dir: Path) -> dict:
    # Aggregate across all device jsonl files in data_dir
    daily_totals = defaultdict(lambda: {"gemini": 0, "claude": 0, "other": 0})
    tot_in = tot_out = tot_cache = tot_cw = tot_req = 0
    tot_usd = 0.0
    fam_totals = defaultdict(int)
    active_days = set()

    for p in sorted(data_dir.glob("*.jsonl")):
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                d = obj["date"]
                day_sum = 0
                for models in obj.get("usage", {}).values():
                    for m, b in models.items():
                        i = b.get("input", 0)
                        o = b.get("output", 0)
                        cr = b.get("cache_read", 0)
                        cw = b.get("cache_write_5m", 0) + b.get("cache_write_1h", 0)
                        t = i + o + cr + cw
                        if t <= 0:
                            continue
                        tot_in += i
                        tot_out += o
                        tot_cache += cr
                        tot_cw += cw
                        tot_req += b.get("requests", 0)
                        tot_usd += float(b.get("usd") or 0.0)
                        day_sum += t
                        ml = m.lower()
                        if "gemini" in ml:
                            fam = "gemini"
                        elif "claude" in ml:
                            fam = "claude"
                        else:
                            fam = "other"
                        daily_totals[d][fam] += t
                        fam_totals[fam] += t
                if day_sum > 0:
                    active_days.add(d)

    grand_total = tot_in + tot_out + tot_cache + tot_cw
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---- 1. stats.svg ----
    bar_w = 456
    g_w = int(round(bar_w * fam_totals["gemini"] / grand_total)) if grand_total else bar_w
    c_w = int(round(bar_w * fam_totals["claude"] / grand_total)) if grand_total else 0
    o_w = max(0, bar_w - g_w - c_w)
    if fam_totals["claude"] > 0 and c_w < 6:
        c_w = 6
        g_w = max(0, bar_w - c_w - o_w)

    g_pct = (fam_totals["gemini"] / grand_total * 100) if grand_total else 0.0
    c_pct = (fam_totals["claude"] / grand_total * 100) if grand_total else 0.0
    today_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d UTC")
    sprite_css, sprite_markup = build_pixel_cat_svg()

    stats_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 440" width="880" height="440" shape-rendering="crispEdges">
<style>
{THEME_CSS}
{sprite_css}
  @keyframes agyFloat {{
    0%, 100% {{ transform: translateY(0px); }}
    50% {{ transform: translateY(-8px); }}
  }}
  @keyframes spRise {{
    0% {{ transform: translateY(8px); opacity: 0; }}
    30% {{ opacity: 1; }}
    80% {{ opacity: 0.9; }}
    100% {{ transform: translateY(-18px); opacity: 0; }}
  }}
  .agy-cat {{ animation: agyFloat 3.6s ease-in-out infinite; }}
  .sp-1 {{ animation: spRise 3.2s ease-in-out infinite; }}
  .sp-2 {{ animation: spRise 3.8s ease-in-out 0.9s infinite; }}
  .sp-3 {{ animation: spRise 3.5s ease-in-out 1.7s infinite; }}
  .sp-4 {{ animation: spRise 4.0s ease-in-out 2.3s infinite; }}
</style>
<!-- Pixel Frame -->
<rect x="0" y="0" width="880" height="440" class="tk-bg"/>
<rect x="8" y="0" width="864" height="4" class="tk-frame"/>
<rect x="8" y="436" width="864" height="4" class="tk-frame"/>
<rect x="0" y="8" width="4" height="424" class="tk-frame"/>
<rect x="876" y="8" width="4" height="424" class="tk-frame"/>
<rect x="4" y="4" width="4" height="4" class="tk-frame"/>
<rect x="872" y="4" width="4" height="4" class="tk-frame"/>
<rect x="4" y="432" width="4" height="4" class="tk-frame"/>
<rect x="872" y="432" width="4" height="4" class="tk-frame"/>

<!-- Left AGY Pixel Cat Stage -->
<rect x="24" y="24" width="340" height="392" class="tk-tile"/>
<rect x="24" y="24" width="340" height="4" class="tk-rule"/>
<rect x="24" y="412" width="340" height="4" class="tk-rule"/>
{sprite_markup}
<rect x="28" y="366" width="332" height="4" class="tk-rule"/>
<text x="194" y="395" text-anchor="middle" font-size="13" font-weight="700" letter-spacing="2" class="tk-muted">AGY · ANTIGRAVITY</text>

<!-- Right Data Column -->
<text x="396" y="54" font-size="14" font-weight="700" letter-spacing="2" class="tk-muted">ANTIGRAVITY · MILESTOKENS</text>
<text x="852" y="54" text-anchor="end" font-size="12" class="tk-muted">{today_utc}</text>
<rect x="396" y="66" width="456" height="3" class="tk-rule"/>

<!-- Big Total & Equivalent Value -->
<text x="396" y="132" font-size="56" font-weight="800" class="tk-ink">{fmt_num(grand_total)}</text>
<text x="396" y="156" font-size="13" font-weight="600" letter-spacing="1.5" class="tk-muted">TOTAL TOKENS BURNED</text>

<rect x="698" y="84" width="154" height="72" class="tk-tile"/>
<rect x="698" y="84" width="154" height="4" class="tk-bar"/>
<text x="775" y="122" text-anchor="middle" font-size="30" font-weight="800" class="tk-bar">${int(round(tot_usd)):,}</text>
<text x="775" y="144" text-anchor="middle" font-size="11" font-weight="700" letter-spacing="1" class="tk-muted">API EQUIVALENT</text>

<!-- 4 Metric Tiles -->
<rect x="396" y="176" width="218" height="78" class="tk-tile"/>
<rect x="396" y="176" width="6" height="78" class="tk-gemini"/>
<text x="416" y="204" font-size="12" font-weight="700" letter-spacing="1" class="tk-muted">INPUT</text>
<text x="416" y="238" font-size="28" font-weight="800" class="tk-ink">{fmt_num(tot_in)}</text>

<rect x="634" y="176" width="218" height="78" class="tk-tile"/>
<rect x="634" y="176" width="6" height="78" class="tk-bar"/>
<text x="654" y="204" font-size="12" font-weight="700" letter-spacing="1" class="tk-muted">CACHE READ</text>
<text x="654" y="238" font-size="28" font-weight="800" class="tk-ink">{fmt_num(tot_cache)}</text>

<rect x="396" y="270" width="218" height="78" class="tk-tile"/>
<rect x="396" y="270" width="6" height="78" class="tk-claude"/>
<text x="416" y="298" font-size="12" font-weight="700" letter-spacing="1" class="tk-muted">OUTPUT</text>
<text x="416" y="332" font-size="28" font-weight="800" class="tk-ink">{fmt_num(tot_out)}</text>

<rect x="634" y="270" width="218" height="78" class="tk-tile"/>
<rect x="634" y="270" width="6" height="78" class="tk-other"/>
<text x="654" y="298" font-size="12" font-weight="700" letter-spacing="1" class="tk-muted">CALLS / DAYS</text>
<text x="654" y="332" font-size="26" font-weight="800" class="tk-ink">{tot_req:,} / {len(active_days)}d</text>

<!-- Model Distribution Bar -->
<text x="396" y="376" font-size="12" font-weight="700" letter-spacing="1" class="tk-muted">MODEL MIX</text>
<rect x="396" y="386" width="{bar_w}" height="14" class="tk-track"/>
<rect x="396" y="386" width="{g_w}" height="14" class="tk-gemini"/>
<rect x="{396 + g_w}" y="386" width="{c_w}" height="14" class="tk-claude"/>
<rect x="{396 + g_w + c_w}" y="386" width="{o_w}" height="14" class="tk-other"/>

<rect x="396" y="408" width="10" height="10" class="tk-gemini"/>
<text x="412" y="417" font-size="12" font-weight="600" class="tk-muted">Gemini {g_pct:.1f}%</text>
<rect x="526" y="408" width="10" height="10" class="tk-claude"/>
<text x="542" y="417" font-size="12" font-weight="600" class="tk-muted">Claude {c_pct:.1f}%</text>
</svg>
"""
    (out_dir / "stats.svg").write_text(stats_svg, encoding="utf-8")

    # ---- 2. daily.svg (Last 60 UTC days stacked pixel bar chart) ----
    today = dt.datetime.now(dt.timezone.utc).date()
    days_60 = [(today - dt.timedelta(days=59 - i)).isoformat() for i in range(60)]
    day_sums = [
        daily_totals[d]["gemini"] + daily_totals[d]["claude"] + daily_totals[d]["other"]
        for d in days_60
    ]
    max_day = max(day_sums) if any(day_sums) else 1
    active_60 = sum(1 for x in day_sums if x > 0)
    avg_60 = int(sum(day_sums) / active_60) if active_60 else 0

    chart_x, chart_y, chart_w, chart_h = 64, 112, 780, 252
    bar_step = 13  # 60 * 13 = 780
    bar_width = 9

    grid_lines = []
    for i in range(5):
        gy = chart_y + int(chart_h * i / 4)
        val = int(max_day * (4 - i) / 4)
        grid_lines.append(f'<rect x="{chart_x}" y="{gy}" width="{chart_w}" height="2" class="tk-grid"/>')
        grid_lines.append(
            f'<text x="{chart_x - 10}" y="{gy + 4}" text-anchor="end" font-size="11" class="tk-muted">{fmt_num(val)}</text>'
        )

    bars = []
    for idx, d in enumerate(days_60):
        bx = chart_x + idx * bar_step + 2
        g_v = daily_totals[d]["gemini"]
        c_v = daily_totals[d]["claude"]
        o_v = daily_totals[d]["other"]
        tot_v = g_v + c_v + o_v
        if tot_v <= 0:
            bars.append(
                f'<rect x="{bx}" y="{chart_y + chart_h - 4}" width="{bar_width}" height="4" class="tk-track"/>'
            )
            continue
        total_h = max(6, int(round(chart_h * tot_v / max_day)))
        # Snap height to 4px pixel grid
        total_h = max(4, (total_h // 4) * 4)
        g_h = int(round(total_h * g_v / tot_v))
        c_h = int(round(total_h * c_v / tot_v))
        o_h = max(0, total_h - g_h - c_h)
        cur_y = chart_y + chart_h
        if g_h > 0:
            cur_y -= g_h
            bars.append(f'<rect x="{bx}" y="{cur_y}" width="{bar_width}" height="{g_h}" class="tk-gemini"/>')
        if c_h > 0:
            cur_y -= c_h
            bars.append(f'<rect x="{bx}" y="{cur_y}" width="{bar_width}" height="{c_h}" class="tk-claude"/>')
        if o_h > 0:
            cur_y -= o_h
            bars.append(f'<rect x="{bx}" y="{cur_y}" width="{bar_width}" height="{o_h}" class="tk-other"/>')

    x_labels = []
    for idx in (0, 15, 30, 45, 59):
        lx = chart_x + idx * bar_step + 6
        anchor = "start" if idx == 0 else ("end" if idx == 59 else "middle")
        x_labels.append(
            f'<text x="{lx}" y="{chart_y + chart_h + 22}" text-anchor="{anchor}" font-size="11" class="tk-muted">{days_60[idx][5:]}</text>'
        )

    daily_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 440" width="880" height="440" shape-rendering="crispEdges">
<style>
{THEME_CSS}
</style>
<rect x="0" y="0" width="880" height="440" class="tk-bg"/>
<rect x="8" y="0" width="864" height="4" class="tk-frame"/>
<rect x="8" y="436" width="864" height="4" class="tk-frame"/>
<rect x="0" y="8" width="4" height="424" class="tk-frame"/>
<rect x="876" y="8" width="4" height="424" class="tk-frame"/>
<rect x="4" y="4" width="4" height="4" class="tk-frame"/>
<rect x="872" y="4" width="4" height="4" class="tk-frame"/>
<rect x="4" y="432" width="4" height="4" class="tk-frame"/>
<rect x="872" y="432" width="4" height="4" class="tk-frame"/>

<text x="36" y="48" font-size="16" font-weight="800" letter-spacing="2" class="tk-ink">DAILY TOKENS · LAST 60 UTC DAYS</text>
<text x="844" y="48" text-anchor="end" font-size="13" font-weight="700" class="tk-muted">PEAK {fmt_num(max_day)} · AVG {fmt_num(avg_60)}/DAY · {active_60} ACTIVE</text>
<rect x="36" y="64" width="808" height="3" class="tk-rule"/>

{''.join(grid_lines)}
{''.join(bars)}
<rect x="{chart_x}" y="{chart_y + chart_h}" width="{chart_w}" height="3" class="tk-axis"/>
{''.join(x_labels)}

<rect x="36" y="404" width="12" height="12" class="tk-gemini"/>
<text x="54" y="414" font-size="12" font-weight="600" class="tk-muted">Gemini</text>
<rect x="134" y="404" width="12" height="12" class="tk-claude"/>
<text x="152" y="414" font-size="12" font-weight="600" class="tk-muted">Claude</text>
<text x="844" y="414" text-anchor="end" font-size="12" class="tk-muted">Powered by Antigravity (agy) · UTC+0</text>
</svg>
"""
    (out_dir / "daily.svg").write_text(daily_svg, encoding="utf-8")
    return {
        "total": grand_total,
        "usd": round(tot_usd, 2),
        "days": len(active_days),
        "requests": tot_req,
    }


def git_run(args: list[str], cwd: Path) -> str:
    return subprocess.check_output(["git"] + args, cwd=str(cwd), text=True).strip()


def main():
    render_only = "--render-only" in sys.argv
    data_dir = REPO_DIR / "milestokens" / "data"
    out_dir = REPO_DIR / "milestokens"

    if not render_only:
        # Pull latest if remote branch exists
        try:
            git_run(["pull", "--rebase", "origin", "main"], REPO_DIR)
        except subprocess.CalledProcessError:
            pass
        scanned = scan_agy_logs()
        ledger_path = data_dir / f"{DEVICE_NAME}.jsonl"
        merge_ledger(ledger_path, scanned)

    summary = render_cards(data_dir, out_dir)
    print(f"Rendered cards: {summary}")

    if render_only:
        return

    status = git_run(["status", "--porcelain"], REPO_DIR)
    if not status:
        print("No changes to commit.")
        return

    git_run(["add", "milestokens/", "README.md", ".github/"], REPO_DIR)
    today_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    git_run(["commit", "-m", f"chore(milestokens): sync agy usage ({today_utc})"], REPO_DIR)
    git_run(["branch", "-M", "main"], REPO_DIR)
    git_run(["push", "-u", "origin", "main"], REPO_DIR)
    print("Pushed to GitHub successfully.")


if __name__ == "__main__":
    main()
