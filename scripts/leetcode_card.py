"""Build an animated LeetCode stats card (SVG). Standard library only."""
import json, os, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

QUERY = """query($u:String!,$y:Int!,$p:Int!){
 allQuestionsCount{difficulty count}
 matchedUser(username:$u){
  profile{ranking}
  submitStatsGlobal{acSubmissionNum{difficulty count}}
  now:userCalendar(year:$y){submissionCalendar}
  prev:userCalendar(year:$p){submissionCalendar}
 }}"""


def fetch(user, today):
    body = {"query": QUERY, "variables": {"u": user, "y": today.year, "p": today.year - 1}}
    req = urllib.request.Request(
        "https://leetcode.com/graphql", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Referer": "https://leetcode.com",
         "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)["data"]
    if not data["matchedUser"]:
        sys.exit(f"LeetCode user not found: {user}")
    return data


def active_days(user_data):
    days = {}
    for key in ("now", "prev"):
        for ts, n in json.loads(user_data[key]["submissionCalendar"]).items():
            if n:
                days[datetime.fromtimestamp(int(ts), timezone.utc).date()] = n
    return days


def streaks(days, today):
    # A streak stays alive if the last submission was today or yesterday.
    d = today if today in days else today - timedelta(1)
    current = 0
    while d in days:
        current, d = current + 1, d - timedelta(1)
    best = run = 0
    last = None
    for d in sorted(days):
        run = run + 1 if last and d - last == timedelta(1) else 1
        best, last = max(best, run), d
    return current, best


def frame(inner, height):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="820" height="{height}" viewBox="0 0 820 {height}">
<style>
text{{font-family:Segoe UI,Ubuntu,sans-serif;fill:#c0caf5}}
.m{{fill:#7a84ad;font-size:13px}} .big{{font-size:34px;font-weight:700}}
.in{{animation:in .8s ease both}} @keyframes in{{from{{opacity:0;transform:translateY(8px)}}}}
.bar{{animation:grow 1.4s ease both;transform-box:fill-box;transform-origin:left}}
@keyframes grow{{from{{transform:scaleX(0)}}}}
.flame{{animation:pulse 1.6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}}
@keyframes pulse{{50%{{transform:scale(1.18)}}}}
</style>
<rect x="1" y="1" width="818" height="{height - 2}" rx="14" fill="#1a1b27" stroke="#6C63FF" stroke-width="1.5"/>
{inner}</svg>'''


def render(user, data, today):
    u = data["matchedUser"]
    solved = {x["difficulty"]: x["count"] for x in u["submitStatsGlobal"]["acSubmissionNum"]}
    total = {x["difficulty"]: x["count"] for x in data["allQuestionsCount"]}
    days = active_days(u)
    current, best = streaks(days, today)
    year = sum(1 for d in days if today - timedelta(365) < d <= today)
    rank = u["profile"]["ranking"]

    out = [f'<text x="30" y="40" font-size="20" font-weight="700">LeetCode · {escape(user)}</text>',
           f'<text x="790" y="40" text-anchor="end" class="m">Updated {today:%d %b %Y}</text>']
    tiles = [("Solved", solved["All"]), ("Current streak", current),
             ("Best streak (2 yrs)", best), ("Active days (1 yr)", year),
             ("Global rank", f"{rank:,}" if rank else "-")]
    for i, (label, value) in enumerate(tiles):
        x = 90 + i * 160
        flame = f'<text x="{x}" y="76" text-anchor="middle" font-size="18" class="flame">🔥</text>' if i == 1 and current else ""
        out.append(f'<g class="in" style="animation-delay:{i * .12}s">{flame}'
                   f'<text x="{x}" y="115" text-anchor="middle" class="big">{value}</text>'
                   f'<text x="{x}" y="137" text-anchor="middle" class="m">{label}</text></g>')
    for i, (name, color) in enumerate([("Easy", "#00b8a3"), ("Medium", "#ffc01e"), ("Hard", "#ff375f")]):
        y = 170 + i * 28
        width = max(4, 560 * solved[name] / total[name]) if solved[name] else 0
        out.append(f'<text x="30" y="{y + 9}" font-size="13">{name}</text>'
                   f'<rect x="110" y="{y}" width="560" height="10" rx="5" fill="#292e42"/>'
                   f'<rect x="110" y="{y}" width="{width:.1f}" height="10" rx="5" fill="{color}" class="bar"/>'
                   f'<text x="790" y="{y + 9}" text-anchor="end" class="m">{solved[name]} / {total[name]}</text>')
    # 52-week heatmap, one column per week starting Sunday
    start = today - timedelta((today.weekday() + 1) % 7 + 51 * 7)
    out.append('<text x="30" y="272" class="m">Last 52 weeks</text>')
    for i in range((today - start).days + 1):
        n = days.get(start + timedelta(i), 0)
        color = "#292e42" if not n else "#4b45a8" if n < 3 else "#6C63FF" if n < 6 else "#a9a4ff"
        out.append(f'<rect x="{30 + i // 7 * 14.65:.1f}" y="{284 + i % 7 * 13}" width="11" height="10" rx="2" fill="{color}"/>')
    return frame("".join(out), 390)


def main():
    user = os.environ.get("LEETCODE_USERNAME", "").strip()
    os.makedirs("dist", exist_ok=True)
    if user:
        today = date.fromisoformat(datetime.now(timezone.utc).date().isoformat())
        svg = render(user, fetch(user, today), today)
    else:
        svg = frame('<text x="410" y="65" text-anchor="middle" font-size="18">LeetCode stats coming soon</text>', 110)
    with open("dist/leetcode.svg", "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    main()
