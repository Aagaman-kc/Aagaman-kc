#!/usr/bin/env python3
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(ROOT, "assets")
README = os.path.join(ROOT, "README.md")
LOGIN = os.environ.get("GITHUB_LOGIN", "Aagaman-kc")

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

NAME = "Aagaman K.C."
ROLE = "Aspiring Cloud & Platform Engineer"
LOCATION = "Nepal"
WEBSITE = "https://aagamankc.com.np"
EMAIL = "kcaagaman4@gmail.com"
GITHUB_URL = "https://github.com/Aagaman-kc"

TECHS = ["AWS", "Azure", "Terraform", "Docker", "Kubernetes", "k3s", "Helm",
         "Argo CD", "Python", "FastAPI", "Django", "Django REST Framework",
         "PostgreSQL", "GitHub Actions", "Prometheus", "Grafana"]

PROJECTS = [
    ("CloudForge", "https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform", "self-service cloud deployment | gitops | reliability"),
    ("TaskFlow", "https://github.com/Aagaman-kc/TaskFlow-FullStack-DevOps-on-AWS", "full-stack devops on aws"),
]

WINDOW_DAYS = 90

EXCLUDE_DIRS = {".git", ".github", ".venv", "node_modules", "vendor", "dist", "build", "__pycache__", "site-packages", ".tox", ".mypy_cache", ".pytest_cache"}
EXCLUDE_EXT = {"md", "rst", "txt", "yaml", "yml", "toml", "ini", "cfg", "json", "lock", "sum"}
EXCLUDE_NAMES = {"LICENSE", "LICENSE.md", "COPYING", "Dockerfile.lock"}
EXT_LANG = {
    "py": "Python", "pyi": "Python",
    "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript",
    "go": "Go",
    "rs": "Rust",
    "java": "Java",
    "c": "C", "cc": "C++", "cpp": "C++", "h": "C", "hpp": "C++",
    "cs": "C#",
    "rb": "Ruby",
    "php": "PHP",
    "swift": "Swift",
    "kt": "Kotlin",
    "sql": "SQL",
    "tf": "Terraform", "hcl": "Terraform",
    "sh": "Shell", "bash": "Shell",
}

THEMES = {
    "dark": {
        "bg": "#101B25",
        "panel": "#182832",
        "line": "#2b3d4d",
        "ink": "#E9F0E9",
        "muted": "#A7B8B7",
        "grid": "#1a2b3a",
        "glyph": "#7BD8C0",
        "wave": "#7BD8C0",
        "amber": "#E8B66D",
        "lav": "#D7A8E8",
    },
    "light": {
        "bg": "#E9F0E9",
        "panel": "#FFFFFF",
        "line": "#c3d4d0",
        "ink": "#101B25",
        "muted": "#A7B8B7",
        "grid": "#dde9e6",
        "glyph": "#101B25",
        "wave": "#101B25",
        "amber": "#E8B66D",
        "lav": "#D7A8E8",
    },
}


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, content, theme, size, fill, anchor="start", ls="0", weight="400", family=MONO):
    return ('<text x="%s" y="%s" text-anchor="%s" font-family="%s" font-size="%s" font-weight="%s" letter-spacing="%s" fill="%s">%s</text>'
            % (x, y, anchor, family, size, weight, ls, fill, esc(content)))


def line_el(x1, y1, x2, y2, color, sw=1):
    return '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"/>' % (x1, y1, x2, y2, color, sw)


def rect_el(x, y, w, h, r, fill, stroke=None, sw=1, dash=None):
    s = '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"' % (x, y, w, h, r, fill)
    if stroke is not None:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    if dash is not None:
        s += ' stroke-dasharray="%s"' % dash
    return s + "/>"


def circle_el(cx, cy, r, fill=None, stroke=None, sw=1, dash=None):
    s = '<circle cx="%s" cy="%s" r="%s"' % (cx, cy, r)
    if fill is not None:
        s += ' fill="%s"' % fill
    if stroke is not None:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    if dash is not None:
        s += ' stroke-dasharray="%s"' % dash
    return s + "/>"


def ellipse_el(cx, cy, rx, ry, fill=None, stroke=None, sw=1):
    s = '<ellipse cx="%s" cy="%s" rx="%s" ry="%s"' % (cx, cy, rx, ry)
    if fill is not None:
        s += ' fill="%s"' % fill
    if stroke is not None:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    return s + "/>"


