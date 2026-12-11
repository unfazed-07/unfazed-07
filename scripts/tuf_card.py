"""Build an animated takeUforward (TUF) card. Data: tuf-stats.tashif.codes (community API)."""
import json, os, urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

from leetcode_card import frame, streaks

API = "https://tuf-stats.tashif.codes"
IST = timezone(timedelta(hours=5, minutes=30))


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme-card"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def render(user, stats, heat, today):
    days = {date.fromisoformat(d["date"]): d["count"]
            for d in heat["dailyContributions"] if d["count"]}
    current, best = streaks(days, today)
    year = sum(1 for d in days if today - timedelta(365) < d <= today)
    solved, total = stats["totalSolved"], stats["totalQuestions"]

    out = [f'<text x="30" y="40" font-size="20" font-weight="700">takeUforward · {escape(user)}</text>',
           f'<text x="790" y="40" text-anchor="end" class="m">Updated {today:%d %b %Y}</text>']
    tiles = [("Solved", solved), ("Current streak", current),
             ("Best streak", best), ("Active days (1 yr)", year)]
    for i, (label, value) in enumerate(tiles):
        x = 110 + i * 200
        flame = f'<text x="{x}" y="76" text-anchor="middle" font-size="18" class="flame">🔥</text>' if i == 1 and current else ""
        out.append(f'<g class="in" style="animation-delay:{i * .12}s">{flame}'
                   f'<text x="{x}" y="115" text-anchor="middle" class="big">{value}</text>'
                   f'<text x="{x}" y="137" text-anchor="middle" class="m">{label}</text></g>')
    width = 760 * solved / total if total else 0
    out.append(f'<text x="30" y="173" font-size="13">DSA progress</text>'
               f'<text x="790" y="173" text-anchor="end" class="m">{solved} / {total}</text>'
               f'<rect x="30" y="182" width="760" height="10" rx="5" fill="#292e42"/>'
               f'<rect x="30" y="182" width="{width:.1f}" height="10" rx="5" fill="#6C63FF" class="bar"/>')
    start = today - timedelta((today.weekday() + 1) % 7 + 51 * 7)
    out.append('<text x="30" y="224" class="m">Practice map · last 52 weeks</text>')
    for i in range((today - start).days + 1):
        n = days.get(start + timedelta(i), 0)
        color = "#292e42" if not n else "#4b45a8" if n < 3 else "#6C63FF" if n < 6 else "#a9a4ff"
        out.append(f'<rect x="{30 + i // 7 * 14.65:.1f}" y="{236 + i % 7 * 13}" width="11" height="10" rx="2" fill="{color}"/>')
    return frame("".join(out), 342)


def main():
    user = os.environ["TUF_USERNAME"]
    os.makedirs("dist", exist_ok=True)
    try:
        stats = json.loads(get(f"{API}/{user}/stats"))["data"]
        heat = json.loads(get(f"{API}/{user}/heatmap"))["data"]
        svg = render(user, stats, heat, datetime.now(IST).date())
    except Exception as e:  # service down: keep the last published card
        print(f"::warning::TUF data unavailable, keeping previous card: {e}")
        repo = os.environ["GITHUB_REPOSITORY"]
        try:
            svg = get(f"https://raw.githubusercontent.com/{repo}/output/tuf.svg")
        except Exception:
            svg = frame('<text x="410" y="65" text-anchor="middle" font-size="18">TUF stats temporarily unavailable</text>', 110)
    with open("dist/tuf.svg", "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    main()
