#!/usr/bin/env python3
"""Generate the data cards used in this profile README.

Pulls live data from the GitHub GraphQL API for the profile owner and writes
four SVG cards into assets/. Run it locally with a token:

    GITHUB_TOKEN=ghp_xxx python scripts/generate_cards.py

The token only needs public read access. Re-run it whenever the numbers
should be refreshed, then commit the regenerated SVGs in assets/.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USERNAME = "victoriaabah120-cloud"
API = "https://api.github.com/graphql"
ASSETS = Path(__file__).resolve().parent.parent / "assets"

INK = "#0B1220"
PANEL = "#101A2B"
BORDER = "#22314B"
GOLD = "#E8B33C"
TEXT = "#E6EDF7"
MUTED = "#8FA1BC"
TRACK = "#1B2940"
FONT = "'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 25) { edges { size node { name color } } }
      }
    }
  }
}
"""


def fetch(login: str, token: str) -> dict:
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        API,
        data=body,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-cards",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        payload = json.load(resp)
    if "errors" in payload:
        raise RuntimeError(payload["errors"])
    return payload["data"]["user"]


def streaks(days: list[dict]) -> tuple[int, int]:
    """Return (current streak, longest streak) in days."""
    longest = run = 0
    for day in days:
        if day["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    # A day with no activity yet today should not break yesterday's streak.
    tail = list(days)
    if tail and tail[-1]["contributionCount"] == 0:
        tail.pop()
    current = 0
    for day in reversed(tail):
        if day["contributionCount"] > 0:
            current += 1
        else:
            break
    return current, longest


def card_open(title: str, subtitle: str = "") -> list[str]:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="620" height="230" viewBox="0 0 620 230" '
        'role="img" aria-label="' + title + '">',
        f'<rect x="0.5" y="0.5" width="619" height="229" rx="18" fill="{PANEL}" stroke="{BORDER}"/>',
        f'<text x="32" y="42" font-family="{FONT}" font-size="12.5" font-weight="700" '
        f'letter-spacing="3" fill="{GOLD}">{title}</text>',
        f'<rect x="32" y="53" width="30" height="3" rx="1.5" fill="{GOLD}"/>',
    ]
    if subtitle:
        parts.append(
            f'<text x="588" y="42" text-anchor="end" font-family="{FONT}" font-size="11.5" '
            f'letter-spacing="1.4" fill="{MUTED}">{subtitle}</text>'
        )
    return parts


