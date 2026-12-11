"""Generate a combined activity heatmap and difficulty summary for TUF, LeetCode, and GFG."""
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from html import escape

APIS = {
    "TUF": ("https://tuf-stats.tashif.codes", "TUF_USERNAME", "unfazed_07"),
    "LeetCode": ("https://leetcode-stats.tashif.codes", "LEETCODE_USERNAME", "unfazed-07"),
    "GeeksforGeeks": ("https://gfg-stats.tashif.codes", "GFG_USERNAME", "unfazed007"),
}
COLORS = {"easy": "#45d483", "medium": "#f5c451", "hard": "#ff6b7a"}
IST = timezone(timedelta(hours=5, minutes=30))


def get_json(url):
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "profile-readme-card"},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = json.load(response)
    if payload.get("status") == "error":
        raise RuntimeError(payload.get("message", "API returned an error"))
    data = payload.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("API response did not include a data object")
    return data


def fetch_platform(item):
    name, (base, env_name, default_user) = item
    user = os.environ.get(env_name, default_user).strip()
    stats, heat = get_json(f"{base}/{user}/stats"), get_json(f"{base}/{user}/heatmap")
    difficulty = stats.get("byDifficulty") or {}
    daily = {}
    for entry in heat.get("dailyContributions", []):
        try:
            day = date.fromisoformat(entry["date"])
            count = max(0, int(entry.get("count", 0)))
        except (KeyError, TypeError, ValueError):
            continue
        if count:
            daily[day] = count
    # TUF and GFG also expose their own adjacent level names. Group those
    # into the nearest common band so the combined breakdown reconciles.
    level_groups = {
        "easy": ("easy", "basic", "school", "fundamental"),
        "medium": ("medium", "core"),
        "hard": ("hard", "pro"),
    }
    solved = {
        key: sum(max(0, int(difficulty.get(source, 0) or 0)) for source in aliases)
        for key, aliases in level_groups.items()
    }
    return {
        "name": name,
        "username": user,
        "total": max(0, int(stats.get("totalSolved", sum(solved.values())) or 0)),
        "difficulty": solved,
        "daily": daily,
    }


def streaks(days, today):
    active = {day for day, count in days.items() if count > 0}
    cursor = today if today in active else today - timedelta(days=1)
    current = 0
    while cursor in active:
        current += 1
        cursor -= timedelta(days=1)
    best = run = 0
    previous = None
    for day in sorted(active):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    return current, best


