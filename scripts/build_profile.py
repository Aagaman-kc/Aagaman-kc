#!/usr/bin/env python3
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.sax.saxutils as saxutils
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(ROOT, "assets")
README = os.path.join(ROOT, "README.md")
LOGIN = os.environ.get("GITHUB_LOGIN", "Aagaman-kc")

WINDOW_DAYS = 90
MAX_REPO_PAGES = 3
MAX_COMMITS_PER_REPO = 100
MAX_COMMIT_DETAILS = 400

SANS = "'Avenir Next', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
MONO = "'SFMono-Regular', 'Cascadia Code', Consolas, 'Liberation Mono', monospace"

THEMES = {
    "dark": {
        "bg": "#101B25",
        "panel": "#182832",
        "panel_solid": "#182832",
        "ink": "#E9F0E9",
        "muted": "#A7B8B7",
        "mint": "#7BD8C0",
        "amber": "#E8B66D",
        "lav": "#D7A8E8",
        "line": "#A7B8B7",
        "grid": "#A7B8B7",
    },
    "light": {
        "bg": "#E9F0E9",
        "panel": "#F5F9F3",
        "panel_solid": "#F5F9F3",
        "ink": "#101B25",
        "muted": "#5E716F",
        "mint": "#2F907A",
        "amber": "#B57C2E",
        "lav": "#8C58A2",
        "line": "#101B25",
        "grid": "#101B25",
    },
}

ACCENTS = {
    "Python": "mint",
    "JavaScript": "amber",
    "TypeScript": "lav",
    "HTML": "muted",
    "CSS": "lav",
    "SCSS": "lav",
    "Vue": "mint",
    "Svelte": "amber",
    "Astro": "amber",
    "Shell": "muted",
    "PowerShell": "muted",
    "Docker": "mint",
    "Terraform": "amber",
    "SQL": "lav",
    "Jupyter": "lav",
    "Go": "mint",
    "Rust": "amber",
    "Java": "lav",
    "Kotlin": "lav",
    "C": "muted",
    "C++": "muted",
    "C#": "lav",
    "Ruby": "amber",
    "PHP": "lav",
    "Swift": "amber",
    "Dart": "mint",
    "Make": "muted",
}

EXCLUDE_DIRS = {
    ".git", ".github", ".venv", "venv", "env", "node_modules", "vendor", "dist",
    "build", "__pycache__", "site-packages", ".tox", ".mypy_cache", ".pytest_cache",
    ".next", ".nuxt", ".svelte-kit", ".turbo", ".terraform", "target", "coverage",
    "bin", "obj", "Pods", "DerivedData", ".idea", ".vscode",
}

EXCLUDE_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock",
    "Cargo.lock", "go.sum", "composer.lock", "Gemfile.lock", "bun.lockb",
    "requirements.txt", "requirements-dev.txt",
}

EXCLUDE_EXT = {
    "md", "rst", "txt", "yaml", "yml", "toml", "ini", "cfg", "json", "lock", "sum",
    "svg", "png", "jpg", "jpeg", "gif", "webp", "ico", "pdf", "csv", "tsv", "map",
    "woff", "woff2", "ttf", "eot", "mp3", "mp4", "wav", "zip", "gz", "tar",
}

EXT_LANG = {
    "py": "Python", "pyi": "Python",
    "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript",
    "html": "HTML", "htm": "HTML",
    "css": "CSS", "scss": "SCSS", "sass": "SCSS", "less": "Less",
    "vue": "Vue", "svelte": "Svelte", "astro": "Astro",
    "go": "Go", "rs": "Rust", "java": "Java", "kt": "Kotlin", "kts": "Kotlin",
    "scala": "Scala", "c": "C", "h": "C", "cc": "C++", "cpp": "C++", "cxx": "C++",
    "hpp": "C++", "hh": "C++", "cs": "C#", "rb": "Ruby", "php": "PHP",
    "swift": "Swift", "dart": "Dart", "sql": "SQL", "tf": "Terraform",
    "hcl": "Terraform", "tfvars": "Terraform", "sh": "Shell", "bash": "Shell",
    "zsh": "Shell", "ps1": "PowerShell", "ipynb": "Jupyter", "lua": "Lua",
    "r": "R", "jl": "Julia", "ex": "Elixir", "exs": "Elixir", "pl": "Perl",
    "pm": "Perl",
}

GENERATED_SUFFIXES = (
    ".min.js", ".min.css", ".bundle.js", ".d.ts", ".pyc", ".pyo",
)