def overview_card(total_contrib: int, repos: int, current: int, longest: int) -> str:
    stats = [
        (f"{total_contrib}", "CONTRIBUTIONS", "LAST 12 MONTHS"),
        (f"{repos}", "PUBLIC", "REPOSITORIES"),
        (f"{longest}", "DAY", "LONGEST STREAK"),
    ]
    parts = card_open("OVERVIEW", "LIVE FROM GITHUB")
    for i, (value, label, sub) in enumerate(stats):
        cx = 120 + i * 190
        parts.append(
            f'<text x="{cx}" y="122" text-anchor="middle" font-family="{FONT}" font-size="42" '
            f'font-weight="700" fill="{TEXT}">{value}</text>'
        )
        parts.append(
            f'<text x="{cx}" y="152" text-anchor="middle" font-family="{FONT}" font-size="11.5" '
            f'font-weight="600" letter-spacing="2" fill="{GOLD}">{label}</text>'
        )
        parts.append(
            f'<text x="{cx}" y="170" text-anchor="middle" font-family="{FONT}" font-size="11.5" '
            f'letter-spacing="1.4" fill="{MUTED}">{sub}</text>'
        )
        if i < 2:
            parts.append(
                f'<line x1="{cx + 95}" y1="100" x2="{cx + 95}" y2="176" stroke="{BORDER}"/>'
            )
    parts.append(
        f'<text x="32" y="205" font-family="{FONT}" font-size="11.5" fill="{MUTED}">'
        f'Current streak: {current} day{"s" if current != 1 else ""}  ·  '
        f'counted across public and private contributions</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def languages_card(langs: list[tuple[str, int, str]]) -> str:
    total = sum(size for _, size, _ in langs) or 1
    parts = card_open("TECHNICAL SKILLS", "BY TRACKED BYTES")
    rows = langs[:5]
    y = 84
    for i, (name, size, _color) in enumerate(rows):
        share = 100 * size / total
        width = max(6.0, 552 * share / 100)
        opacity = round(1 - i * 0.16, 2)
        parts.append(
            f'<text x="32" y="{y}" font-family="{FONT}" font-size="13" font-weight="600" '
            f'fill="{TEXT}">{name}</text>'
        )
        parts.append(
            f'<text x="588" y="{y}" text-anchor="end" font-family="{FONT}" font-size="12.5" '
            f'fill="{MUTED}">{share:.1f}%</text>'
        )
        parts.append(f'<rect x="32" y="{y + 7}" width="552" height="6" rx="3" fill="{TRACK}"/>')
        parts.append(
            f'<rect x="32" y="{y + 7}" width="{width:.1f}" height="6" rx="3" fill="{GOLD}" '
            f'opacity="{opacity}"/>'
        )
        y += 27
    parts.append("</svg>")
    return "\n".join(parts)


def activity_card(days: list[dict]) -> str:
    window = days[-30:]
    values = [d["contributionCount"] for d in window]
    peak = max(values) or 1
    total = sum(values)
    parts = card_open("LIVE ACTIVITY", f"LAST 30 DAYS · {total} CONTRIBUTIONS")
    base = 182.0
    top = 92.0
    step = 552 / len(window)
    bar_w = step - 7
    for i, value in enumerate(values):
        x = 32 + i * step
        height = max(2.0, (value / peak) * (base - top))
        y = base - height
        if value == 0:
            parts.append(
                f'<rect x="{x:.1f}" y="{base - 2}" width="{bar_w:.1f}" height="2" rx="1" '
                f'fill="{TRACK}"/>'
            )
        else:
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{height:.1f}" '
                f'rx="3" fill="{GOLD}" opacity="{0.45 + 0.55 * value / peak:.2f}"/>'
            )
    parts.append(f'<line x1="32" y1="{base}" x2="584" y2="{base}" stroke="{BORDER}"/>')
    first = datetime.strptime(window[0]["date"], "%Y-%m-%d")
    last = datetime.strptime(window[-1]["date"], "%Y-%m-%d")
    parts.append(
        f'<text x="32" y="202" font-family="{FONT}" font-size="11" fill="{MUTED}">'
        f'{first.strftime("%b %-d") if os.name != "nt" else first.strftime("%b %d")}</text>'
    )
    parts.append(
        f'<text x="584" y="202" text-anchor="end" font-family="{FONT}" font-size="11" '
        f'fill="{MUTED}">'
        f'{last.strftime("%b %-d") if os.name != "nt" else last.strftime("%b %d")}</text>'
    )
    parts.append(
        f'<text x="308" y="202" text-anchor="middle" font-family="{FONT}" font-size="11" '
        f'fill="{MUTED}">peak day: {peak}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def rhythm_card(days: list[dict]) -> str:
    labels = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    totals = [0] * 7
    for day in days:
        d = datetime.strptime(day["date"], "%Y-%m-%d").weekday()
        totals[d] += day["contributionCount"]
    peak = max(totals) or 1
    parts = card_open("WORK RHYTHM", "CONTRIBUTIONS BY WEEKDAY")
    base = 182.0
    top = 92.0
    slot = 552 / 7
    bar_w = 44.0
    for i, value in enumerate(totals):
        cx = 32 + slot * i + slot / 2
        height = max(3.0, (value / peak) * (base - top))
        y = base - height
        busiest = value == peak
        bar_fill = GOLD if busiest else "#2C3E5C"
        parts.append(
            f'<rect x="{cx - bar_w / 2:.1f}" y="{y:.1f}" width="{bar_w}" height="{height:.1f}" '
            f'rx="4" fill="{bar_fill}"/>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{y - 7:.1f}" text-anchor="middle" font-family="{FONT}" '
            f'font-size="11" font-weight="600" fill="{TEXT if busiest else MUTED}">{value}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="202" text-anchor="middle" font-family="{FONT}" font-size="10.5" '
            f'letter-spacing="1.2" fill="{MUTED}">{labels[i]}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("No GITHUB_TOKEN set; keeping existing cards.", file=sys.stderr)
        return 0

    try:
        user = fetch(USERNAME, token)
    except (urllib.error.URLError, RuntimeError, TimeoutError) as exc:
        print(f"Could not fetch GitHub data, keeping existing cards: {exc}", file=sys.stderr)
        return 0

    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [d for week in calendar["weeks"] for d in week["contributionDays"]]
    current, longest = streaks(days)

    languages: dict[str, int] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            languages[name] = languages.get(name, 0) + edge["size"]
    ranked = sorted(languages.items(), key=lambda item: -item[1])
    langs = [(name, size, "") for name, size in ranked]

    ASSETS.mkdir(parents=True, exist_ok=True)
    outputs = {
        "card-overview.svg": overview_card(
            calendar["totalContributions"], user["repositories"]["totalCount"], current, longest
        ),
        "card-languages.svg": languages_card(langs),
        "card-activity.svg": activity_card(days),
        "card-rhythm.svg": rhythm_card(days),
    }
    for name, svg in outputs.items():
        (ASSETS / name).write_text(svg + "\n", encoding="utf-8")
        print(f"wrote assets/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
