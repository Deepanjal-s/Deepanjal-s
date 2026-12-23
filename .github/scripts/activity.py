#!/usr/bin/env python3
"""Draw the profile's activity panel: the last year of contributions as a mountain range.

Runs daily from .github/workflows/activity.yml with the workflow's GITHUB_TOKEN and writes
assets/activity-light.svg and assets/activity-dark.svg (the README picks one by GitHub theme).
Standard library only. Text is drawn from glyphs.json (Space Grotesk and Inter) so it looks the
same on every device.
Usage:  GH_TOKEN=... GH_USER=Deepanjal-s python3 activity.py [--demo OUTDIR]
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "..", "assets")
GLYPHS = json.load(open(os.path.join(HERE, "glyphs.json")))

THEMES = {
    "light": dict(panel="#FFFFFF", border="#E2E8F0", title="#0F172A", body="#475569", muted="#64748B",
                  rule="#E2E8F0", grid="#0F172A", grid_op=".06", top="#6366F1", top_op="0.85", base="#EEF2FF",
                  line="#4338CA", accent="#4F46E5", flame="#F59E0B"),
    "dark": dict(panel="#111827", border="#263043", title="#F1F5F9", body="#CBD5E1", muted="#94A3B8",
                 rule="#263043", grid="#FFFFFF", grid_op=".06", top="#A5B4FC", top_op="0.9", base="#1E1B4B",
                 line="#C7D2FE", accent="#A5B4FC", flame="#FBBF24"),
}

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
    return {"total": sum(n for _, n in days), "days": days, "repos": 22, "prs": 81}


# ---------------------------------------------------------------- text as outlines
def _g(font, c):
    g = GLYPHS[font]["glyphs"]
    return g.get(c, g["?"])


def text(font, s, size, x, y, fill, anchor="start", tracking=0.0):
    k = size / GLYPHS[font]["upem"]
    adv = [_g(font, c)[0] * k for c in s]
    w = sum(adv) + tracking * max(len(s) - 1, 0)
    if anchor == "middle":
        x -= w / 2
    elif anchor == "end":
        x -= w
    parts, cx = [], 0.0
    for c, a in zip(s, adv):
        d = _g(font, c)[1]
        if d:
            parts.append(f'<path transform="translate({cx / k:.0f} 0)" d="{d}"/>')
        cx += a + tracking
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.5f})" fill="{fill}">' + "".join(parts) + "</g>"


def width(font, s, size, tracking=0.0):
    return sum(_g(font, c)[0] for c in s) * size / GLYPHS[font]["upem"] + tracking * max(len(s) - 1, 0)


# ---------------------------------------------------------------- stats
def longest_streak(days):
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


def render(s, T):
    W, H = 1200, 340
    days = s["days"]
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    totals = [sum(n for _, n in w) for w in weeks]
    peak_i = max(range(len(totals)), key=lambda i: totals[i]) if totals else 0
    peak = max(totals) if totals else 0
    X0, X1, BASE, TOP = 410, 1150, 268, 92
    step = (X1 - X0) / max(len(totals) - 1, 1)
    # square-root heights: one huge week should not flatten the rest of the year
    scale = (BASE - TOP) / max(peak, 1) ** .5
    pts = [(X0 + i * step, BASE - t ** .5 * scale) for i, t in enumerate(totals)]

    out = [f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="18" fill="{T["panel"]}" '
           f'stroke="{T["border"]}" stroke-width="1.5"/>']
    for f in (.25, .5, .75, 1):
        gy = BASE - (BASE - TOP) * f
        out.append(f'<line x1="{X0}" y1="{gy:.1f}" x2="{X1}" y2="{gy:.1f}" stroke="{T["grid"]}" '
                   f'stroke-opacity="{T["grid_op"]}" stroke-dasharray="3 6"/>')
    if pts:
        out.append(f'<path d="{catmull(pts)} L{X1},{BASE} L{X0},{BASE} Z" fill="url(#ridge)"/>')
        out.append(f'<path d="{catmull(pts)}" fill="none" stroke="{T["line"]}" stroke-width="1.8"/>')
    out.append(f'<line x1="{X0}" y1="{BASE}" x2="{X1}" y2="{BASE}" stroke="{T["rule"]}" stroke-width="1.5"/>')
    last, last_x = None, -99.0
    for i, w in enumerate(weeks):
        m = dt.date.fromisoformat(w[0][0]).strftime("%b")
        x = X0 + i * step
        if m != last and i < len(weeks) - 2 and x - last_x > 36:
            last_x = x
            out.append(text("in500", m, 12.5, x, BASE + 24, T["muted"], "middle"))
        last = m
    if peak > 0:
        px, py = pts[peak_i]
        wk = dt.date.fromisoformat(weeks[peak_i][0][0]).strftime("%d %b").lstrip("0")
        label = f"Summit: {peak} contributions, week of {wk}"
        lw = width("sg500", label, 14)
        tx = min(max(px + 12, X0), X1 - lw)
        out.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{py - 34:.1f}" stroke="{T["title"]}" stroke-width="1.6"/>')
        out.append(f'<path d="M{px:.1f},{py - 34:.1f} L{px + 16:.1f},{py - 29:.1f} L{px:.1f},{py - 24:.1f} Z" fill="{T["flame"]}"/>')
        out.append(text("sg500", label, 14, tx, py - 44, T["accent"]))
    out.append(text("sg700", "Last 12 months", 18, 40, 58, T["title"]))
    stats = [("Contributions", f"{s['total']:,}"), ("Longest streak", f"{longest_streak(days)} days"),
             ("Public repos", str(s["repos"])), ("Pull requests", str(s["prs"]))]
    for k, (lab, val) in enumerate(stats):
        cx, cy = 40 + (k % 2) * 172, 136 + (k // 2) * 100
        out.append(text("sg700", val, 38 if len(val) < 8 else 30, cx, cy, T["title"]))
        out.append(text("in500", lab, 13.5, cx + 1, cy + 26, T["muted"]))
    out.append(f'<line x1="380" y1="36" x2="380" y2="{H - 36}" stroke="{T["rule"]}" stroke-width="1.2"/>')
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y").lstrip("0")
    out.append(text("in500", "Weekly contributions, square-root height", 12.5, X0, H - 24, T["muted"]))
    out.append(text("in500", f"Redrawn daily by a GitHub Action, {stamp}", 12.5, X1, H - 24, T["muted"], "end"))

    defs = (f'<linearGradient id="ridge" x1="0" y1="{TOP}" x2="0" y2="{BASE}" gradientUnits="userSpaceOnUse">'
            f'<stop offset="0" stop-color="{T["top"]}" stop-opacity="{T["top_op"]}"/>'
            f'<stop offset="1" stop-color="{T["base"]}" stop-opacity=".9"/></linearGradient>')
    title = (f"Last 12 months: {s['total']} contributions, longest streak {longest_streak(days)} days, "
             f"{s['repos']} public repositories, {s['prs']} pull requests")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{title}"><title>{title}</title><defs>{defs}</defs>{"".join(out)}</svg>')


if __name__ == "__main__":
    if "--demo" in sys.argv:
        stats, outdir = demo(), sys.argv[-1]
    else:
        stats, outdir = fetch(os.environ.get("GH_USER", "Deepanjal-s"), os.environ["GH_TOKEN"]), ASSETS
    for theme, T in THEMES.items():
        path = os.path.join(outdir, f"activity-{theme}.svg")
        with open(path, "w") as fh:
            fh.write(render(stats, T))
    print(f"wrote activity-light.svg and activity-dark.svg: {stats['total']} contributions")