@dataclass
class Activity:
    counts: dict = field(default_factory=dict)
    commits: int = 0
    repos: int = 0
    source: str = "unavailable"
    partial: bool = False
    available: bool = False

    def languages(self):
        ordered = sorted(self.counts.items(), key=lambda item: (-item[1], item[0]))
        return [{"name": name, "touches": count} for name, count in ordered]

    def touches(self):
        return sum(self.counts.values())


class ApiError(RuntimeError):
    def __init__(self, status, message):
        super().__init__("GitHub API error %s: %s" % (status, message))
        self.status = status


def language_of_path(path):
    normalized = path.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if not parts:
        return None
    for part in parts[:-1]:
        if part in EXCLUDE_DIRS:
            return None
    base = parts[-1]
    if base in EXCLUDE_FILES:
        return None
    lower = base.lower()
    if lower.endswith(GENERATED_SUFFIXES):
        return None
    if lower.startswith("dockerfile"):
        return "Docker"
    if base == "Makefile" or lower.endswith(".mk"):
        return "Make"
    if "." not in base:
        return None
    ext = lower.rsplit(".", 1)[-1]
    if ext in EXCLUDE_EXT:
        return None
    return EXT_LANG.get(ext)


def esc(value):
    return saxutils.escape(str(value), {"'": "&apos;", '"': "&quot;"})


def num(value):
    if isinstance(value, float):
        return ("%.2f" % value).rstrip("0").rstrip(".")
    return str(value)


def tag(name, content=None, **attrs):
    rendered = []
    for key, value in attrs.items():
        if value is None:
            continue
        key = key.rstrip("_").replace("_", "-")
        rendered.append('%s="%s"' % (key, esc(value)))
    head = "<%s" % name
    if rendered:
        head += " " + " ".join(rendered)
    if content is None:
        return head + "/>"
    return head + ">" + content + "</%s>" % name


def text_el(x, y, content, fill, size=10, family=MONO, weight="400",
            anchor="start", spacing=None, opacity=None):
    return tag(
        "text", esc(content), x=num(x), y=num(y), fill=fill,
        font_family=family, font_size=num(size), font_weight=weight,
        text_anchor=None if anchor == "start" else anchor,
        letter_spacing=None if spacing is None else num(spacing),
        opacity=None if opacity is None else num(opacity),
    )


def line_el(x1, y1, x2, y2, stroke, width=1.0, opacity=None, dash=None, cap="butt"):
    return tag(
        "line", x1=num(x1), y1=num(y1), x2=num(x2), y2=num(y2),
        stroke=stroke, stroke_width=num(width),
        opacity=None if opacity is None else num(opacity),
        stroke_dasharray=dash, stroke_linecap=cap,
    )


def rect_el(x, y, width, height, fill, rx=0, stroke=None, stroke_width=1.0,
            opacity=None, dash=None):
    return tag(
        "rect", x=num(x), y=num(y), width=num(width), height=num(height),
        rx=num(rx), fill=fill, stroke=stroke,
        stroke_width=None if stroke is None else num(stroke_width),
        opacity=None if opacity is None else num(opacity),
        stroke_dasharray=dash,
    )


def circle_el(cx, cy, r, fill=None, stroke=None, width=1.0, opacity=None,
              dash=None):
    return tag(
        "circle", cx=num(cx), cy=num(cy), r=num(r), fill=fill, stroke=stroke,
        stroke_width=None if stroke is None else num(width),
        opacity=None if opacity is None else num(opacity),
        stroke_dasharray=dash,
    )


def poly_el(points, stroke, width=1.0, fill="none", opacity=None, dash=None,
            cap="round", join="round"):
    rendered = " ".join("%s,%s" % (num(x), num(y)) for x, y in points)
    return tag(
        "polyline", points=rendered, fill=fill, stroke=stroke,
        stroke_width=num(width), stroke_linecap=cap, stroke_linejoin=join,
        opacity=None if opacity is None else num(opacity),
        stroke_dasharray=dash,
    )


def path_el(d, stroke, width=1.0, fill="none", opacity=None, dash=None,
            cap="round", join="round"):
    return tag(
        "path", d=d, stroke=stroke, stroke_width=num(width), fill=fill,
        stroke_linecap=cap, stroke_linejoin=join,
        opacity=None if opacity is None else num(opacity),
        stroke_dasharray=dash,
    )


