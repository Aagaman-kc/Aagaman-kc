#!/usr/bin/env python3
"""Generate Aagaman's profile artwork from live GitHub data.

Produces light and dark SVGs for the header, pulse stats, project cards and
link chips. Standard library only; safe to run from GitHub Actions.
"""

import json
import math
import os
import random
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

NPT = timezone(timedelta(hours=5, minutes=45))
LOGIN = os.environ.get("GITHUB_LOGIN", "Aagaman-kc")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(ROOT, "assets")

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"

THEMES = {
    "dark": {
        "bg": "#05070d",
        "bg1": "#081019",
        "bg2": "#0b1124",
        "card": "#080d17",
        "edge": "#1b2a3d",
        "text": "#e6edf6",
        "muted": "#8ba0b6",
        "faint": "#5a7186",
        "tile": "#101d2b",
        "deep": "#03050a",
        "open": "#3fb950",
        "glow1": "#0891b2",
        "glow2": "#7c3aed",
        "accents": ["#22d3ee", "#2dd4bf", "#818cf8", "#a78bfa", "#60a5fa", "#38bdf8"],
    },
    "light": {
        "bg": "#fbfdff",
        "bg1": "#eefbf9",
        "bg2": "#eef2ff",
        "card": "#ffffff",
        "edge": "#d3e3ec",
        "text": "#0b1220",
        "muted": "#51657a",
        "faint": "#8296a8",
        "tile": "#dcebf1",
        "deep": "#0b1220",
        "open": "#16a34a",
        "glow1": "#a5f3fc",
        "glow2": "#ddd6fe",
        "accents": ["#0891b2", "#0d9488", "#4f46e5", "#7c3aed", "#2563eb", "#0284c7"],
    },
}

RECENT_WEIGHTS = [1.0, 0.82, 0.67, 0.55, 0.45, 0.37, 0.3, 0.25]
LANG_LABEL = {
    "HCL": "Terraform",
    "Dockerfile": "Docker",
    "Jupyter Notebook": "Jupyter",
    "PLpgSQL": "SQL",
    "Makefile": "Make",
    "SCSS": "SCSS",
}


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(value):
    return f"{int(value):,}"


