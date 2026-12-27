"""Draw the profile's stat cards (light and dark SVG) from the GitHub GraphQL API."""
import json
import os
import urllib.request
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

USER = "tapatiroy2718"
OUT = Path(__file__).resolve().parent.parent / "assets"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"

THEMES = {
    "light": dict(bg="#ffffff", line="#d0d7de", ink="#1f2328", soft="#57606a", dot="#0969da",
                  heat=["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]),
    "dark": dict(bg="#0d1117", line="#30363d", ink="#e6edf3", soft="#8b949e", dot="#58a6ff",
                 heat=["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]),
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes { stargazerCount primaryLanguage { name color } }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
  }
}"""


def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json", "User-Agent": USER},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise SystemExit(payload["errors"])
    return payload["data"]["user"]


def text(x, y, value, fill, size=14, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{fill}">{escape(str(value))}</text>')


def card(width, height, title, body, t):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="{FONT}" role="img" aria-label="{escape(title)}">'
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
            f'fill="{t["bg"]}" stroke="{t["line"]}"/>'
            + text(24, 38, title, t["ink"], 16, 600) + "".join(body) + "</svg>\n")


def overview(user, t):
    activity = user["contributionsCollection"]
    rows = [
        ("Public repositories", user["repositories"]["totalCount"]),
        ("Stars earned", sum(r["stargazerCount"] for r in user["repositories"]["nodes"])),
        ("Commits (last 12 months)", activity["totalCommitContributions"]),
        ("Contributions (last 12 months)", activity["contributionCalendar"]["totalContributions"]),
        ("Followers", user["followers"]["totalCount"]),
    ]
    body = []
    for i, (label, value) in enumerate(rows):
        y = 78 + i * 30
        body += [f'<circle cx="30" cy="{y - 5}" r="4" fill="{t["dot"]}"/>',
                 text(44, y, label, t["soft"]),
                 text(376, y, f"{value:,}", t["ink"], weight=600, anchor="end")]
    return card(400, 220, "GitHub at a glance", body, t)


def languages(user, t):
    colours, counts = {}, Counter()
    for repo in user["repositories"]["nodes"]:
        if repo["primaryLanguage"]:
            name = repo["primaryLanguage"]["name"]
            counts[name] += 1
            colours[name] = repo["primaryLanguage"]["color"] or "#8b949e"
    top = counts.most_common(5)
    biggest = top[0][1] if top else 1
    body = []
    for i, (name, count) in enumerate(top):
        y = 78 + i * 30
        body += [text(24, y, name, t["soft"]),
                 f'<rect x="160" y="{y - 10}" width="180" height="10" rx="5" fill="{t["heat"][0]}"/>',
                 f'<rect x="160" y="{y - 10}" width="{180 * count / biggest:.1f}" height="10" rx="5" fill="{colours[name]}"/>',
                 text(376, y, count, t["ink"], weight=600, anchor="end")]
    return card(400, 220, "Main language, by repository", body, t)


def activity(user, t):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    body = [text(816, 38, f'{calendar["totalContributions"]:,} contributions', t["soft"], 13, anchor="end")]
    shown, last_label = None, -9
    for w, week in enumerate(calendar["weeks"]):
        x = 24 + w * 15
        month = date.fromisoformat(week["contributionDays"][0]["date"]).strftime("%b")
        if month != shown:
            if w - last_label >= 3 and w < 51:
                body.append(text(x, 64, month, t["soft"], 11))
                last_label = w
            shown = month
        for day in week["contributionDays"]:
            fill = t["heat"][LEVELS.index(day["contributionLevel"])]
            body.append(f'<rect x="{x}" y="{74 + day["weekday"] * 15}" width="12" height="12" rx="2" fill="{fill}">'
                        f'<title>{day["date"]}: {day["contributionCount"]}</title></rect>')
    return card(840, 196, "Contribution activity, last 12 months", body, t)


if __name__ == "__main__":
    data = fetch()
    OUT.mkdir(exist_ok=True)
    for theme, palette in THEMES.items():
        for name, draw in (("overview", overview), ("languages", languages), ("activity", activity)):
            (OUT / f"{name}-{theme}.svg").write_text(draw(data, palette), encoding="utf-8")