def contour_path(cx, cy, radius, seed, squash=0.93, samples=180):
    points = []
    for index in range(samples):
        angle = math.tau * index / samples
        wobble = (
            4.2 * math.sin(3 * angle + seed)
            + 2.1 * math.sin(7 * angle - 0.6 * seed)
            + 1.1 * math.sin(11 * angle + 0.3 * seed)
        )
        r = radius + wobble
        points.append(
            "L %s %s" % (
                num(cx + r * math.cos(angle)),
                num(cy + r * math.sin(angle) * squash),
            )
        )
    return "M " + " ".join(points) + " Z"


def arc_path(cx, cy, radius, start_deg, end_deg):
    start = math.radians(start_deg)
    end = math.radians(end_deg)
    x1 = cx + radius * math.cos(start)
    y1 = cy + radius * math.sin(start)
    x2 = cx + radius * math.cos(end)
    y2 = cy + radius * math.sin(end)
    span = (end_deg - start_deg) % 360
    large = 1 if span > 180 else 0
    return "M %s %s A %s %s 0 %d 1 %s %s" % (
        num(x1), num(y1), num(radius), num(radius), large, num(x2), num(y2),
    )


def write_if_changed(path, content):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as existing:
            if existing.read() == content:
                return False
    with open(path, "w", encoding="utf-8", newline="\n") as target:
        target.write(content)
    return True


def parse_iso(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def git_output(args, cwd):
    proc = subprocess.run(
        ["git"] + args, capture_output=True, text=True, cwd=cwd,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "git command failed")
    return proc.stdout


def discover_repo_paths():
    explicit = os.environ.get("AAGAMAN_REPO_DIRS", "")
    if explicit:
        paths = []
        for part in explicit.split(os.pathsep):
            candidate = part.strip()
            if candidate and os.path.isdir(os.path.join(candidate, ".git")):
                paths.append(os.path.realpath(candidate))
        return sorted(set(paths))

    paths = []
    parent = os.path.dirname(ROOT)
    if os.path.isdir(parent):
        for name in sorted(os.listdir(parent)):
            candidate = os.path.join(parent, name)
            git_dir = os.path.join(candidate, ".git")
            if not os.path.isdir(git_dir):
                continue
            try:
                url = git_output(["remote", "get-url", "origin"], candidate).strip()
            except Exception:
                continue
            pattern = r"github\.com[/:]%s/" % re.escape(LOGIN)
            if re.search(pattern, url, re.IGNORECASE):
                paths.append(os.path.realpath(candidate))
    if os.path.isdir(os.path.join(ROOT, ".git")):
        paths.append(os.path.realpath(ROOT))
    return sorted(set(paths))


def local_remote_ref(path):
    try:
        ref = git_output(["symbolic-ref", "refs/remotes/origin/HEAD"], path).strip()
        if ref:
            return ref.replace("refs/remotes/", "")
    except Exception:
        pass
    for candidate in ("origin/main", "origin/master"):
        try:
            git_output(["rev-parse", "--verify", "--quiet", candidate], path)
            return candidate
        except Exception:
            continue
    return "HEAD"


def collect_local(paths):
    cutoff = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).isoformat()
    activity = Activity(source="local-git", repos=len(paths))
    successful = 0
    for path in paths:
        try:
            output = git_output(
                ["log", "--no-merges", "--since=" + cutoff, "--name-only",
                 "--pretty=format:@@%H", local_remote_ref(path)],
                path,
            )
        except Exception as exc:
            print("warning: skipping %s (%s)" % (path, exc), file=sys.stderr)
            continue
        successful += 1
        commit_has_language = False
        for line in output.splitlines():
            entry = line.strip()
            if entry.startswith("@@"):
                if commit_has_language:
                    activity.commits += 1
                commit_has_language = False
                continue
            if not entry:
                continue
            language = language_of_path(entry)
            if language is not None:
                activity.counts[language] = activity.counts.get(language, 0) + 1
                commit_has_language = True
        if commit_has_language:
            activity.commits += 1
    activity.available = successful > 0
    return activity


