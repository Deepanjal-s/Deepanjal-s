#!/usr/bin/env python3
"""Draw the profile's activity panel: the last year of contributions as a mountain range.

Runs daily from .github/workflows/activity.yml with the workflow's GITHUB_TOKEN.
Standard library only. Text is drawn from glyphs.json so it looks the same on every device.
Usage:  GH_TOKEN=... GH_USER=Deepanjal-s python3 activity.py [--demo]
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "assets", "activity.svg")
GLYPHS = json.load(open(os.path.join(HERE, "glyphs.json")))

QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) { totalCount }
    pullRequests { totalCount }
  }
}"""


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-activity-svg"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL errors: {data['errors']}")
    u = data["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    return {"total": cal["totalContributions"], "days": days,
            "repos": u["repositories"]["totalCount"], "prs": u["pullRequests"]["totalCount"]}


def demo():
    rnd = random.Random(3)
    start = dt.date.today() - dt.timedelta(days=370)
    days, level = [], 2.0
    for i in range(371):
        level = max(0.0, level + rnd.uniform(-1.2, 1.3))
        n = int(max(0, rnd.gauss(level, 2))) if rnd.random() > .25 else 0
        days.append(((start + dt.timedelta(days=i)).isoformat(), n))
    return {"total": sum(n for _, n in days), "days": days, "repos": 21, "prs": 9}


# ---------------------------------------------------------------- text as outlines
def text(font, s, size, x, y, fill, op=1.0, anchor="start", tracking=0.0):
    f = GLYPHS[font]
    k = size / f["upem"]
    adv = [f["glyphs"].get(c, f["glyphs"]["?"])[0] * k for c in s]
    width = sum(adv) + tracking * max(len(s) - 1, 0)
    if anchor == "middle":
        x -= width / 2
    elif anchor == "end":
        x -= width
    parts, cx = [], 0.0
    for c, a in zip(s, adv):
        d = f["glyphs"].get(c, f["glyphs"]["?"])[1]
        if d:
            parts.append(f'<path transform="translate({cx / k:.0f} 0)" d="{d}"/>')
        cx += a + tracking
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.5f})" fill="{fill}" fill-opacity="{op}">'
            + "".join(parts) + "</g>")


def width(font, s, size, tracking=0.0):
    f = GLYPHS[font]
    return sum(f["glyphs"].get(c, f["glyphs"]["?"])[0] for c in s) * size / f["upem"] + tracking * max(len(s) - 1, 0)


# ---------------------------------------------------------------- stats
def streaks(days):
    today = dt.date.today()
    longest = cur = 0
    for date, n in days:
        if dt.date.fromisoformat(date) > today:
            break
        cur = cur + 1 if n > 0 else 0
        longest = max(longest, cur)
    return longest


def catmull(pts):
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


