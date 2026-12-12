#!/usr/bin/env python3
"""Generate Aagaman's profile artwork - minimal creative theme.

Focuses on: excellent project cards (CloudForge/TaskFlow),
minimal header/pulse, light/dark adaptive. Standard library only.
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

# A unique, warm palette inspired by sunrise over the Himalayas
# and coded-in energy. Personal to Aagaman K.C.
THEMES = {
    "dark": {
        "bg": "#0e1117",
        "bg1": "#1e223b",
        "bg2": "#2d1b4e",
        "card": "#161b2e",
        "edge": "#3a4a6e",
        "text": "#e4e6eb",
        "muted": "#787c8e",
        "faint": "#575d75",
        "tile": "#1a223b",
        "deep": "#0d1117",
        "open": "#f9a8d4",   # sunrise pink accent
        "glow1": "#fb923c",  # warm orange
        "glow2": "#a855f7",  # vibrant purple
        "accents": ["#fb923c", "#a855f7", "#e94dae", "#fb7130", "#fcd34d", "#f87171"],
    },
    "light": {
        "bg": "#f8f9fa",
        "bg1": "#e0e7ff",
        "bg2": "#fde3f9",
        "card": "#ffffff",
        "edge": "#e2e8f0",
        "text": "#1e293b",
        "muted": "#64748b",
        "faint": "#94a3b8",
        "tile": "#f1f5f9",
        "deep": "#0f172a",
        "open": "#0891b2",
        "glow1": "#14b8a6",
        "glow2": "#8b5cf6",
        "accents": ["#14b8a6", "#8b5cf6", "#ec4899", "#f97316", "#fcd34d", "#10b981"],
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
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * ratio) for x, y in zip(a, b))


def css(theme, cycle_fill=False, cycle_stroke=False):
    p = THEMES[theme]
    accents = p["accents"]
    parts = [
        f".sans{{font-family:{SANS}}}",
        f".mono{{font-family:{MONO}}}",
        "@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}",
        "@keyframes fade{from{opacity:0}to{opacity:1}}",
        "@keyframes twinkle{0%,100%{opacity:.12}50%{opacity:.85}}",
        "@keyframes drift{0%{transform:translate(0,0)}50%{transform:translate(16px,-18px)}100%{transform:translate(0,0)}}",
        "@keyframes halo{0%{opacity:.6;transform:scale(1)}70%{opacity:0;transform:scale(3)}100%{opacity:0;transform:scale(3)}}",
        "@keyframes cyc{0%{opacity:0}6%{opacity:1}27%{opacity:1}34%{opacity:0}100%{opacity:0}}",
        "@keyframes grow{to{transform:scaleX(1)}}",
        ".r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) forwards}",
        ".f{opacity:0;animation:fade 1s ease forwards}",
        ".au{animation:drift 17s ease-in-out infinite}",
        ".halo{transform-box:fill-box;transform-origin:center;animation:halo 3s ease-out infinite}",
        ".w{opacity:0;animation:cyc 14s ease-in-out infinite}",
        ".grow{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) forwards}",
    ]
    if cycle_fill:
        stops = "".join(
            f"{round(i * 100 / len(accents), 2)}%{{fill:{color}}}"
            for i, color in enumerate(accents)
        )
        parts.append(f"@keyframes hue{{{stops}100%{{fill:{accents[0]}}}}}")
        for i in range(len(accents)):
            delay = f";animation-delay:-{round(i * 72 / len(accents), 2)}s" if i else ""
            parts.append(f".c{i}{{animation:hue 72s linear infinite{delay}}}")
    if cycle_stroke:
        stops = "".join(
            f"{round(i * 100 / len(accents), 2)}%{{stroke:{color}}}"
            for i, color in enumerate(accents)
        )
        parts.append(f"@keyframes hues{{{stops}100%{{stroke:{accents[0]}}}}}")
        for i in range(len(accents)):
            delay = f";animation-delay:-{round(i * 72 / len(accents), 2)}s" if i else ""
            parts.append(f".s{i}{{animation:hues 72s linear infinite{delay}}}")
    return "".join(parts)


def shell(theme, width, height, label, body, radius=12, extra_css=""):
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


def dot_pattern(theme, step=20, opacity=0.5):
    p = THEMES[theme]
    return (
        f'<pattern id="pdot" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
        f'<circle cx="1" cy="1" r="1" fill="{p["faint"]}" opacity=".28"/>'
        f"</pattern>"
        f'<rect width="100%" height="100%" fill="url(#pdot)" opacity="{opacity}"/>'
    )


# ── Project cards (the star element) ─────────────────────────────────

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
        cw = round(10 + len(label) * 5.0, 1)
        out.append(
            f'<rect x="{cx}" y="{y}" width="{cw}" height="13" rx="5" fill="{p["card"]}" stroke="{p["edge"]}"/>'
        )
        out.append(
            f'<text x="{cx + cw/2}" y="{y + 9}" text-anchor="middle" '
            f'class="mono" font-size="7.5" fill="{p["muted"]}">{label}</text>'
        )
        cx += cw + 3
    return "".join(out)


def motif_cube(theme, acc, cx, cy):
    """Draw an abstract 3D cube motif."""
    A, B = 22, 11
    H = 18
    top = f"{cx},{cy-H} {cx+A},{cy+B-H} {cx},{cy+2*B-H} {cx-A},{cy+B-H}"
    left = f"{cx-A},{cy+B-H} {cx},{cy+2*B-H} {cx},{cy+2*B} {cx-A},{cy+B}"
    right = f"{cx},{cy+2*B-H} {cx+A},{cy+B-H} {cx+A},{cy+B} {cx},{cy+2*B}"
    # three faces with subtle shading
    body = []
    body.append(f'<polygon points="{left}" fill="{mix(acc[1], THEMES[theme]["card"], .55)}"/>')
    body.append(f'<polygon points="{right}" fill="{mix(acc[1], "#0a0f1a" if theme == "dark" else THEMES[theme]["deep"], .35)}"/>')
    body.append(f'<polygon points="{top}" fill="{acc[1]}" class="c1"/>')
    # small orbit dot above
    body.append(
        f'<circle cx="{cx}" cy="{cy - 30}" r="2" fill="{acc[3]}" class="c3">'
        f'<animateMotion dur="22s" repeatCount="infinite" '
        f'path="M {cx-60},{cy-30} a 50,15 0 1,0 100,0 a 50,15 0 1,0 -100,0"/>'
        f'</circle>'
    )
    return "".join(body)


def motif_flow(theme, acc, cx, cy):
    """Draw flowing pipeline motif."""
    colors = [acc[0], acc[3], acc[1]]
    parts = []
    for idx, color in enumerate(colors):
        y = 40 + idx * 16
        parts.append(
            f'<path d="M 296,{y} C 332,{y} 320,{y+12} 356,{y+12} '
            f' C 380,{y+20} 398,{y+20}" fill="none" stroke="{color}" '
            f'stroke-width="1" opacity=".5"/>'
        )
        parts.append(
            f'<circle cx="296" cy="{y+6}" r="2.5" fill="{color}" '
            f'style="animation:drift 8s ease-in-out {idx*2}s infinite"/>'
        )
        parts.append(f'<circle cx="398" cy="{y+6}" r="2.5" fill="{color}"/>')
    return "".join(parts)


def build_card(theme, project):
    p = THEMES[theme]
    acc = p["accents"]
    w, h = 410, 132
    accent = acc[1] if project["motif"] == "cube" else acc[3]
    body = [f'<g clip-path="url(#clip)">']
    body.append(dot_pattern(theme, step=16, opacity=0.55 if theme == "dark" else 0.65))
    # index label
    body.append(
        f'<text x="20" y="22" class="mono" font-size="8" letter-spacing="2.4" '
        f'fill="{accent}">{project["index"]} / {project["kind"]}</text>'
    )
    # name
    body.append(
        f'<text x="20" y="48" class="sans" font-size="18" font-weight="600" fill="{p["text]}">{project["name"]}</text>'
    )
    # desc
    body.append(
        f'<text x="20" y="68" class="sans" font-size="9.5" fill="{p["muted]}">{project["desc"]}</text>'
    )
    # chips: two rows of two
    body.append(chip_row(project["chips"][:2], 22, 84, p, accent))
    body.append(chip_row(project["chips"][2:], 22, 106, p, accent))
    # motif
    cx, cy = 330, 70
    if project["motif"] == "cube":
        body.append(motif_cube(theme, acc, cx, cy))
    else:
        body.append(motif_flow(theme, acc, cx, cy))
    body.append(f'</g>')
    return shell(theme, w, h, project["name"], "".join(body), radius=12)


# ── Pulse (compact stats bar) ─────────────────────────────────────────


def build_pulse(theme, stats):
    p = THEMES[theme]
    acc = p["accents"]
    w, h = 840, 140
    today = datetime.now(NPT).date()
    parts = []
    # tiny title
    parts.append(f'<text x="20" y="24" class="sans" font-size="9" letter-spacing="2" fill="{acc[1]}">GITHUB PULSE</text>')
    parts.append(f'<text x="820" y="24" text-anchor="end" class="mono" font-size="7.5" letter-spacing="1.5" fill="{p["muted]}">SYNCED {today.strftime("%Y.%m.%d")}</text>')
    # streak row
    parts.append(f'<text x="20" y="58" class="mono" font-size="7.5" letter-spacing="1.5" fill="{p["muted]}">STREAK</text>')
    parts.append(f'<text x="120" y="58" class="sans" font-size="22" font-weight="600" fill="{p["text]}">{fmt(stats["current_streak"])}</text>')
    parts.append(f'<text x="150" y="58" class="mono" font-size="7" fill="{p["faint]}">days</text>')
    parts.append(f'<text x="200" y="58" class="mono" font-size="7.5" letter-spacing="1.5" fill="{p["muted]}">LONGEST</text>')
    parts.append(f'<text x="300" y="58" class="sans" font-size="22" font-weight="600" fill="{p["text]}">{fmt(stats["longest_streak"])}</text>')
    # contributions + followers side
    parts.append(f'<text x="200" y="84" class="mono" font-size="7.5" letter-spacing="1.3" fill="{p["muted]}">CONTRIB</text>')
    parts.append(f'<text x="320" y="84" class="sans" font-size="22" font-weight="600" fill="{p["text]}">{fmt(stats["contributions"])}</text>')
    parts.append(f'<text x="200" y="108" class="mono" font-size="7.5" letter-spacing="1.3" fill="{p["muted]}">FOLLOWERS</text>')
    parts.append(f'<text x="320" y="108" class="sans" font-size="22" font-weight="600" fill="{p["text]}">{fmt(stats["followers"])}</text>')
    # language mini-bar
    parts.append(f'<text x="20" y="120" class="mono" font-size="7" letter-spacing="1" fill="{acc[1]}">RECENT LANG</text>')
    lang = stats["languages"][:4]
    if lang:
        total_pct = sum(s["pct"] for s in lang) or 100
        cursor = 20
        gap = 2
        usable = 200 - gap * (len(lang) - 1)
        for i, s in enumerate(lang):
            seg_w = round(usable * s["pct"] / total_pct, 1)
            parts.append(
                f'<rect x="{round(cursor,1)}" y="124" width="{seg_w}" height="4" '
                f'fill="{acc[i%4]}" opacity=".9"/>'
            )
            parts.append(
                f'<text x="{round(cursor+seg_w/2+3,1)}" y="132" class="sans" font-size="7.5" fill="{p["muted]}">{s["name"]}</text>'
            )
            parts.append(
                f'<text x="{round(cursor+seg_w-3,1)}" y="132" class="mono" font-size="7" fill="{p["faint]}" text-anchor="end">{s["pct"]}%</text>'
            )
            cursor += seg_w + gap
    return "".join(parts)


# ── Header (minimal, just name + role) ───────────────────────────────


def header_body(theme):
    p = THEMES[theme]
    acc = p["accents"]
    w, h = 840, 160
    parts = []
    # subtle gradient background rect already in shell; just add some accent elements
    # sunrise-inspired horizontal line at y=80
    parts.append(
        f'<line x1="40" y1="80" x2="{w-40}" y2="80" stroke="{acc[1]}" stroke-width="1.5" opacity=".6"/>'
    )
    # name
    parts.append(
        f'<text x="44" y="44" class="sans" font-size="38" font-weight="700" letter-spacing="-1" fill="url(#ink)">Aagaman K.C.</text>'
    )
    # role line
    parts.append(
        f'<text x="44" y="78" class="mono" font-size="14" letter-spacing="2" fill="{p["muted]}">SRE · DevOps · Cloud · Kathmandu · UTC+05:45</text>'
    )
    # small open roles tag
    parts.append(
        f'<text x="44" y="102" class="mono" font-size="11" letter-spacing="1.5" fill="{acc[3]}">OPEN TO CLOUD / DEVOPS / SRE</text>'
    )
    return "".join(parts)


# ── Main ──────────────────────────────────────────────────────────────

def main():
    os.makedirs(ASSET_DIR, exist_ok=True)
    if "--mock" in sys.argv or not TOKEN:
        # generate mock stats for preview
        rng = random.Random(17)
        today = datetime.now(NPT).date()
        counts = []
        for day in range(84):
            c = int(rng.random() * 5 + (day // 7))
            if day % 7 in (5, 6):
                c = 0
            counts.append(c)
        current = longest = 0
        run = 0
        for i in range(83, -1, -1):
            if counts[i] > 0:
                run += 1
                current = max(current, run)
            else:
                run = 0
        for i in range(84):
            if counts[i] > 0:
                run += 1
                longest = max(longest, run)
            else:
                run = 0
        languages = [
            {"name": "Go", "pct": 33},
            {"name": "Rust", "pct": 28},
            {"name": "Python", "pct": 22},
            {"name": "Bash", "pct": 17},
        ]
        stats = {
            "current_streak": current,
            "longest_streak": longest,
            "contributions": 873,
            "followers": 5,
        }
        stats["languages"] = languages
    else:
        try:
            q = """query($login: String!) {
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
            payload = json.dumps({"query": q, "variables": {"login": LOGIN}}).encode("utf-8")
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=payload,
                headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": f"{LOGIN}-pulse"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            # minimal parse
            user = data["data"]["user"]
            stats = {
                "current_streak": 0,
                "longest_streak": 0,
                "contributions": user["contributionsCollection"]["contributionCalendar"]["totalContributions"],
                "followers": user["followers"]["totalCount"],
            }
            # languages from recent repos
            langs = {}
            for i, repo in enumerate(user["recent"]["nodes"]):
                weight = RECENT_WEIGHTS[min(i, len(RECENT_WEIGHTS) - 1)]
                for edge in repo.get("languages", {}).get("edges", []):
                    name = LANG_LABEL.get(edge["node"]["name"], edge["node"]["name"])
                    langs[name] = langs.get(name, 0) + weight * edge["size"] / max(1, sum(e["size"] for e in repo["languages"]["edges"]))
            top = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:4]
            total_w = sum(w for _, w in top) or 1
            stats["languages"] = [{"name": n, "pct": max(1, round(w / total_w * 100))} for n, w in top]
        except Exception as exc:
            print(f"fetch failed ({exc}); using mock", file=sys.stderr)
            rng = random.Random(17)
            today = datetime.now(NPT).date()
            counts = []
            for day in range(84):
                c = int(rng.random() * 5 + (day // 7))
                if day % 7 in (5, 6):
                    c = 0
                counts.append(c)
            current = longest = run = 0
            for i in range(83, -1, -1):
                if counts[i] > 0:
                    run += 1
                    current = max(current, run)
                else:
                    run = 0
            for i in range(84):
                if counts[i] > 0:
                    run += 1
                    longest = max(longest, run)
                else:
                    run = 0
            languages = [
                {"name": "Go", "pct": 33},
                {"name": "Rust", "pct": 28},
                {"name": "Python", "pct": 22},
                {"name": "Bash", "pct": 17},
            ]
            stats = {
                "current_streak": current,
                "longest_streak": longest,
                "contributions": 873,
                "followers": 5,
                "languages": languages,
            }
    # generate assets
    for theme in ("dark", "light"):
        with open(os.path.join(ASSET_DIR, f"header-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(header_body(theme))
        with open(os.path.join(ASSET_DIR, f"pulse-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(build_pulse(theme, stats))
    for theme in ("dark", "light"):
        for project in PROJECTS:
            with open(os.path.join(ASSET_DIR, f"{project['key']}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(build_card(theme, project))
    print("assets generated")


if __name__ == "__main__":
    main()