def api_get(path, token):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "infrastructure-pulse-profile",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    last_error = None
    for attempt in range(3):
        request = urllib.request.Request("https://api.github.com" + path, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in (403, 404, 409):
                raise ApiError(exc.code, exc.reason) from exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise ApiError(exc.code, exc.reason) from exc
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
    raise ApiError("unknown", str(last_error))


def collect_api(token):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=WINDOW_DAYS)
    cutoff_iso = cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")
    activity = Activity(source="github-api")
    partial = False

    repos = []
    for page in range(1, MAX_REPO_PAGES + 1):
        batch = api_get(
            "/users/%s/repos?per_page=100&page=%d&sort=pushed&direction=desc"
            % (urllib.parse.quote(LOGIN), page),
            token,
        )
        repos.extend(batch)
        if len(batch) < 100:
            break

    eligible = []
    for repo in repos:
        if repo.get("fork") or repo.get("private"):
            continue
        pushed_at = repo.get("pushed_at")
        if pushed_at and parse_iso(pushed_at) < cutoff:
            continue
        eligible.append(repo)

    activity.repos = len(eligible)
    pending = []
    for repo in eligible:
        name = repo["name"]
        encoded = urllib.parse.quote(name, safe="")
        branch = urllib.parse.quote(repo.get("default_branch") or "main", safe="")
        try:
            commits = api_get(
                "/repos/%s/%s/commits?sha=%s&since=%s&per_page=%d"
                % (urllib.parse.quote(LOGIN), encoded, branch, cutoff_iso,
                   MAX_COMMITS_PER_REPO),
                token,
            )
        except ApiError as exc:
            if exc.status in (403, 429):
                raise
            if exc.status == 409:
                continue
            partial = True
            continue
        if len(commits) >= MAX_COMMITS_PER_REPO:
            partial = True
        for commit in commits:
            if len(commit.get("parents", [])) > 1:
                continue
            date = commit.get("commit", {}).get("committer", {}).get("date", "")
            pending.append((date, name, encoded, commit["sha"]))

    pending.sort(key=lambda item: item[0], reverse=True)
    if len(pending) > MAX_COMMIT_DETAILS:
        pending = pending[:MAX_COMMIT_DETAILS]
        partial = True

    for _, name, encoded, sha in pending:
        try:
            detail = api_get(
                "/repos/%s/%s/commits/%s"
                % (urllib.parse.quote(LOGIN), encoded, sha),
                token,
            )
        except ApiError as exc:
            if exc.status in (403, 429):
                raise
            partial = True
            continue
        files = detail.get("files") or []
        if len(files) >= 300:
            partial = True
        commit_has_language = False
        for changed in files:
            language = language_of_path(changed.get("filename", ""))
            if language is not None:
                activity.counts[language] = activity.counts.get(language, 0) + 1
                commit_has_language = True
        if commit_has_language:
            activity.commits += 1

    activity.partial = partial
    activity.available = True
    return activity


def collect_activity():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        return collect_api(token)
    paths = discover_repo_paths()
    if paths:
        return collect_local(paths)
    print(
        "warning: no GitHub token and no local repositories; "
        "recent activity is unavailable",
        file=sys.stderr,
    )
    return Activity()


def accent_color(theme, language):
    palette = THEMES[theme]
    return palette[ACCENTS.get(language, "mint")]


