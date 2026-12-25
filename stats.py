"""Render stats.svg from public default branches. Run from the repository root."""
import json
import os
import re
from collections import Counter
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

OWNER = "Thakur0023"


def fetch(path):
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.getenv("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request("https://api.github.com" + path, headers=headers), timeout=30) as response:
        return json.load(response), response.headers.get("Link", "")


def count_commits(name):
    # One item per page makes the last page number the commit count.
    try:
        commits, links = fetch(f"/repos/{OWNER}/{quote(name, safe='')}/commits?per_page=1")
    except HTTPError as error:
        if error.code == 409 and b"Git Repository is empty" in error.read():
            return 0
        raise
    last = re.search(r'<[^>]*[?&]page=(\d+)[^>]*>; rel="last"', links)
    if last:
        return int(last[1])
    if 'rel="next"' in links:
        raise ValueError("Missing last page for " + name)
    return len(commits)


def projects():
    page = 1
    while True:
        repos, links = fetch(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        for repo in repos:
            name = repo["name"]
            if not repo["private"] and name.lower() != OWNER.lower():
                yield name, repo["language"] or "Other", count_commits(name)
        if 'rel="next"' not in links:
            return
        page += 1


def render(rows):
    rows = sorted(rows, key=lambda r: (-r[2], r[0].lower()))
    total = sum(n for _, _, n in rows)
    languages = Counter(lang for _, lang, _ in rows)
    colors = ["#ff304e", "#ffadb4", "#bc6887"]
    segments = sorted(languages.items(), key=lambda item: (-item[1], item[0]))
    if len(segments) > 2:
        segments = segments[:2] + [("Rest", sum(n for _, n in segments[2:]))]
    heading = "TOP 5 BY COMMITS" if len(rows) > 5 else "COMMITS BY PROJECT"
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="246" viewBox="0 0 960 246" font-family="Arial,Helvetica,sans-serif" fill="#fff6f7"><defs><linearGradient id="red" x2="0.7" y2="1"><stop stop-color="#ff6372"/><stop offset="1" stop-color="#df092e"/></linearGradient><linearGradient id="bg" x2="1" y2="0.3"><stop stop-color="#210e16"/><stop offset=".65" stop-color="#0b0b12"/><stop offset="1" stop-color="#160b12"/></linearGradient></defs><rect x="1" y="1" width="958" height="244" rx="18" stroke="#61202f" fill="url(#bg)"/><path d="M446 25V221" stroke="#562030"/><g font-size="16" fill="#ff6376" font-weight="bold" letter-spacing="2"><text x="32" y="40">GITHUB  /  PUBLIC REPOS</text><text x="480" y="40">{heading}</text></g>
<g font-weight="bold" font-size="56"><text x="32" y="110">{len(rows)}</text><text x="232" y="110">{total:,}</text></g>
<g font-size="19" fill="#e4dadd"><text x="32" y="139">Public projects</text><text x="232" y="139">Total commits</text></g>
''']
    x = 32
    for i, (language, count) in enumerate(segments):
        width = 378 * count / len(rows)
        anchor = 32 + i * 378 / len(segments)
        label = f"{language[:8]} · {count}"
        svg.append(f'<rect x="{x:.1f}" y="170" width="{max(1,width-4):.1f}" height="10" rx="5" fill="{colors[i]}"/>')
        svg.append(f'<circle cx="{anchor+6}" cy="208" r="6" fill="{colors[i]}"/>')
        svg.append(f'<text x="{anchor+18}" y="214" font-size="{15 if len(segments)>2 else 18}">{escape(label)}</text>')
        x += width

    aliases = {"RideShare-Application": "RideShare Android",
               "Student-Management-System": "Student Management"}
    for i, (name, _, n) in enumerate(rows[:5]):
        label = aliases.get(name, name.replace("-", " "))
        if len(label) > 18:
            label = label[:17] + "…"
        width = max(3, 184 * n / rows[0][2]) if n else 0
        svg.append(f'''<g transform="translate(480,{76+34*i})" font-size="18">
<text>{escape(label)}</text>
<rect x="196" y="-11" width="184" height="10" rx="5" fill="#321823"/>
<rect x="196" y="-11" width="{width:.1f}" height="10" rx="5" fill="url(#red)"/>
<text x="446" text-anchor="end" font-weight="bold">{n:,}</text></g>''')
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    Path("stats.svg").write_text(render(projects()), encoding="utf-8")