def polyline_el(points, fill, stroke, sw):
    return '<polyline points="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (points, fill, stroke, sw)


def language_of_path(path):
    p = path.replace("\\", "/")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    for seg in parts:
        if seg in EXCLUDE_DIRS:
            return None
    if not parts:
        return None
    base = parts[-1]
    if base in EXCLUDE_NAMES:
        return None
    for seg in parts[:-1]:
        if seg.endswith((".md", ".rst", ".txt")):
            return None
    if base.endswith((".md", ".rst", ".txt")):
        return None
    if base in ("Dockerfile", "Dockerfile.dev", "Dockerfile.prod"):
        return "Docker"
    if base == "Makefile" or base.endswith(".mk"):
        return "Make"
    if "." not in base:
        return None
    ext = base.rsplit(".", 1)[-1].lower()
    if ext in EXCLUDE_EXT:
        return None
    return EXT_LANG.get(ext)


def git_out(args, cwd=None, check=True):
    proc = subprocess.run(["git"] + args, capture_output=True, text=True, cwd=cwd)
    if check and proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "git failed")
    return proc.stdout


def discover_repo_paths():
    paths = []
    env = os.environ.get("AAGAMAN_REPO_DIRS", "")
    if env:
        for p in env.split(os.pathsep):
            if p and p not in paths:
                paths.append(p)
    parent = os.path.dirname(ROOT)
    if os.path.isdir(parent):
        for name in sorted(os.listdir(parent)):
            p = os.path.join(parent, name)
            if os.path.isdir(os.path.join(p, ".git")):
                url = git_out(["remote", "get-url", "origin"], cwd=p, check=False).strip()
                if url and re.search(r"github\.com/%s/" % re.escape(LOGIN), url):
                    if p not in paths:
                        paths.append(p)
    if os.path.isdir(os.path.join(ROOT, ".git")) and ROOT not in paths:
        paths.append(ROOT)
    return paths


def collect_local(paths):
    counts = {}
    cutoff = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    for path in paths:
        try:
            out = git_out(["-C", path, "log", "--since=" + cutoff, "--name-only", "--pretty=format:@@%H"])
        except Exception:
            continue
        files = []
        current = []
        for line in out.splitlines():
            if line.startswith("@@"):
                files.extend(current)
                current = []
            elif line.strip():
                current.append(line.strip())
        files.extend(current)
        for f in set(files):
            lang = language_of_path(f)
            if lang is not None:
                counts[lang] = counts.get(lang, 0) + 1
    return counts


def api_get(path, token):
    req = urllib.request.Request("https://api.github.com" + path,
                                 headers={"Authorization": "Bearer " + token,
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "profile-build"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def collect_api():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("token required")
    cutoff = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    counts = {}
    repos = api_get("/users/%s/repos?per_page=100" % LOGIN, token)
    for repo in repos:
        if repo.get("fork"):
            continue
        name = repo["name"]
        try:
            commits = api_get("/repos/%s/%s/commits?since=%s&per_page=100" % (LOGIN, name, cutoff), token)
        except Exception:
            continue
        for commit in commits[:15]:
            try:
                detail = api_get("/repos/%s/%s/commits/%s" % (LOGIN, name, commit["sha"]), token)
            except Exception:
                continue
            for f in detail.get("files", []):
                lang = language_of_path(f.get("filename", ""))
                if lang is not None:
                    counts[lang] = counts.get(lang, 0) + 1
    return counts


def collect_activity():
    counts = None
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        try:
            counts = collect_api()
        except Exception as exc:
            print("warning: GitHub API collection failed (%s); using local git" % exc, file=sys.stderr)
    if counts is None:
        counts = collect_local(discover_repo_paths())
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"name": n, "files": c} for n, c in ordered]


def wave_y(i):
    return int(round(7 * math.sin(i * 0.55) + 4 * math.sin(i * 0.21) + 1.5 * math.sin(i * 1.3)))