def render(s):
    W, H = 1200, 360
    GLOW, SNOW, MUTED = "#FF8A5B", "#F4F6FF", "#98A3CC"
    days = s["days"]
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    totals = [sum(n for _, n in w) for w in weeks]
    peak_i = max(range(len(totals)), key=lambda i: totals[i]) if totals else 0
    peak = max(totals) if totals else 0
    X0, X1, BASE, TOP = 400, 1150, 286, 96
    step = (X1 - X0) / max(len(totals) - 1, 1)
    # square-root heights: one huge week should not flatten the rest of the year
    scale = (BASE - TOP) / max(peak, 1) ** .5
    pts = [(X0 + i * step, BASE - t ** .5 * scale) for i, t in enumerate(totals)]

    rnd = random.Random(len(days))
    out = [f'<rect width="{W}" height="{H}" rx="22" fill="url(#panel)"/>',
           f'<rect width="{W}" height="{H}" rx="22" fill="url(#corner)"/>',
           f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="21.5" fill="none" stroke="#2A3762" stroke-width="1.5"/>',
           f'<rect x="22" y="0" width="660" height="2.5" fill="url(#edge)"/>']
    for _ in range(70):
        x, y = rnd.uniform(X0 - 10, W - 30), rnd.uniform(26, 150)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.choice([.6, .8, 1, 1.2])}" fill="#EEF2FF" opacity="{rnd.uniform(.2, .7):.2f}"/>')
    for gy in (BASE - (BASE - TOP) * f for f in (.25, .5, .75, 1)):
        out.append(f'<line x1="{X0}" y1="{gy:.1f}" x2="{X1}" y2="{gy:.1f}" stroke="#FFFFFF" stroke-opacity=".05" stroke-dasharray="3 6"/>')
    if pts:
        area = catmull(pts) + f" L{X1},{BASE} L{X0},{BASE} Z"
        out.append(f'<path d="{area}" fill="url(#ridge)"/>')
        out.append(f'<path d="{catmull(pts)}" fill="none" stroke="#FFE7D9" stroke-opacity=".75" stroke-width="1.6"/>')
    out.append(f'<line x1="{X0}" y1="{BASE}" x2="{X1}" y2="{BASE}" stroke="#2A3762" stroke-width="1.5"/>')
    # month labels
    last, last_x = None, -99.0
    for i, w in enumerate(weeks):
        m = dt.date.fromisoformat(w[0][0]).strftime("%b").upper()
        x = X0 + i * step
        if m != last and i < len(weeks) - 2 and x - last_x > 36:
            last_x = x
            out.append(f'<line x1="{x:.1f}" y1="{BASE}" x2="{x:.1f}" y2="{BASE + 6}" stroke="#2A3762" stroke-width="1.5"/>')
            out.append(text("mono5", m, 10.5, x, BASE + 22, MUTED, .9, "middle", .8))
        last = m
    # summit flag
    if peak > 0:
        px, py = pts[peak_i]
        wk = dt.date.fromisoformat(weeks[peak_i][0][0]).strftime("%d %b").lstrip("0").upper()
        label = f"SUMMIT  {peak}  ·  WEEK OF {wk}"
        lw = width("mono7", label, 11.5, 1.2)
        tx = min(max(px + 12, X0), X1 - lw)
        out.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{py - 34:.1f}" stroke="#F4F6FF" stroke-width="1.5"/>')
        out.append(f'<path d="M{px:.1f},{py - 34:.1f} L{px + 16:.1f},{py - 29:.1f} L{px:.1f},{py - 24:.1f} Z" fill="{GLOW}"/>')
        out.append(text("mono7", label, 11.5, tx, py - 42, GLOW, 1, "start", 1.2))
    # counters
    out.append(text("mono7", "LAST 12 MONTHS", 12.5, 44, 56, GLOW, 1, "start", 2.2))
    stats = [("CONTRIBUTIONS", f"{s['total']:,}"), ("LONGEST STREAK", f"{streaks(days)}d"),
             ("PUBLIC REPOS", str(s["repos"])), ("PULL REQUESTS", str(s["prs"]))]
    for k, (lab, val) in enumerate(stats):
        cx, cy = 44 + (k % 2) * 170, 136 + (k // 2) * 112
        out.append(text("big", val, 40, cx, cy, SNOW, 1, "start", 1))
        out.append(text("mono5", lab, 10.5, cx + 1, cy + 24, MUTED, 1, "start", 1.4))
    out.append(f'<line x1="372" y1="40" x2="372" y2="{H - 40}" stroke="#2A3762"/>')
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y").lstrip("0").upper()
    out.append(text("mono5", "WEEKLY CONTRIBUTIONS  ·  SQUARE-ROOT HEIGHT", 10.5, X0, H - 22, MUTED, .8, "start", 1.2))
    out.append(text("mono5", f"REDRAWN DAILY BY GITHUB ACTIONS  ·  {stamp}", 10.5, X1, H - 22, MUTED, .8, "end", 1.2))

    defs = f'''<linearGradient id="panel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#111A3A"/><stop offset="1" stop-color="#0A1027"/></linearGradient>
<radialGradient id="corner" cx="1" cy="0" r="1"><stop offset="0" stop-color="#FF8A5B" stop-opacity=".16"/><stop offset="1" stop-color="#FF8A5B" stop-opacity="0"/></radialGradient>
<linearGradient id="edge" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FF8A5B"/><stop offset=".5" stop-color="#FF8A5B" stop-opacity=".35"/><stop offset="1" stop-color="#FF8A5B" stop-opacity="0"/></linearGradient>
<linearGradient id="ridge" x1="0" y1="{TOP}" x2="0" y2="{BASE}" gradientUnits="userSpaceOnUse">
<stop offset="0" stop-color="#FFF1E6"/><stop offset=".18" stop-color="#FFCDB4"/><stop offset=".4" stop-color="#B79BC4"/>
<stop offset=".7" stop-color="#46508A"/><stop offset="1" stop-color="#1C2452"/></linearGradient>'''
    title = (f"Last 12 months: {s['total']} contributions, longest streak {streaks(days)} days, "
             f"{s['repos']} public repositories, {s['prs']} pull requests")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{title}"><title>{title}</title><defs>{defs}</defs>{"".join(out)}</svg>')


if __name__ == "__main__":
    if "--demo" in sys.argv:
        stats, OUT = demo(), sys.argv[-1]
    else:
        stats = fetch(os.environ.get("GH_USER", "Deepanjal-s"), os.environ["GH_TOKEN"])
    svg = render(stats)
    with open(OUT, "w") as fh:
        fh.write(svg)
    print(f"wrote {OUT}: {stats['total']} contributions, {len(svg) // 1024} KB")