def mix(first, second, ratio):
    a = tuple(int(first[i : i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(second[i : i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(
        round(x + (y - x) * ratio) for x, y in zip(a, b)
    )


def css(theme, cycle_fill=False, cycle_stroke=False):
    p = THEMES[theme]
    accents = p["accents"]
    parts = [
        f".sans{{font-family:{SANS}}}",
        f".mono{{font-family:{MONO}}}",
        "@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}",
        "@keyframes fade{from{opacity:0}to{opacity:1}}",
        "@keyframes twinkle{0%,100%{opacity:.12}50%{opacity:.85}}",
        "@keyframes drift{0%{transform:translate(0,0)}50%{transform:translate(16px,-18px)}100%{transform:translate(0,0)}}",
        "@keyframes halo{0%{opacity:.6;transform:scale(1)}70%{opacity:0;transform:scale(2.8)}100%{opacity:0;transform:scale(2.8)}}",
        "@keyframes cyc{0%{opacity:0}6%{opacity:1}27%{opacity:1}34%{opacity:0}100%{opacity:0}}",
        "@keyframes grow{to{transform:scaleX(1)}}",
        ".r{opacity:0;animation:rise .9s cubic-bezier(.2,.7,.2,1) forwards}",
        ".f{opacity:0;animation:fade 1.2s ease forwards}",
        ".au{animation:drift 17s ease-in-out infinite}",
        ".halo{transform-box:fill-box;transform-origin:center;animation:halo 3.4s ease-out infinite}",
        ".w{opacity:0;animation:cyc 15s ease-in-out infinite}",
        ".grow{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow .9s cubic-bezier(.2,.7,.2,1) forwards}",
    ]
    if cycle_fill:
        stops = "".join(
            f"{round(i * 100 / len(accents), 2)}%{{fill:{color}}}"
            for i, color in enumerate(accents)
        )
        parts.append(f"@keyframes hue{{{stops}100%{{fill:{accents[0]}}}}}")
        for i in range(len(accents)):
            delay = (
                f";animation-delay:-{round(i * 72 / len(accents), 2)}s" if i else ""
            )
            parts.append(f".c{i}{{animation:hue 72s linear infinite{delay}}}")
    if cycle_stroke:
        stops = "".join(
            f"{round(i * 100 / len(accents), 2)}%{{stroke:{color}}}"
            for i, color in enumerate(accents)
        )
        parts.append(f"@keyframes hues{{{stops}100%{{stroke:{accents[0]}}}}}")
        for i in range(len(accents)):
            delay = (
                f";animation-delay:-{round(i * 72 / len(accents), 2)}s" if i else ""
            )
            parts.append(f".s{i}{{animation:hues 72s linear infinite{delay}}}")
    return "".join(parts)


def shell(theme, width, height, label, body, radius=18, extra_css=""):
    p = THEMES[theme]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(label)}">'
        f"<style>{css(theme, cycle_fill=True, cycle_stroke=True)}{extra_css}</style>"
        f"<defs>"
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{p["bg"]}"/>'
        f'<stop offset=".55" stop-color="{p["bg1"]}"/>'
        f'<stop offset="1" stop-color="{p["bg2"]}"/>'
        f"</linearGradient>"
        f'<linearGradient id="ink" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{p["accents"][0]}"/>'
        f'<stop offset=".5" stop-color="{p["accents"][1]}"/>'
        f'<stop offset="1" stop-color="{p["accents"][3]}"/>'
        f"</linearGradient>"
        f'<clipPath id="clip"><rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{radius}"/></clipPath>'
        f"</defs>"
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{radius}" fill="url(#bg)" stroke="{p["edge"]}"/>'
        f"{body}</svg>"
    )


def dot_pattern(theme, step=22, opacity=0.5):
    p = THEMES[theme]
    fill = p["faint"] if theme == "dark" else p["muted"]
    return (
        f'<defs><pattern id="dots" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
        f'<circle cx="1" cy="1" r="1" fill="{fill}" opacity=".28"/>'
        f"</pattern></defs>"
        f'<rect width="100%" height="100%" fill="url(#dots)" opacity="{opacity}"/>'
    )


QUERY = """query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes { stargazerCount }
    }
    recent: repositories(first: 8, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name
        pushedAt
        primaryLanguage { name }
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""

def parse_stats(data):
    user = data["user"]
    days = []
    for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            entries = day["contributionDays"] if isinstance(day, dict) else []
            for d in (day if isinstance(day, list) else [day]):
                entries.append({"date": d["date"], "count": d["contributionCount"]})
    # flatten safely
    all_days = []
    for w in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            all_days.append({"date": d["date"], "count": d["contributionCount"]})
    all_days.sort(key=lambda d: d["date"])
    current, longest = streaks(all_days)
    langs = recent_languages(user["recent"]["nodes"])
    return {
        "login": LOGIN,
        "followers": user["followers"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "stars": sum(n["stargazerCount"] for n in user["repositories"]["nodes"]),
        "contributions": user["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "current_streak": current,
        "longest_streak": longest,
        "days": all_days,
        "languages": langs,
    }


def streaks(days):
    today = datetime.now(NPT).date()
    entries = []
    for d in days:
        date = datetime.strptime(str(d["date"]), "%Y-%m-%d").date()
        if date > today:
            continue
        entries.append((date, d["count"]))
    current = 0
    started = False
    for date, count in reversed(entries):
        if not started and date == today and count == 0:
            continue
        started = True
        if count > 0:
            current += 1
        else:
            break
    longest = run = 0
    for _, count in entries:
        run = run + 1 if count > 0 else 0
        longest = max(longest, run)
    return current, longest


def recent_languages(nodes):
    acc = {}
    for i, repo in enumerate(nodes):
        edges = repo.get("languages", {}).get("edges", [])
        total = sum(edge["size"] for edge in edges) or 1
        weight = RECENT_WEIGHTS[min(i, len(RECENT_WEIGHTS) - 1)]
        for edge in edges:
            name = LANG_LABEL.get(edge["node"]["name"], edge["node"]["name"])
            acc[name] = acc.get(name, 0.0) + weight * edge["size"] / total
    ranked = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
    if not ranked:
        return []
    total_w = sum(w for _, w in ranked)
    out = []
    remaining = 100
    for i, (name, w) in enumerate(ranked):
        if i == len(ranked) - 1:
            pct = remaining
        else:
            pct = max(1, round(w / total_w * 100))
            remaining -= pct
        out.append({"name": name, "pct": pct})
    return out


def fetch_stats():
    payload = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode("utf-8")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": f"{LOGIN}-profile-pulse",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if "errors" in data:
        raise RuntimeError(data["errors"][0].get("message", "graphql error"))
    return parse_stats(data["data"])


def mock_stats():
    today = datetime.now(NPT).date()
    rng = random.Random(17)
    start = today - timedelta(days=83)
    counts = []
    for day in range(84):
        wave = 2.5 + 5.5 * math.sin(day / 9.0) ** 2
        week = day // 7
        ramp = 0.45 + week * 0.07
        count = int(rng.random() * wave * ramp * 2.4)
        if day % 7 in (5, 6):
            count = max(0, count - 2)
        counts.append(count)
    for idx in (11, 12, 33, 52, 53):
        counts[idx] = 0
    for idx in range(84 - 21, 84):
        if counts[idx] == 0:
            counts[idx] = 1 + idx % 5
    days = [
        {"date": (start + timedelta(days=i)).isoformat(), "count": c}
        for i, c in enumerate(counts)
    ]
    current, longest = streaks(days)
    return {
        "login": LOGIN,
        "followers": 4,
        "repos": 17,
        "stars": 6,
        "contributions": 642,
        "current_streak": current,
        "longest_streak": longest,
        "days": days,
        "languages": [
            {"name": "Python", "pct": 37},
            {"name": "JavaScript", "pct": 26},
            {"name": "Terraform", "pct": 21},
            {"name": "Docker", "pct": 16},
        ],
    }
def header_body(theme):
    p = THEMES[theme]
    acc = p["accents"]
    cx, cy = 664, 108
    r = 62
    rng = random.Random(9)
    parts = []
    # stars
    for _ in range(26):
        x = round(rng.uniform(30, 810), 1)
        y = round(rng.uniform(20, 200), 1)
        radius = round(rng.uniform(0.5, 1.8), 2)
        delay = round(rng.uniform(0, 6), 2)
        op = round(rng.uniform(0.2, 0.8), 2)
        parts.append(
            f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{p["muted"]}" '
            f'opacity="{op}" style="animation:twinkle 6s ease-in-out {delay}s infinite"/>'
        )
    # globe
    parts.append(f'<g opacity=".9">')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{p["faint"]}" stroke-width="1" opacity=".55"/>')
    for dy, rx, op_ in (( -34, 24, .35), ( -14, 44, .3), ( 0, r, .4), ( 14, 44, .3), ( 34, 24, .35)):
        lat_rx = int(math.sqrt(r**2 - dy**2))
        parts.append(
            f'<ellipse cx="{cx}" cy="{cy+dy}" rx="{lat_rx}" ry="5.5" fill="none" '
            f'stroke="{p["muted"]}" stroke-width="1" opacity="{op_}"/>'
        )
    # KTM marker
    parts.append(
        f'<g><circle cx="648" cy="86" r="3" fill="{p["open"]}"/>'
        f'<circle cx="648" cy="86" r="3" fill="{p["open"]}" class="halo"/>'
        f'<text x="648" y="74" text-anchor="middle" class="mono" font-size="7" '
        f'letter-spacing="1.6" fill="{p["muted"]}">KTM</text></g>'
    )
    # orbits + satellites
    for rot, orbit_rx, orbit_ry, sat_r, sat_c, sat_delay in [
        (-16, 102, 26, 3.2, 2, 0),
        (12, 124, 33, 2.4, 4, 1.5),
    ]:
        parts.append(f'<g transform="rotate({rot} {cx} {cy})">')
        parts.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{orbit_rx}" ry="{orbit_ry}" '
            f'fill="none" stroke="{acc[sat_c]}" stroke-opacity=".45" '
            f'stroke-dasharray="2 7" class="s{sat_c}"/>'
        )
        parts.append(
            f'<circle r="{sat_r}" fill="{acc[sat_c]}" class="c{sat_c}">'
            f'<animateMotion dur="{24 + sat_c * 5}s" repeatCount="infinite" '
            f'path="M {cx - orbit_rx},{cy} a {orbit_rx},{orbit_ry} 0 1,0 {orbit_rx * 2},0 '
            f'a {orbit_rx},{orbit_ry} 0 1,0 -{orbit_rx * 2},0"/>'
            f'</circle>'
        )
        parts.append(f'</g>')
    # eyebrow
    parts.append(
        f'<text x="48" y="62" class="mono" font-size="10" letter-spacing="3.2" '
        f'fill="{acc[1]}">CLOUD / DEVOPS / RELIABILITY</text>'
    )
    # name
    parts.append(
        f'<text x="46" y="118" class="sans" font-size="52" font-weight="700" '
        f'letter-spacing="-1.4" fill="url(#ink)">Aagaman K.C.</text>'
    )
    # cycling words
    parts.append(
        f'<text x="46" y="150" class="w sans" font-size="14.5" fill="{p["muted"]}" '
        f'style="animation-delay:0s">building infrastructure that ships itself.</text>'
    )
    parts.append(
        f'<text x="46" y="150" class="w sans" font-size="14.5" fill="{p["muted"]}" '
        f'style="animation-delay:5s">kubernetes · terraform · gitops, end to end.</text>'
    )
    parts.append(
        f'<text x="46" y="150" class="w sans" font-size="14.5" fill="{p["muted"]}" '
        f'style="animation-delay:10s">quiet systems. loud uptime.</text>'
    )
    # meta
    parts.append(
        f'<circle cx="52" cy="187" r="3" fill="{p["open"]}"/>'
    )
    parts.append(
        f'<text x="62" y="190" class="mono" font-size="8.6" letter-spacing="2" fill="{p["muted"]}">'
        f'KATHMANDU · UTC+05:45</text>'
    )
    parts.append(
        f'<text x="792" y="190" text-anchor="end" class="mono" font-size="8.6" '
        f'letter-spacing="2" fill="{p["muted"]}">OPEN TO CLOUD / DEVOPS / SRE</text>'
    )
    return "".join(parts)


PROJECTS = [
    {
        "key": "cloudforge",
        "index": "01",
        "kind": "PLATFORM",
        "name": "CloudForge",
        "desc": "self-service cloud deploys · gitops · reliability",
        "chips": ["FastAPI", "Kubernetes", "Terraform", "Argo CD"],
        "motif": "cube",
    },
    {
        "key": "taskflow",
        "index": "02",
        "kind": "FULL-STACK",
        "name": "TaskFlow",
        "desc": "full-stack app on aws · end-to-end delivery",
        "chips": ["AWS", "Docker", "Terraform", "Actions"],
        "motif": "flow",
    },
]


def chip_row(chips, x, y, p, accent):
    out = []
    cx = x
    for label in chips:
        cw = round(12 + len(label) * 5.3, 1)
        out.append(f'<rect x="{cx}" y="{y}" width="{cw}" height="16" rx="8" fill="{p["card"]}" stroke="{p["edge"]}"/>')
        out.append(
            f'<text x="{cx + cw/2}" y="{y + 11.5}" text-anchor="middle" '
            f'class="mono" font-size="8" fill="{p["muted"]}">{label}</text>'
        )
        cx += cw + 5
    return "".join(out)


def build_card(theme, project):
    p = THEMES[theme]
    acc = p["accents"]
    w, h = 410, 136
    accent = acc[1] if project["motif"] == "cube" else acc[3]
    body = [f'<g clip-path="url(#clip)">']
    body.append(dot_pattern(theme, step=18, opacity=0.6 if theme == "dark" else 0.7))
    # index label
    body.append(
        f'<text x="20" y="26" class="mono" font-size="8.6" letter-spacing="2.6" '
        f'fill="{accent}">{project["index"]} / {project["kind"]}</text>'
    )
    # name
    body.append(
        f'<text x="20" y="52" class="sans" font-size="20" font-weight="700" fill="{p["text"]}">{project["name"]}</text>'
    )
    # desc
    body.append(
        f'<text x="20" y="72" class="sans" font-size="10.4" fill="{p["muted"]}">{project["desc"]}</text>'
    )
    # chips: two rows of two
    body.append(chip_row(project["chips"][:2], 22, 90, p, accent))
    body.append(chip_row(project["chips"][2:], 22, 114, p, accent))
    # motif SVG (simple cube/flow placeholder rects with accent color)
    if project["motif"] == "cube":
        # simple 3d cube outline motif
        cx, cy = 330, 72
        A, B = 23, 12
        H = 20
        top = f"{cx},{cy-H} {cx+A},{cy+B-H} {cx},{cy+2*B-H} {cx-A},{cy+B-H}"
        left = f"{cx-A},{cy+B-H} {cx},{cy+2*B-H} {cx},{cy+2*B} {cx-A},{cy+B}"
        right = f"{cx},{cy+2*B-H} {cx+A},{cy+B-H} {cx+A},{cy+B} {cx},{cy+2*B}"
        body.append(f'<polygon points="{left}" fill="{mix(acc[1], p["card"], .55)}"/>')
        body.append(f'<polygon points="{right}" fill="{mix(acc[1], "#000000" if theme == "dark" else p["deep"], .38)}"/>')
        body.append(f'<polygon points="{top}" fill="{acc[1]}" class="c1"/>')
        # small orbit + satellite
        body.append(
            f'<circle cx="330" cy="96" r="2.6" fill="{acc[3]}" class="c3">'
            f'<animateMotion dur="18s" repeatCount="infinite" '
            f'path="M 268,96 a 62,20 0 1,0 124,0 a 62,20 0 1,0 -124,0"/>'
            f'</circle>'
        )
    else:
        # flow motif: three parallel bezier paths with moving dots
        colors = [acc[0], acc[3], acc[1]]
        for idx, color in enumerate(colors):
            y = 44 + idx * 18
            # spine
            body.append(
                f'<path d="M 298,{y} C 334,{y} 320,{y+16} 356,{y+16} '
                f' C 380,{y+24} 398,{y+24}" fill="none" stroke="{color}" '
                f'stroke-width="1.2" opacity=".5"/>'
            )
            # moving dot
            body.append(
                f'<circle cx="298" cy="{y+8}" r="3" fill="{color}" '
                f'style="animation:drift 9s ease-in-out {idx*3}s infinite"/>'
            )
            # end dot
            body.append(
                f'<circle cx="398" cy="{y+8}" r="3" fill="{color}"/>'
            )
    body.append(f'</g>')
    return shell(theme, w, h, f"{project['name']} — {project['desc'][:30]}", "".join(body), radius=14)


def build_pulse(theme, stats):
    p = THEMES[theme]
    acc = p["accents"]
    w, h = 840, 316
    today = datetime.now(NPT).date()
    days = stats["days"][-84:]
    counts = [d["count"] for d in days]
    peak = max(1, max(counts))
    ox, oy = 180, 124
    ax, ay = 17.0, 8.6
    parts = []
    # title + date
    parts.append(f'<text x="28" y="38" class="sans" font-size="11" letter-spacing="3" fill="{acc[1]}">GITHUB PULSE</text>')
    parts.append(f'<text x="812" y="38" text-anchor="end" class="mono" font-size="8.6" letter-spacing="2" fill="{p["faint"]}">SYNCED {today.strftime("%Y.%m.%d")}</text>')
    # divider
    parts.append(f'<line x1="436" y1="60" x2="436" y2="292" stroke="{p["edge"]}" stroke-width="1"/>')
    # left skyline simple contribution blocks
    for i in range(84):
        col, row = i // 7, i % 7
        count = counts[i]
        value = math.log1p(count) / math.log1p(peak) if count else 0.0
        if value < 0.34:
            base = acc[1]
        elif value < 0.67:
            base = acc[0]
        elif value < 0.85:
            base = acc[4]
        else:
            base = acc[3]
        x = ox + (col - row) * ax
        y = oy + (col + row) * ay - (value * 30 if count else 0)
        parts.append(f'<rect x="{x}" y="{y}" width="{ax}" height="{value*30 if count else 0}" fill="{base}" rx="2"/>')
    # right stats
    parts.append(f'<text x="460" y="96" class="mono" font-size="8.4" letter-spacing="2.2" fill="{p["muted"]}">CURRENT STREAK</text>')
    parts.append(f'<text x="460" y="130" class="sans" font-size="30" font-weight="700" fill="{p["text"]}">{fmt(stats["current_streak"])}</text>')
    parts.append(f'<text x="460" y="135" class="mono" font-size="9" fill="{p["faint"]}">days</text>')
    parts.append(f'<text x="646" y="96" class="mono" font-size="8.4" letter-spacing="2.2" fill="{p["muted"]}">LONGEST STREAK</text>')
    parts.append(f'<text x="646" y="130" class="sans" font-size="30" font-weight="700" fill="{p["text"]}">{fmt(stats["longest_streak"])}</text>')
    parts.append(f'<text x="460" y="162" class="mono" font-size="8.4" letter-spacing="2.2" fill="{p["muted"]}">CONTRIBUTIONS · YEAR</text>')
    parts.append(f'<text x="460" y="196" class="sans" font-size="30" font-weight="700" fill="{p["text"]}">{fmt(stats["contributions"])}</text>')
    parts.append(f'<text x="646" y="162" class="mono" font-size="8.4" letter-spacing="2.2" fill="{p["muted"]}">FOLLOWERS</text>')
    parts.append(f'<text x="646" y="196" class="sans" font-size="30" font-weight="700" fill="{p["text"]}">{fmt(stats["followers"])}</text>')
    # language bar
    parts.append(f'<text x="460" y="232" class="mono" font-size="8.6" letter-spacing="1.5" fill="{acc[1]}">RECENTLY SHIPPING</text>')
    parts.append(f'<rect x="460" y="242" width="356" height="8" fill="#333" opacity=".4"/>')
    lang = stats["languages"][:4]
    if lang:
        total_pct = sum(s["pct"] for s in lang) or 100
        cursor = 460
        gap = 3
        usable = 356 - gap * (len(lang) - 1)
        for i, s in enumerate(lang):
            seg_w = round(usable * s["pct"] / total_pct, 1)
            parts.append(f'<rect x="{round(cursor,1)}" y="242" width="{seg_w}" height="8" fill="{acc[i%4]}" opacity=".8"/>')
            parts.append(f'<text x="{round(cursor+seg_w/2+5,1)}" y="254" class="sans" font-size="9" fill="{p["muted"]}">{s["name"]}</text>')
            parts.append(f'<text x="{round(cursor+seg_w-5,1)}" y="254" class="mono" font-size="9" fill="{p["faint"]}" text-anchor="end">{s["pct"]}%</text>')
            cursor += seg_w + gap
    # bottom line
    parts.append(f'<line x1="460" y1="270" x2="812" y2="270" stroke="{p["edge"]}" stroke-width="1"/>')
    return "".join(parts)


def main():
    os.makedirs(ASSET_DIR, exist_ok=True)
    if "--mock" in sys.argv or not TOKEN:
        stats = mock_stats()
    else:
        try:
            stats = fetch_stats()
        except Exception as exc:
            print(f"live fetch failed ({exc}); using mock data", file=sys.stderr)
            stats = mock_stats()
    for theme in ("dark", "light"):
        with open(os.path.join(ASSET_DIR, f"header-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(header_body(theme))
        with open(os.path.join(ASSET_DIR, f"pulse-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(build_pulse(theme, stats))
        with open(os.path.join(ASSET_DIR, f"cloudforge-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(build_card(theme, PROJECTS[0]))
        with open(os.path.join(ASSET_DIR, f"taskflow-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(build_card(theme, PROJECTS[1]))
    print("profile assets generated")

if __name__ == "__main__":
    main()