def render_hero(theme):
    p = THEMES[theme]
    width = 840
    height = 316
    cx = 642
    cy = 158
    lens_radius = 96
    ink = p["ink"]
    muted = p["muted"]
    mint = p["mint"]
    amber = p["amber"]
    lav = p["lav"]

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="316" '
        'viewBox="0 0 840 316" role="img" aria-labelledby="hero-title hero-desc">',
        "<title id=\"hero-title\">INFRASTRUCTURE PULSE</title>",
        "<desc id=\"hero-desc\">Aagaman K.C., aspiring cloud and platform engineer "
        "in Nepal. A schematic instrument panel with a topographic signal lens "
        "and a pulse trace. Generated artwork, not live telemetry.</desc>",
        "<defs>",
        '<pattern id="hero-dots-%s" width="18" height="18" '
        'patternUnits="userSpaceOnUse">%s</pattern>'
        % (theme, circle_el(1.2, 1.2, 0.9, fill=p["grid"], opacity=0.10 if theme == "dark" else 0.08)),
        '<radialGradient id="hero-glow-%s" cx="44%%" cy="42%%" r="68%%">'
        '<stop offset="0" stop-color="%s" stop-opacity="0.96"/>'
        '<stop offset="1" stop-color="%s" stop-opacity="1"/>'
        "</radialGradient>" % (theme, p["panel"], p["bg"]),
        '<clipPath id="hero-lens-%s">%s</clipPath>'
        % (theme, circle_el(cx, cy, lens_radius, fill=p["bg"])),
        "</defs>",
        rect_el(0, 0, width, height, p["bg"], rx=20),
        rect_el(1, 1, width - 2, height - 2, "url(#hero-dots-%s)" % theme, rx=19),
        rect_el(0.5, 0.5, width - 1, height - 1, "none", rx=20,
                stroke=p["line"], stroke_width=1.0, opacity=0.26),
    ]

    parts.append(circle_el(41, 37, 3.0, fill=mint))
    parts.append(text_el(53, 40.5, "INFRASTRUCTURE PULSE", mint, size=10,
                         spacing=3.0, weight="600"))
    parts.append(text_el(800, 40.5, "NEPAL · UTC+05:45", muted, size=8,
                         anchor="end", spacing=1.5))
    parts.append(line_el(40, 57, 800, 57, p["line"], width=1, opacity=0.28))

    parts.append(
        '<text x="40" y="122" font-family="%s" font-size="50" font-weight="700" '
        'letter-spacing="1.2" fill="%s">AAGAMAN<tspan fill="%s"> K.C.</tspan></text>'
        % (SANS, ink, mint)
    )
    parts.append(text_el(40, 149, "ASPIRING CLOUD & PLATFORM ENGINEER", muted,
                         size=9, spacing=2.5, weight="500"))
    parts.append(text_el(40, 180, "Designing the quiet layer between code and cloud.",
                         ink, size=11.5, family=SANS, opacity=0.76))
    parts.append(text_el(40, 204, "OPERATING LOOP", muted, size=6.8,
                         spacing=2.2, opacity=0.62))

    stations = [
        (44, "PLAN", mint),
        (152, "BUILD", mint),
        (260, "SHIP", amber),
        (368, "OBSERVE", lav),
    ]
    parts.append(line_el(stations[0][0], 224, stations[-1][0], 224, p["line"],
                         width=0.8, opacity=0.32))
    for x, label, color in stations:
        parts.append(circle_el(x, 224, 6.4, stroke=color, width=0.8, opacity=0.30))
        parts.append(circle_el(x, 224, 2.6, fill=color))
        parts.append(text_el(x, 243, label, muted, size=6.8, anchor="middle",
                             spacing=1.7))

    parts.append(rect_el(cx - lens_radius, cy - lens_radius,
                         lens_radius * 2, lens_radius * 2, "url(#hero-glow-%s)" % theme,
                         rx=lens_radius))
    parts.append(circle_el(cx, cy, lens_radius, fill="url(#hero-glow-%s)" % theme))
    parts.append(circle_el(cx, cy, lens_radius - 0.5, fill="url(#hero-dots-%s)" % theme,
                           opacity=0.55))

    parts.append('<g clip-path="url(#hero-lens-%s)">' % theme)
    parts.append(circle_el(cx, cy, lens_radius, fill="url(#hero-glow-%s)" % theme))
    parts.append(line_el(cx, cy - lens_radius + 6, cx, cy + lens_radius - 6,
                         p["line"], width=0.7, opacity=0.10))
    parts.append(line_el(cx - lens_radius + 6, cy, cx + lens_radius - 6, cy,
                         p["line"], width=0.7, opacity=0.10))
    rings = [(20, 0.4, 0.26), (34, 1.3, 0.30), (49, 2.2, 0.34),
             (65, 3.4, 0.37), (81, 4.5, 0.42)]
    for radius, seed, opacity in rings:
        parts.append(path_el(contour_path(cx, cy, radius, seed), mint,
                             width=0.8, opacity=opacity))
    parts.append(path_el(contour_path(cx, cy, 88, 5.6), amber, width=0.7,
                         opacity=0.22))
    parts.append(path_el(
        "M %s %s Q %s %s %s %s T %s %s" % (
            cx - 88, cy + 22, cx - 42, cy - 18, cx + 2, cy + 4,
            cx + 88, cy - 26,
        ),
        lav, width=0.8, opacity=0.22, dash="2 5",
    ))
    parts.append("</g>")
    parts.append(circle_el(cx, cy, lens_radius, "none", stroke=p["line"],
                           width=1.0, opacity=0.32))

    nodes = [
        (cx - 58, cy - 40, mint),
        (cx + 52, cy - 56, amber),
        (cx + 80, cy + 16, mint),
        (cx + 30, cy + 60, lav),
        (cx - 52, cy + 50, mint),
    ]
    for index in range(len(nodes)):
        x1, y1, _ = nodes[index]
        x2, y2, _ = nodes[(index + 1) % len(nodes)]
        parts.append(line_el(x1, y1, x2, y2, mint, width=0.8, opacity=0.28))
    for index in (1, 3):
        x, y, _ = nodes[index]
        parts.append(line_el(cx, cy, x, y, p["line"], width=0.7, opacity=0.16))
    for x, y, color in nodes:
        parts.append(circle_el(x, y, 7.2, stroke=color, width=0.8, opacity=0.28))
        parts.append(circle_el(x, y, 2.6, fill=color))
    parts.append(
        '<circle cx="%s" cy="%s" r="5" fill="%s" opacity="0.16">'
        '<animate attributeName="opacity" values="0.08;0.36;0.08" dur="5s" '
        'repeatCount="indefinite"/></circle>' % (num(nodes[1][0]), num(nodes[1][1]), amber)
    )
    parts.append(circle_el(cx, cy, 2.2, fill=amber))
    parts.append(circle_el(cx, cy, 7.5, stroke=amber, width=0.8, opacity=0.35))

    for degree in range(0, 360, 10):
        angle = math.radians(degree)
        inner = lens_radius + (1.5 if degree % 30 == 0 else 2.5)
        outer = lens_radius + (9 if degree % 30 == 0 else 6)
        parts.append(line_el(
            cx + inner * math.cos(angle), cy + inner * math.sin(angle),
            cx + outer * math.cos(angle), cy + outer * math.sin(angle),
            p["line"], width=0.6, opacity=0.34 if degree % 30 == 0 else 0.22,
        ))
    parts.append(path_el(arc_path(cx, cy, lens_radius + 5, -82, -24), amber,
                         width=2.0, opacity=0.88, cap="round"))
    parts.append(path_el(arc_path(cx, cy, lens_radius + 8, 104, 186), mint,
                         width=1.0, opacity=0.5, cap="round"))
    parts.append(
        '<circle cx="%s" cy="%s" r="%s" fill="none" stroke="%s" '
        'stroke-width="0.8" stroke-dasharray="1 6" opacity="0.55">'
        '<animate attributeName="stroke-dashoffset" values="0;140" dur="24s" '
        'repeatCount="indefinite"/></circle>'
        % (cx, cy, lens_radius - 1, mint)
    )

    leaders = [
        ("CLOUD", 532, 92, "end", (538, 95), nodes[0]),
        ("CLUSTER", 752, 100, "start", (747, 101), nodes[1]),
        ("GITOPS", 752, 168, "start", (747, 168), nodes[2]),
        ("OBSERVE", 532, 230, "end", (538, 226), nodes[4]),
    ]
    for label, x, y, anchor, start, node in leaders:
        parts.append(line_el(start[0], start[1], node[0], node[1], p["line"],
                             width=0.7, opacity=0.35))
        parts.append(circle_el(node[0], node[1], 1.4, fill=p["line"], opacity=0.5))
        parts.append(text_el(x, y, label, muted, size=6.8, anchor=anchor,
                             spacing=1.4, opacity=0.82))

    parts.append(line_el(40, 264, 800, 264, p["line"], width=0.8,
                         opacity=0.14, dash="1 5"))

    def pulse_point(t):
        x = 40 + (800 - 40) * t
        base = 281 - 2.4 * math.sin(t * 19.0) - 1.4 * math.sin(t * 47.0 + 0.4)
        spike = 24.0 * math.exp(-((t - 0.79) / 0.022) ** 2)
        spike += 9.0 * math.exp(-((t - 0.18) / 0.030) ** 2)
        return x, base - spike

    pulse = [pulse_point(index / 279.0) for index in range(280)]
    parts.append(line_el(40, 281, 800, 281, p["line"], width=0.7,
                         opacity=0.14, dash="1 4"))
    parts.append(poly_el(pulse, mint, width=1.25, opacity=0.92))
    for marker_t, color in ((0.18, lav), (0.50, mint), (0.79, amber)):
        marker_x, marker_y = pulse_point(marker_t)
        parts.append(circle_el(marker_x, marker_y, 5.5, stroke=color, width=0.7,
                               opacity=0.30))
        parts.append(circle_el(marker_x, marker_y, 2.2, fill=color))

    parts.append(text_el(40, 302, "GENERATED ARTWORK · SYSTEM SCHEMATIC", muted,
                         size=6.6, spacing=1.5, opacity=0.62))
    parts.append(text_el(800, 302, "NOT LIVE TELEMETRY", muted, size=6.6,
                         anchor="end", spacing=1.5, opacity=0.62))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_signal(theme, activity):
    p = THEMES[theme]
    width = 840
    height = 236
    ink = p["ink"]
    muted = p["muted"]
    mint = p["mint"]
    amber = p["amber"]
    lav = p["lav"]
    languages = activity.languages()
    shown = languages[:6]
    top = shown[0]["touches"] if shown else 0
    total = activity.touches()

    if not activity.available:
        status = "NO SOURCE AVAILABLE"
    elif not languages:
        status = "NO PUBLIC COMMIT SIGNAL IN THE WINDOW"
    else:
        status = ", ".join("%s: %d file touches" % (item["name"], item["touches"])
                           for item in languages)
        if activity.partial:
            status += ". Partial coverage."
    source_label = {
        "github-api": "SOURCE · GITHUB API",
        "local-git": "SOURCE · LOCAL GIT",
        "unavailable": "SOURCE · UNAVAILABLE",
    }.get(activity.source, "SOURCE · " + activity.source.upper())

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="236" '
        'viewBox="0 0 840 236" role="img" aria-labelledby="signal-title signal-desc" '
        'data-source="%s" data-commits="%d" data-repos="%d" data-touches="%d" '
        'data-partial="%s">'
        % (esc(activity.source), activity.commits, activity.repos, total,
           "true" if activity.partial else "false"),
        "<title id=\"signal-title\">Recent language activity, last 90 days</title>",
        "<desc id=\"signal-desc\">A compact signal board measured from files "
        "changed in public repository commits over the last 90 days. %s. "
        "Counts are file touches, not bytes or lines. "
        "Source: %s.</desc>" % (esc(status), esc(activity.source)),
        "<defs>",
        '<pattern id="signal-dots-%s" width="18" height="18" '
        'patternUnits="userSpaceOnUse">%s</pattern>'
        % (theme, circle_el(1.2, 1.2, 0.9, fill=p["grid"],
                            opacity=0.09 if theme == "dark" else 0.07)),
        "</defs>",
        rect_el(0, 0, width, height, p["bg"], rx=18),
        rect_el(1, 1, width - 2, height - 2, "url(#signal-dots-%s)" % theme, rx=17),
        rect_el(0.5, 0.5, width - 1, height - 1, "none", rx=18,
                stroke=p["line"], stroke_width=1.0, opacity=0.26),
        circle_el(41, 37, 3.0, fill=amber if activity.partial or not activity.available else mint),
        text_el(53, 40.5, "RECENT LANGUAGE ACTIVITY", ink, size=10,
                spacing=2.4, weight="600"),
        text_el(800, 40.5, "LAST 90 DAYS · PUBLIC COMMITS", muted, size=8,
                anchor="end", spacing=1.4),
        line_el(40, 56, 800, 56, p["line"], width=1, opacity=0.26),
        text_el(40, 77, "LANGUAGE", muted, size=6.8, spacing=2.0),
        text_el(380, 77, "FILE TOUCHES", muted, size=6.8, anchor="end",
                spacing=2.0),
        text_el(430, 77, "SIGNAL PROFILE", muted, size=6.8, spacing=2.0),
        text_el(800, 77, "RELATIVE SCALE", muted, size=6.8, anchor="end",
                spacing=1.6),
        line_el(398, 70, 398, 202, p["line"], width=0.7, opacity=0.16),
    ]

    for y in (92, 118, 144, 170, 192):
        parts.append(line_el(430, y, 800, y, p["line"], width=0.6,
                             opacity=0.10, dash="1 5"))

    if shown:
        row_start = 100
        row_step = 19
        for index, item in enumerate(shown):
            y = row_start + index * row_step
            color = accent_color(theme, item["name"])
            name = item["name"].upper()
            ratio = item["touches"] / top if top else 0
            bar_width = max(3.0, 150.0 * ratio)
            parts.append(circle_el(42, y - 3.2, 2.0, fill=color))
            parts.append(text_el(52, y, name, ink, size=9.2, spacing=0.6))
            parts.append(rect_el(160, y - 6.2, 150, 4.2, p["line"], rx=2.1,
                                 opacity=0.13))
            parts.append(rect_el(160, y - 6.2, bar_width, 4.2, color, rx=2.1))
            parts.append(text_el(380, y, str(item["touches"]), muted, size=8.6,
                                 anchor="end"))
    elif activity.available:
        parts.append(text_el(52, 116, "NO PUBLIC COMMITS", ink, size=9.2,
                             spacing=1.2))
        parts.append(text_el(52, 134, "IN THE 90-DAY WINDOW", muted, size=8,
                             spacing=1.2))
        parts.append(line_el(430, 146, 800, 146, lav, width=0.8, opacity=0.45,
                             dash="2 5"))
        parts.append(text_el(615, 168, "AWAITING SIGNAL", muted, size=7.2,
                             anchor="middle", spacing=2.2))
        parts.append(circle_el(800, 146, 2.2, fill=amber))
    else:
        parts.append(text_el(52, 116, "NO ACTIVITY DATA", ink, size=9.2,
                             spacing=1.2))
        parts.append(text_el(52, 134, "COLLECTED IN THIS BUILD", muted, size=8,
                             spacing=1.2))
        parts.append(line_el(430, 146, 800, 146, muted, width=0.8, opacity=0.30,
                             dash="2 5"))
        parts.append(text_el(615, 168, "SOURCE UNAVAILABLE", muted, size=7.2,
                             anchor="middle", spacing=2.0))

    if shown:
        plot_x0 = 430.0
        plot_x1 = 800.0
        slot = (plot_x1 - plot_x0) / len(shown)
        centers = [plot_x0 + slot * (index + 0.5) for index in range(len(shown))]
        stems = []
        for index, item in enumerate(shown):
            x = centers[index]
            color = accent_color(theme, item["name"])
            ratio = item["touches"] / top if top else 0
            height = 16.0 + 84.0 * ratio
            parts.append(line_el(x, 192, x, 92, p["line"], width=0.6,
                                 opacity=0.08, dash="1 4"))
            for offset, factor, opacity in ((-3.5, 0.58, 0.28),
                                            (0.0, 1.0, 0.95),
                                            (3.5, 0.76, 0.38)):
                parts.append(line_el(x + offset, 192, x + offset,
                                     192 - height * factor, color,
                                     width=1.3, opacity=opacity, cap="round"))
            top_y = 192 - height
            stems.append((x, top_y))
            parts.append(circle_el(x, top_y, 2.4, fill=color))
            parts.append(circle_el(x, top_y, 5.2, stroke=color, width=0.6,
                                   opacity=0.20))
        parts.append(poly_el(stems, mint, width=0.8, opacity=0.28))

    if activity.available:
        if activity.partial:
            coverage = "%d COMMITS · %d REPOS · %d TOUCHES · PARTIAL" % (
                activity.commits, activity.repos, total,
            )
        else:
            coverage = "%d COMMITS · %d REPOS · %d TOUCHES" % (
                activity.commits, activity.repos, total,
            )
    else:
        coverage = "NO DATA SOURCE"
    parts.append(line_el(40, 208, 800, 208, p["line"], width=0.7, opacity=0.16))
    parts.append(text_el(40, 224, coverage, muted, size=7.0, spacing=1.2))
    parts.append(text_el(800, 224, source_label, muted, size=7.0, anchor="end",
                         spacing=1.2))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