def render_svg(theme):
    p = THEMES[theme]
    W = 840
    H = 300
    parts = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="840" height="300" viewBox="0 0 840 300" role="img" aria-label="INFRASTRUCTURE PULSE system topology">')
    parts.append('<defs><pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.1" fill="%s"/></pattern></defs>' % esc(p["grid"]))
    parts.append(rect_el(0, 0, W, H, 20, p["bg"]))
    parts.append('<rect x="0" y="0" width="840" height="300" fill="url(#grid)"/>')
    parts.append(txt(36, 42, "INFRASTRUCTURE PULSE", theme, 16, p["ink"], ls="3"))
    parts.append(txt(804, 42, "SYSTEM TOPOLOGY", theme, 9, p["muted"], anchor="end", ls="1.5"))
    parts.append(line_el(36, 56, 804, 56, p["line"]))
    panels = [
        (36, 64, 246, 150, "CLOUD CONTROL", "AWS | Azure"),
        (297, 64, 246, 150, "KUBERNETES", "Kubernetes | k3s"),
        (554, 64, 250, 150, "GITOPS / OBS", "Argo CD | Prometheus | Grafana"),
    ]
    for (px, py, pw, ph, label, sub) in panels:
        parts.append(rect_el(px, py, pw, ph, 14, p["panel"], stroke=p["line"]))
        mid = int(px + pw / 2)
        parts.append(txt(mid, py + 126, label, theme, 11, p["ink"], anchor="middle", ls="1"))
        parts.append(txt(mid, py + 142, sub, theme, 8, p["muted"], anchor="middle", ls="1"))
        cx = mid
        if label == "CLOUD CONTROL":
            parts.append(ellipse_el(cx, 118, 30, 15, stroke=p["glyph"], sw=1.5))
            parts.append(ellipse_el(cx - 26, 131, 18, 11, stroke=p["glyph"], sw=1.5))
            parts.append(ellipse_el(cx + 26, 131, 18, 11, stroke=p["glyph"], sw=1.5))
        elif label == "KUBERNETES":
            parts.append(circle_el(cx, 118, 13, fill=p["glyph"]))
            parts.append(circle_el(cx, 118, 24, stroke=p["glyph"], dash="4 4"))
            parts.append(circle_el(cx, 118, 34, stroke=p["glyph"], dash="2 6"))
        else:
            xs = [cx - 35, cx, cx + 35]
            for dx in xs:
                parts.append(circle_el(dx, 118, 5, fill=p["glyph"]))
            parts.append(line_el(xs[0], 118, xs[1], 118, p["glyph"]))
            parts.append(line_el(xs[1], 118, xs[2], 118, p["glyph"]))
    n = 56
    step = (804 - 36) / (n - 1)
    pts = []
    for i in range(n):
        x = 36 + step * i
        y = 276 + wave_y(i)
        pts.append("%.1f,%.1f" % (x, y))
    parts.append(polyline_el(" ".join(pts), "none", p["wave"], 1.5))
    dot_colors = [p["glyph"], p["amber"], p["lav"]]
    for idx, x in enumerate((200, 420, 640)):
        i = int(round((x - 36) / step))
        if i < 0 or i > n - 1:
            continue
        parts.append(circle_el(x, 276 + wave_y(i) + 7, 2.5, fill=dot_colors[idx % len(dot_colors)]))
    parts.append(txt(36, 292, "LAST 90 DAYS", theme, 8, p["muted"], ls="1"))
    parts.append(txt(804, 292, "CloudForge | TaskFlow", theme, 8, p["muted"], anchor="end", ls="1"))
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


LANG_MARKER_RE = re.compile(r"<!-- pulse:languages -->[\s\S]*?<!-- /pulse:languages -->")


def update_readme(langs):
    with open(README, encoding="utf-8") as f:
        text = f.read()
    if langs:
        line = " | ".join("%s (%d)" % (l["name"], l["files"]) for l in langs)
    else:
        line = "no recent activity"
    new = "<!-- pulse:languages -->%s<!-- /pulse:languages -->" % line
    text, count = LANG_MARKER_RE.subn(new, text, count=1)
    if count != 1:
        raise SystemExit("README language markers not found")
    with open(README, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    langs = collect_activity()
    os.makedirs(ASSET_DIR, exist_ok=True)
    for theme in ("dark", "light"):
        with open(os.path.join(ASSET_DIR, "pulse-%s.svg" % theme), "w", encoding="utf-8") as f:
            f.write(render_svg(theme))
    update_readme(langs)
    if langs:
        summary = ", ".join("%s (%d)" % (l["name"], l["files"]) for l in langs)
    else:
        summary = "none"
    print("generated assets/pulse-dark.svg assets/pulse-light.svg")
    print("recent languages: %s" % summary)


if __name__ == "__main__":
    main()