def svg_frame(inner, height=414):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="{height}" viewBox="0 0 1180 {height}">
<defs>
  <linearGradient id="accent" x1="0" x2="1"><stop stop-color="#6C63FF"/><stop offset="1" stop-color="#00C9FF"/></linearGradient>
  <style>
    text{{font-family:Segoe UI,Ubuntu,sans-serif;fill:#e6e9f5}}
    .muted{{fill:#8d96b8;font-size:13px}}
    .small{{font-size:12px}}
    .label{{font-size:13px;font-weight:600}}
    .big{{font-size:38px;font-weight:750}}
    .in{{animation:rise .65s ease both}}
    @keyframes rise{{from{{opacity:0;transform:translateY(7px)}}to{{opacity:1;transform:translateY(0)}}}}
  </style>
</defs>
<rect x="1" y="1" width="1178" height="{height-2}" rx="18" fill="#10131c" stroke="#2b3042"/>
<rect x="1" y="1" width="1178" height="4" rx="2" fill="url(#accent)"/>
{inner}</svg>"""


def render(profiles, today):
    combined_days = {}
    for profile in profiles:
        for day, count in profile["daily"].items():
            combined_days[day] = combined_days.get(day, 0) + count

    totals = {
        key: sum(profile["difficulty"][key] for profile in profiles)
        for key in ("easy", "medium", "hard")
    }
    total_solved = sum(profile["total"] for profile in profiles)
    current, best = streaks(combined_days, today)
    year_ago = today - timedelta(days=365)
    active_year = sum(1 for day, count in combined_days.items() if count and year_ago < day <= today)
    events_year = sum(count for day, count in combined_days.items() if year_ago < day <= today)

    parts = [
        '<text x="30" y="38" font-size="21" font-weight="700">Coding activity across your profiles</text>',
        f'<text x="1150" y="38" text-anchor="end" class="muted">Updated {today:%d %b %Y}</text>',
        '<text x="30" y="66" class="muted">TUF · LeetCode · GeeksforGeeks</text>',
        '<text x="30" y="103" class="muted">SOLVED ACROSS PLATFORMS</text>',
        f'<text x="30" y="148" class="big">{total_solved:,}</text>',
        '<text x="30" y="170" class="muted">profile-reported solves</text>',
    ]

    classified = sum(totals.values())
    unclassified = max(0, total_solved - classified)
    parts.append(f'<text x="30" y="190" class="muted small">Difficulty breakdown · {classified:,} reported</text>')
    max_count = max(totals.values()) or 1
    for index, key in enumerate(("easy", "medium", "hard")):
        y = 207 + index * 38
        color = COLORS[key]
        width = 210 * totals[key] / max_count
        parts.append(
            f'<text x="30" y="{y}" class="label" fill="{color}">{key.title()}</text>'
            f'<text x="285" y="{y}" text-anchor="end" class="label">{totals[key]:,}</text>'
            f'<rect x="30" y="{y+8}" width="255" height="6" rx="3" fill="#292e42"/>'
            f'<rect x="30" y="{y+8}" width="{width:.1f}" height="6" rx="3" fill="{color}"/>'
        )

    parts += [
        f'<text x="30" y="313" class="muted small">Other / unreported</text>',
        f'<text x="285" y="313" text-anchor="end" class="label">{unclassified:,}</text>',
    ]

    # 52-week heatmap, Sunday-first, with per-platform counts in each cell tooltip.
    start = today - timedelta(days=(today.weekday() + 1) % 7 + 51 * 7)
    cell, gap = 11, 4
    heat_x, heat_y = 350, 112
    parts.append('<text x="350" y="89" class="label">Activity · last 52 weeks</text>')
    for offset in range((today - start).days + 1):
        day = start + timedelta(days=offset)
        week = offset // 7
        weekday = offset % 7
        if week >= 53:
            continue
        per_platform = [p["daily"].get(day, 0) for p in profiles]
        value = sum(per_platform)
        if not value:
            color = "#202431"
        elif value <= 2:
            color = "#293d6a"
        elif value <= 5:
            color = "#285aab"
        elif value <= 10:
            color = "#347df0"
        else:
            color = "#71a7ff"
        x = heat_x + week * (cell + gap)
        y = heat_y + weekday * (cell + gap)
        details = " · ".join(
            f"{p['name']}: {p['daily'].get(day, 0)}" for p in profiles
        )
        tooltip = escape(f"{day.isoformat()} · {value} reported activities · {details}")
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}">'
            f'<title>{tooltip}</title></rect>'
        )

    # Month markers aligned to the first activity week of each month.
    seen = set()
    for offset in range((today - start).days + 1):
        day = start + timedelta(days=offset)
        if day.day == 1:
            week = offset // 7
            x = heat_x + week * (cell + gap)
            parts.append(f'<text x="{x}" y="238" class="muted small">{day:%b}</text>')
            seen.add(day.month)
    # Keep a current-month label visible even when the first day predates the window.
    if today.month not in seen:
        x = heat_x + ((today - start).days // 7) * (cell + gap)
        parts.append(f'<text x="{x}" y="238" class="muted small">{today:%b}</text>')

    parts += [
        f'<text x="350" y="273" class="label">{active_year:,}</text>',
        '<text x="350" y="293" class="muted">active days · last year</text>',
        f'<text x="520" y="273" class="label">{events_year:,}</text>',
        '<text x="520" y="293" class="muted">reported activity events · last year</text>',
        f'<text x="850" y="273" class="label">{current:,}</text>',
        '<text x="850" y="293" class="muted">current streak</text>',
        f'<text x="1000" y="273" class="label">{best:,}</text>',
        '<text x="1000" y="293" class="muted">best streak</text>',
        '<path d="M30 330H1150" stroke="#2b3042"/>',
        '<text x="30" y="356" class="muted">SOLVED BY PROFILE</text>',
    ]

    chip_xs = [350, 615, 880]
    for profile, x in zip(profiles, chip_xs):
        label = escape(profile["name"])
        parts += [
            f'<rect x="{x}" y="339" width="245" height="38" rx="10" fill="#191e2b" stroke="#30384c"/>',
            f'<text x="{x+13}" y="363" class="label">{label}</text>',
            f'<text x="{x+232}" y="363" text-anchor="end" class="label">{profile["total"]:,}</text>',
        ]

    parts.append(
        '<text x="30" y="402" class="muted small">'
        'Difficulty bands group TUF Basic/Core/Pro and GFG School/Basic where reported; other solves are shown as unclassified.'
        '</text>'
    )
    return svg_frame("".join(parts))


def main():
    items = list(APIS.items())
    with ThreadPoolExecutor(max_workers=3) as pool:
        profiles = list(pool.map(fetch_platform, items))

    today = datetime.now(IST).date()
    svg = render(profiles, today)
    os.makedirs("dist", exist_ok=True)
    with open("dist/combined-coding-v2.svg", "w", encoding="utf-8") as output:
        output.write(svg)


if __name__ == "__main__":
    main()