LANGUAGE_MARKER = re.compile(r"<!-- pulse:languages -->[\s\S]*?<!-- /pulse:languages -->")


def language_summary(activity):
    if not activity.available:
        return "No activity data collected in this build"
    languages = activity.languages()
    if not languages:
        return "No public commits in the last 90 days"
    summary = " · ".join(
        "%s %d" % (item["name"], item["touches"]) for item in languages[:6]
    )
    if len(languages) > 6:
        summary += " · +%d more" % (len(languages) - 6)
    return summary


def update_readme(activity):
    with open(README, encoding="utf-8") as source:
        markdown = source.read()
    replacement = "<!-- pulse:languages -->%s<!-- /pulse:languages -->" % language_summary(activity)
    updated, count = LANGUAGE_MARKER.subn(replacement, markdown, count=1)
    if count != 1:
        raise SystemExit("README language markers not found")
    if updated != markdown:
        with open(README, "w", encoding="utf-8", newline="\n") as target:
            target.write(updated)


def main():
    activity = collect_activity()
    os.makedirs(ASSET_DIR, exist_ok=True)
    changed = []
    for theme in ("dark", "light"):
        hero_path = os.path.join(ASSET_DIR, "hero-%s.svg" % theme)
        signal_path = os.path.join(ASSET_DIR, "signal-%s.svg" % theme)
        if write_if_changed(hero_path, render_hero(theme)):
            changed.append(os.path.basename(hero_path))
        if write_if_changed(signal_path, render_signal(theme, activity)):
            changed.append(os.path.basename(signal_path))
    update_readme(activity)
    languages = activity.languages()
    summary = ", ".join("%s %d" % (item["name"], item["touches"])
                        for item in languages[:6]) or "none"
    print("activity source: %s" % activity.source)
    print("activity coverage: %d commits, %d repos, %d file touches%s"
          % (activity.commits, activity.repos, activity.touches(),
             " (partial)" if activity.partial else ""))
    print("languages: %s" % summary)
    print("updated assets: %s" % (", ".join(changed) if changed else "none"))


if __name__ == "__main__":
    main()
