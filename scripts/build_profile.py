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
from datetime import date, datetime, timedelta, timezone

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

PROJECTS = (
    {
        "key": "cloudforge",
        "index": "01",
        "name": "CLOUDFORGE",
        "lines": ("SELF-SERVICE CLOUD DEPLOYMENT", "& RELIABILITY PLATFORM"),
        "accent": "mint",
        "glyph": ((324, 82), (354, 69), (378, 88), (344, 102)),
    },
    {
        "key": "taskflow",
        "index": "02",
        "name": "TASKFLOW",
        "lines": ("FULL-STACK DEVOPS", "ON AWS"),
        "accent": "amber",
        "glyph": ((326, 74), (356, 86), (380, 74), (350, 102)),
    },
    {
        "key": "kubesage",
        "index": "03",
        "name": "KUBESAGE",
        "lines": ("AI-POWERED SRE AGENT", "KUBERNETES INCIDENT RESPONSE"),
        "accent": "lav",
        "glyph": ((322, 86), (350, 70), (380, 84), (350, 104)),
    },
    {
        "key": "azuremlops",
        "index": "04",
        "name": "AZURE MLOPS",
        "lines": ("END-TO-END MLOPS ON AZURE", "TERRAFORM + MLFLOW + AKS"),
        "accent": "mint",
        "glyph": ((320, 74), (354, 78), (380, 92), (340, 104)),
    },
)

STACK_LAYERS = (
    {
        "index": "01",
        "title": "CLOUD / DELIVERY",
        "accent": "mint",
        "items": ("AWS", "Azure", "Terraform", "Argo CD", "GitHub Actions"),
    },
    {
        "index": "02",
        "title": "RUNTIME",
        "accent": "amber",
        "items": ("Kubernetes", "k3s", "Docker", "Helm"),
    },
    {
        "index": "03",
        "title": "BUILD / OBSERVE",
        "accent": "lav",
        "items": ("Python", "FastAPI", "Django", "Django REST Framework",
                  "PostgreSQL", "Prometheus", "Grafana"),
    },
)

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")

LINK_ICONS = {
    "site": ("Website", "mint"),
    "email": ("Email", "amber"),
    "linkedin": ("LinkedIn", "lav"),
    "instagram": ("Instagram", "amber"),
    "github": ("GitHub", "ink"),
}

GITHUB_MARK = (
    "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385"
    ".6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61"
    "-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729"
    ".084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305"
    "3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93"
    "0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322"
    "3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405"
    "2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23"
    "1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0"
    "1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592"
    "24 12.297c0-6.627-5.373-12-12-12"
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


@dataclass
class Contributions:
    days: dict = field(default_factory=dict)
    source: str = "unavailable"
    partial: bool = False
    available: bool = False

    def ordered(self):
        return sorted(self.days.items())

    def through(self):
        return max(self.days) if self.days else None

    def total(self):
        return sum(self.days.values())

    def active_days(self):
        return sum(1 for count in self.days.values() if count > 0)

    def current_streak(self):
        if not self.days:
            return 0, None
        cursor = max(self.days)
        if self.days.get(cursor, 0) <= 0:
            cursor -= timedelta(days=1)
        end = cursor
        count = 0
        while self.days.get(cursor, 0) > 0:
            count += 1
            cursor -= timedelta(days=1)
        return count, (end if count else None)

    def longest_streak(self):
        best = 0
        current = 0
        previous = None
        for day, count in self.ordered():
            if count > 0 and previous is not None and day == previous + timedelta(days=1):
                current += 1
            elif count > 0:
                current = 1
            else:
                current = 0
            best = max(best, current)
            previous = day
        return best

    def weeks(self, limit=53):
        grouped = {}
        for day, count in self.ordered():
            start = day - timedelta(days=(day.weekday() + 1) % 7)
            grouped.setdefault(start, {})[day] = count
        columns = []
        for start in sorted(grouped):
            column = []
            for offset in range(7):
                day = start + timedelta(days=offset)
                column.append((day, grouped[start].get(day)))
            columns.append(column)
        return columns[-limit:]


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


def date_stamp(value):
    return value.strftime("%d %b %Y").upper()


def graphql_request(token, query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    headers = {
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "infrastructure-pulse-profile",
        "Authorization": "Bearer " + token,
    }
    request = urllib.request.Request(
        "https://api.github.com/graphql", data=body, headers=headers, method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        raise ApiError(exc.code, exc.reason) from exc
    except Exception as exc:
        raise ApiError("unknown", str(exc)) from exc
    if payload.get("errors"):
        message = payload["errors"][0].get("message", "GraphQL error")
        raise ApiError("graphql", message)
    return payload


def collect_contributions_graphql(token):
    now = datetime.now(timezone.utc)
    today = now.date()
    start = now - timedelta(days=364)
    query = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
""".strip()
    payload = graphql_request(token, query, {
        "login": LOGIN,
        "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    user = (payload.get("data") or {}).get("user")
    if not user:
        raise ApiError("graphql", "user not found")
    calendar = (user.get("contributionsCollection") or {}).get("contributionCalendar") or {}
    days = {}
    for week in calendar.get("weeks") or []:
        for item in week.get("contributionDays") or []:
            try:
                day = date.fromisoformat(item["date"])
            except (KeyError, ValueError):
                continue
            if start.date() <= day <= today:
                days[day] = int(item.get("contributionCount") or 0)
    if not days:
        raise ApiError("graphql", "empty contribution calendar")
    return Contributions(
        days=days,
        source="github-graphql",
        partial=len(days) < 350,
        available=True,
    )


def collect_contributions_html():
    url = "https://github.com/users/%s/contributions" % urllib.parse.quote(LOGIN, safe="")
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Infrastructure Pulse profile calendar)",
        "Accept": "text/html",
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read().decode("utf-8", "replace")
    cell_dates = {}
    for cell in re.findall(r"<td\b[^>]*data-date=\"[^\"]+\"[^>]*>", raw):
        date_match = re.search(r'data-date="([0-9-]+)"', cell)
        id_match = re.search(r'id="([^"]+)"', cell)
        if date_match and id_match:
            cell_dates[id_match.group(1)] = date.fromisoformat(date_match.group(1))
    tips = {}
    for match in re.finditer(
        r"<tool-tip\b[^>]*\bfor=\"([^\"]+)\"[^>]*>(.*?)</tool-tip>",
        raw, re.DOTALL,
    ):
        text = re.sub(r"<[^>]+>", "", match.group(2))
        text = " ".join(text.split())
        count_match = re.match(r"(\d+)\s+contribution", text)
        if text.startswith("No contributions"):
            tips[match.group(1)] = 0
        elif count_match:
            tips[match.group(1)] = int(count_match.group(1))
    today = datetime.now(timezone.utc).date()
    days = {}
    missing = 0
    for cell_id, day in cell_dates.items():
        if day > today:
            continue
        if cell_id not in tips:
            missing += 1
            continue
        days[day] = tips[cell_id]
    if not days:
        raise ApiError("html", "empty contribution calendar")
    return Contributions(
        days=days,
        source="github-contributions-html",
        partial=len(days) < 350 or missing > 0,
        available=True,
    )


def collect_contributions():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        try:
            return collect_contributions_graphql(token)
        except Exception as exc:
            print("warning: contribution GraphQL unavailable (%s); using public calendar"
                  % exc, file=sys.stderr)
    try:
        return collect_contributions_html()
    except Exception as exc:
        print("warning: contribution calendar unavailable (%s)" % exc, file=sys.stderr)
    return Contributions()


def accent_color(theme, language):
    palette = THEMES[theme]
    return palette[ACCENTS.get(language, "mint")]


def mix_hex(base, accent, ratio):
    base = base.lstrip("#")
    accent = accent.lstrip("#")
    channels = []
    for index in (0, 2, 4):
        start = int(base[index:index + 2], 16)
        end = int(accent[index:index + 2], 16)
        channels.append("%02X" % round(start + (end - start) * ratio))
    return "#" + "".join(channels)


def render_hero(theme):
    p = THEMES[theme]
    width = 840
    height = 324
    cx = 642
    cy = 158
    lens_radius = 96
    ink = p["ink"]
    muted = p["muted"]
    mint = p["mint"]
    amber = p["amber"]
    lav = p["lav"]
    now = datetime.now(timezone.utc)
    nepal_date = date_stamp(now + timedelta(hours=5, minutes=45))
    utc_date = date_stamp(now)

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="324" '
        'viewBox="0 0 840 324" role="img" aria-labelledby="hero-title hero-desc">',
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

    parts.append(
        '<circle cx="41" cy="38" r="7" fill="%s" opacity="0.18">'
        '<animate attributeName="opacity" values="0.08;0.34;0.08" dur="5s" '
        'repeatCount="indefinite"/></circle>' % mint
    )
    parts.append(circle_el(41, 38, 3.4, fill=mint))
    parts.append(text_el(54, 42, "INFRASTRUCTURE PULSE", mint, size=15.5,
                         spacing=2.2, weight="700"))
    parts.append(text_el(800, 34, "NEPAL / " + nepal_date, muted, size=10.0,
                         anchor="end", spacing=1.3))
    parts.append(text_el(800, 47, "SYNCED " + utc_date + " / AUTO DAILY", muted,
                         size=8.8, anchor="end", spacing=1.1, opacity=0.78))
    parts.append(line_el(40, 60, 800, 60, p["line"], width=1, opacity=0.28))

    parts.append(
        '<text x="40" y="126" font-family="%s" font-size="54" font-weight="700" '
        'letter-spacing="1.2" fill="%s">AAGAMAN<tspan fill="%s"> K.C.</tspan></text>'
        % (SANS, ink, mint)
    )
    parts.append(text_el(40, 154, "ASPIRING CLOUD & PLATFORM ENGINEER", muted,
                         size=11, spacing=2.3, weight="500"))
    parts.append(text_el(40, 186, "Designing the quiet layer between code and cloud.",
                         ink, size=14.5, family=SANS, opacity=0.80))
    parts.append(text_el(40, 211, "OPERATING LOOP", muted, size=9.5,
                         spacing=2.2, opacity=0.72))

    stations = [
        (44, "PLAN", mint),
        (152, "BUILD", mint),
        (260, "SHIP", amber),
        (368, "OBSERVE", lav),
    ]
    parts.append(line_el(stations[0][0], 229, stations[-1][0], 229, p["line"],
                         width=0.9, opacity=0.34))
    for x, label, color in stations:
        parts.append(circle_el(x, 229, 7.6, stroke=color, width=0.9, opacity=0.32))
        parts.append(circle_el(x, 229, 3.1, fill=color))
        parts.append(text_el(x, 251, label, muted, size=10.0, anchor="middle",
                             spacing=1.6))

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
        parts.append(text_el(x, y, label, muted, size=9.4, anchor=anchor,
                             spacing=1.3, opacity=0.90))

    parts.append(line_el(40, 270, 800, 270, p["line"], width=0.8,
                         opacity=0.14, dash="1 5"))

    def pulse_point(t):
        x = 40 + (800 - 40) * t
        base = 289 - 2.4 * math.sin(t * 19.0) - 1.4 * math.sin(t * 47.0 + 0.4)
        spike = 25.0 * math.exp(-((t - 0.79) / 0.022) ** 2)
        spike += 9.0 * math.exp(-((t - 0.18) / 0.030) ** 2)
        return x, base - spike

    pulse = [pulse_point(index / 279.0) for index in range(280)]
    pulse_d = "M " + " L ".join("%s %s" % (num(x), num(y)) for x, y in pulse)
    parts.append(line_el(40, 289, 800, 289, p["line"], width=0.7,
                         opacity=0.14, dash="1 4"))
    parts.append(path_el(pulse_d, mint, width=1.45, opacity=0.95))
    parts.append(
        '<circle r="3.6" fill="%s"><animateMotion dur="8s" repeatCount="indefinite" '
        'path="%s"/></circle>' % (amber, pulse_d)
    )
    for marker_t, color in ((0.18, lav), (0.50, mint), (0.79, amber)):
        marker_x, marker_y = pulse_point(marker_t)
        parts.append(circle_el(marker_x, marker_y, 6.2, stroke=color, width=0.8,
                               opacity=0.32))
        parts.append(circle_el(marker_x, marker_y, 2.6, fill=color))

    parts.append(text_el(40, 311, "GENERATED ARTWORK / SYSTEM SCHEMATIC", muted,
                         size=8.6, spacing=1.5, opacity=0.70))
    parts.append(text_el(800, 311, "NOT LIVE TELEMETRY", muted, size=8.6,
                         anchor="end", spacing=1.5, opacity=0.70))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_link_icon(theme, key):
    p = THEMES[theme]
    label, accent_key = LINK_ICONS[key]
    accent = p[accent_key]
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" '
        'viewBox="0 0 32 32" role="img" data-link="%s">' % key,
        "<title>%s</title>" % esc(label),
        rect_el(0.5, 0.5, 31, 31, p["panel"], rx=10),
        rect_el(0.5, 0.5, 31, 31, "none", rx=10, stroke=p["line"],
                stroke_width=0.6, opacity=0.3),
    ]
    if key == "site":
        parts.extend([
            circle_el(16, 16, 7.2, stroke=accent, width=1.5),
            path_el("M8.8 16h14.4", accent, width=1.5),
            path_el("M16 8.8c2.2 2.2 3.3 4.6 3.3 7.2S18.2 21 16 23.2"
                    "c-2.2-2.2-3.3-4.6-3.3-7.2S13.8 11 16 8.8z", accent,
                    width=1.3),
        ])
    elif key == "email":
        parts.extend([
            rect_el(8, 10.5, 16, 11.5, "none", rx=2, stroke=accent,
                    stroke_width=1.5),
            path_el("M8.6 12 16 17.3 23.4 12", accent, width=1.5),
        ])
    elif key == "linkedin":
        parts.extend([
            circle_el(11.4, 10.9, 1.35, fill=accent),
            rect_el(10.15, 13.2, 2.35, 8.5, accent, rx=1.1),
            path_el("M15.4 21.7v-8.5h2.2v1.2c.55-.85 1.55-1.45 2.9-1.45 "
                    "2.15 0 3.35 1.4 3.35 3.9v4.85h-2.4v-4.5c0-1.25-.5-2.05"
                    "-1.6-2.05-1.15 0-1.8.8-1.8 2.15v4.4z", accent, width=0,
                    fill=accent),
        ])
    elif key == "instagram":
        parts.extend([
            rect_el(8.8, 8.8, 14.4, 14.4, "none", rx=4.2, stroke=accent,
                    stroke_width=1.5),
            circle_el(16, 16, 3.5, stroke=accent, width=1.5),
            circle_el(21.3, 10.8, 1.05, fill=accent),
        ])
    elif key == "github":
        parts.append(
            '<g transform="translate(7 7) scale(0.75)">%s</g>'
            % path_el(GITHUB_MARK, accent, width=0, fill=accent)
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_signal(theme, activity, contributions):
    p = THEMES[theme]
    width = 840
    height = 272
    ink = p["ink"]
    muted = p["muted"]
    mint = p["mint"]
    amber = p["amber"]
    lav = p["lav"]
    languages = activity.languages()
    shown = languages[:6]
    top = shown[0]["touches"] if shown else 0
    total = activity.touches()
    sync = date_stamp(datetime.now(timezone.utc))
    contribution_total = contributions.total()
    active = contributions.active_days()
    longest = contributions.longest_streak()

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
        "github-api": "GITHUB API",
        "local-git": "LOCAL GIT",
        "unavailable": "UNAVAILABLE",
    }.get(activity.source, activity.source.upper())
    calendar_label = {
        "github-graphql": "GITHUB GRAPHQL",
        "github-contributions-html": "PUBLIC CALENDAR",
        "unavailable": "UNAVAILABLE",
    }.get(contributions.source, contributions.source.upper())

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="272" '
        'viewBox="0 0 840 272" role="img" aria-labelledby="signal-title signal-desc" '
        'data-source="%s" data-commits="%d" data-repos="%d" data-touches="%d" '
        'data-partial="%s" data-contribution-total="%d" '
        'data-active-days="%d" data-longest-streak="%d">'
        % (esc(activity.source), activity.commits, activity.repos, total,
           "true" if activity.partial else "false", contribution_total,
           active, longest),
        "<title id=\"signal-title\">Recent language activity, last 90 days</title>",
        "<desc id=\"signal-desc\">A compact signal board measured from files "
        "changed in public repository commits over the last 90 days. %s. "
        "Counts are file touches, not bytes or lines. %d total contributions "
        "across %d active days, longest streak %d. "
        "Sources: %s and %s.</desc>"
        % (esc(status), contribution_total, active, longest,
           esc(activity.source), esc(contributions.source)),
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
        circle_el(41, 38, 3.4, fill=amber if activity.partial or not activity.available else mint),
        text_el(54, 42, "RECENT LANGUAGE ACTIVITY", ink, size=14.5,
                spacing=2.0, weight="700"),
        text_el(800, 42, "LAST 90 DAYS / SYNC " + sync, muted, size=9.5,
                anchor="end", spacing=1.2),
        line_el(40, 60, 800, 60, p["line"], width=1, opacity=0.26),
        text_el(40, 84, "LANGUAGE", muted, size=8.8, spacing=2.0),
        text_el(560, 84, "FILE TOUCHES", muted, size=8.8, anchor="end",
                spacing=1.8),
        line_el(596, 76, 596, 238, p["line"], width=0.7, opacity=0.16),
        circle_el(604, 91, 2.4, fill=mint),
        text_el(614, 96, "PUBLIC CALENDAR", muted, size=8.8, spacing=1.4),
        text_el(614, 138, str(contribution_total), ink, size=38,
                family=SANS, weight="700"),
        text_el(790, 138, "CONTRIBUTIONS", muted, size=9.0, anchor="end",
                spacing=0.8),
        line_el(614, 166, 800, 166, p["line"], width=0.6, opacity=0.18),
        text_el(614, 187, "ACTIVE DAYS", muted, size=8.8, spacing=0.6),
        text_el(800, 187, str(active), ink, size=12.5,
                anchor="end", weight="600"),
        text_el(614, 211, "LONGEST STREAK", muted, size=8.8, spacing=0.6),
        text_el(800, 211, str(longest), ink, size=12.5, anchor="end", weight="600"),
        text_el(614, 235, "TRACKED WINDOW", muted, size=8.8, spacing=0.6),
        text_el(800, 235, "12 MONTHS", ink, size=12.5, anchor="end", weight="600"),
    ]

    if shown:
        row_start = 113
        row_step = 23
        for index, item in enumerate(shown):
            y = row_start + index * row_step
            color = accent_color(theme, item["name"])
            name = item["name"].upper()
            if len(name) > 18:
                name = name[:17] + "..."
            ratio = item["touches"] / top if top else 0
            bar_width = max(3.0, 250.0 * ratio)
            parts.append(circle_el(42, y - 4.0, 2.4, fill=color))
            parts.append(text_el(52, y, name, ink, size=11.5, spacing=0.5))
            parts.append(rect_el(196, y - 7.8, 250, 6.0, p["line"], rx=3.0,
                                 opacity=0.12))
            parts.append(rect_el(196, y - 7.8, bar_width, 6.0, color, rx=3.0))
            parts.append(text_el(560, y, str(item["touches"]), muted, size=11.0,
                                 anchor="end"))
    elif activity.available:
        parts.append(text_el(52, 132, "NO PUBLIC COMMITS", ink, size=12.0,
                             spacing=1.2))
        parts.append(text_el(52, 154, "IN THE 90-DAY WINDOW", muted, size=9.8,
                             spacing=1.2))
        parts.append(line_el(40, 180, 560, 180, lav, width=0.8, opacity=0.45,
                             dash="2 5"))
        parts.append(text_el(300, 204, "AWAITING SIGNAL", muted, size=9.5,
                             anchor="middle", spacing=2.2))
        parts.append(circle_el(560, 180, 2.6, fill=amber))
    else:
        parts.append(text_el(52, 132, "NO ACTIVITY DATA", ink, size=12.0,
                             spacing=1.2))
        parts.append(text_el(52, 154, "COLLECTED IN THIS BUILD", muted, size=9.8,
                             spacing=1.2))
        parts.append(line_el(40, 180, 560, 180, muted, width=0.8, opacity=0.30,
                             dash="2 5"))
        parts.append(text_el(300, 204, "SOURCE UNAVAILABLE", muted, size=9.5,
                             anchor="middle", spacing=2.0))

    if activity.available:
        if activity.partial:
            coverage = "%d COMMITS / %d REPOS / %d TOUCHES / PARTIAL" % (
                activity.commits, activity.repos, total,
            )
        else:
            coverage = "%d COMMITS / %d REPOS / %d TOUCHES" % (
                activity.commits, activity.repos, total,
            )
    else:
        coverage = "NO DATA SOURCE"
    parts.append(line_el(40, 242, 800, 242, p["line"], width=0.7, opacity=0.16))
    parts.append(text_el(40, 260, coverage, muted, size=9.0, spacing=1.2))
    parts.append(text_el(800, 260, "LANG " + source_label + " / CAL " + calendar_label,
                         muted, size=9.0, anchor="end", spacing=1.2))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_stack(theme):
    p = THEMES[theme]
    width = 840
    height = 226
    ink = p["ink"]
    muted = p["muted"]
    sync = date_stamp(datetime.now(timezone.utc))

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="226" '
        'viewBox="0 0 840 226" role="img" aria-labelledby="stack-title stack-desc">',
        "<title id=\"stack-title\">Stack and delivery surface</title>",
        "<desc id=\"stack-desc\">Cloud and delivery: AWS, Azure, Terraform, "
        "Argo CD, GitHub Actions. Runtime: Kubernetes, k3s, Docker, Helm. "
        "Build and observe: Python, FastAPI, Django, Django REST Framework, "
        "PostgreSQL, Prometheus, Grafana.</desc>",
        "<defs>",
        '<pattern id="stack-dots-%s" width="18" height="18" '
        'patternUnits="userSpaceOnUse">%s</pattern>'
        % (theme, circle_el(1.2, 1.2, 0.9, fill=p["grid"],
                            opacity=0.09 if theme == "dark" else 0.07)),
        "</defs>",
        rect_el(0, 0, width, height, p["bg"], rx=18),
        rect_el(1, 1, width - 2, height - 2, "url(#stack-dots-%s)" % theme, rx=17),
        rect_el(0.5, 0.5, width - 1, height - 1, "none", rx=18,
                stroke=p["line"], stroke_width=1.0, opacity=0.26),
        circle_el(41, 38, 3.4, fill=p["amber"]),
        text_el(54, 42, "STACK / DELIVERY SURFACE", ink, size=14.5,
                spacing=2.0, weight="700"),
        text_el(800, 42, "THREE LAYERS / ONE OPERATING LOOP", muted, size=9.5,
                anchor="end", spacing=1.2),
        line_el(40, 60, 800, 60, p["line"], width=1, opacity=0.26),
    ]

    bus_x = 206
    parts.append(line_el(bus_x, 82, bus_x, 182, p["line"], width=0.8, opacity=0.22))
    rows = (92, 138, 184)
    for index, layer in enumerate(STACK_LAYERS):
        y = rows[index]
        accent = p[layer["accent"]]
        parts.append(circle_el(bus_x, y - 4, 3.2, fill=accent))
        parts.append(circle_el(bus_x, y - 4, 7.2, stroke=accent, width=0.7,
                               opacity=0.24))
        parts.append(text_el(40, y, layer["index"], muted, size=9.0,
                             spacing=1.2))
        parts.append(text_el(68, y, layer["title"], ink, size=12.0,
                             weight="600", spacing=1.1))
        cursor = 224.0
        for item in layer["items"]:
            chip_width = 20.0 + len(item) * 5.75
            parts.append(rect_el(cursor, y - 18, chip_width, 27, p["panel"], rx=13.5,
                                 stroke=p["line"], stroke_width=0.8, opacity=0.90))
            parts.append(circle_el(cursor + 9, y - 4.5, 2.0, fill=accent))
            parts.append(text_el(cursor + 15, y, item, ink, size=9.8,
                                 spacing=0.2))
            cursor += chip_width + 7.0

    parts.append(line_el(40, 198, 800, 198, p["line"], width=0.7, opacity=0.16))
    parts.append(text_el(40, 216, "SELECTED TOOLING / PROFILE CONTEXT", muted,
                         size=8.5, spacing=1.2))
    parts.append(text_el(800, 216, "SYNC " + sync + " / AUTO DAILY", muted,
                         size=8.5, anchor="end", spacing=1.2))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_project_card(theme, project):
    p = THEMES[theme]
    width = 408
    height = 176
    ink = p["ink"]
    muted = p["muted"]
    accent = p[project["accent"]]
    card_bg = mix_hex(p["panel"], accent, 0.13 if theme == "dark" else 0.10)
    card_edge = mix_hex(p["line"], accent, 0.34)
    name = project["name"]
    lines = project["lines"]
    sync = date_stamp(datetime.now(timezone.utc))

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="408" height="176" '
        'viewBox="0 0 408 176" role="img" aria-labelledby="project-title project-desc" '
        'data-project="%s">' % project["key"],
        "<title id=\"project-title\">%s</title>" % esc(name.title()),
        "<desc id=\"project-desc\">Selected system %s: %s.</desc>"
        % (esc(project["index"]), esc(" ".join(lines))),
        "<defs>",
        '<pattern id="project-dots-%s-%s" width="18" height="18" '
        'patternUnits="userSpaceOnUse">%s</pattern>'
        % (theme, project["key"], circle_el(1.2, 1.2, 0.9, fill=p["grid"],
                                             opacity=0.08 if theme == "dark" else 0.06)),
        "</defs>",
        rect_el(0, 0, width, height, card_bg, rx=16),
        rect_el(1, 1, width - 2, height - 2,
                "url(#project-dots-%s-%s)" % (theme, project["key"]), rx=15),
        rect_el(0.5, 0.5, width - 1, height - 1, "none", rx=16,
                stroke=card_edge, stroke_width=1.0,
                opacity=0.55 if theme == "dark" else 0.45),
        line_el(22, 1.7, width - 22, 1.7, accent, width=1.2,
                opacity=0.55 if theme == "dark" else 0.45),
        text_el(384, 157, project["index"], accent, size=68,
                anchor="end", family=SANS, weight="700", opacity=0.07),
        circle_el(28, 27, 2.8, fill=accent),
        text_el(39, 30, "SELECTED SYSTEM / " + project["index"], muted, size=8.8,
                spacing=1.2),
        text_el(384, 30, "REPOSITORY", muted, size=8.2, anchor="end", spacing=1.1),
        text_el(28, 76, name, ink, size=23.5, family=SANS, weight="700",
                spacing=0.8),
    ]

    for index, text in enumerate(lines):
        parts.append(text_el(28, 99 + index * 16, text, muted, size=10.3,
                             spacing=0.7))
    parts.append(line_el(28, 135, 264, 135, p["line"], width=0.8, opacity=0.20))
    parts.append(text_el(28, 154, "VIEW REPOSITORY ->", accent, size=9.6,
                         spacing=1.0, weight="600"))
    parts.append(text_el(384, 154, "SYNC " + sync, muted, size=7.8,
                         anchor="end", spacing=0.8, opacity=0.72))

    glyph = project["glyph"]
    for index in range(len(glyph)):
        x1, y1 = glyph[index]
        x2, y2 = glyph[(index + 1) % len(glyph)]
        parts.append(line_el(x1, y1, x2, y2, accent, width=0.8, opacity=0.35))
    for x, y in glyph:
        parts.append(circle_el(x, y, 5.4, stroke=accent, width=0.7, opacity=0.28))
        parts.append(circle_el(x, y, 2.1, fill=accent))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def contribution_level(count):
    if count <= 0:
        return 0
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 10:
        return 3
    return 4


def contribution_colors(theme):
    if theme == "dark":
        return ("#182832", "#254B47", "#337466", "#55B69F", THEMES[theme]["amber"])
    return ("#E2EBE5", "#CFE4DC", "#9CCFC1", "#5BA994", THEMES[theme]["amber"])


def render_heatmap(theme, contributions):
    p = THEMES[theme]
    width = 840
    height = 286
    ink = p["ink"]
    muted = p["muted"]
    mint = p["mint"]
    amber = p["amber"]
    lav = p["lav"]
    colors = contribution_colors(theme)
    now = datetime.now(timezone.utc)
    sync = date_stamp(now)
    through = contributions.through()
    through_label = date_stamp(through) if through else "NO CALENDAR DATA"
    current, streak_end = contributions.current_streak()
    longest = contributions.longest_streak()
    active = contributions.active_days()
    total = contributions.total()
    total_days = len(contributions.days)
    source_label = {
        "github-graphql": "GITHUB GRAPHQL",
        "github-contributions-html": "PUBLIC CALENDAR",
        "unavailable": "UNAVAILABLE",
    }.get(contributions.source, contributions.source.upper())
    streak_label = date_stamp(streak_end) if streak_end else "NO ACTIVE STREAK"
    coverage_note = " Partial coverage." if contributions.partial else ""
    if not contributions.available:
        status = "Contribution calendar unavailable in this build."
    else:
        status = ("%d contributions across %d active days in the displayed calendar. "
                  "Current streak %d days through %s. Longest streak %d days. "
                  "Current streak counts consecutive active days ending on the latest "
                  "calendar day, or the day before when the latest day has no activity. "
                  "Source: %s.%s"
                  % (total, active, current, streak_label, longest,
                     contributions.source, coverage_note))

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="286" '
        'viewBox="0 0 840 286" role="img" aria-labelledby="heatmap-title heatmap-desc" '
        'data-source="%s" data-total="%d" data-current-streak="%d" '
        'data-longest-streak="%d" data-active-days="%d" data-days="%d" '
        'data-through="%s" data-streak-through="%s" data-partial="%s">'
        % (esc(contributions.source), total, current, longest, active, total_days,
           through.isoformat() if through else "none",
           streak_end.isoformat() if streak_end else "none",
           "true" if contributions.partial else "false"),
        "<title id=\"heatmap-title\">Contribution pulse and streak, last 12 months</title>",
        "<desc id=\"heatmap-desc\">%s</desc>" % esc(status),
        "<defs>",
        '<pattern id="heat-dots-%s" width="18" height="18" '
        'patternUnits="userSpaceOnUse">%s</pattern>'
        % (theme, circle_el(1.2, 1.2, 0.9, fill=p["grid"],
                            opacity=0.09 if theme == "dark" else 0.07)),
        "</defs>",
        rect_el(0, 0, width, height, p["bg"], rx=18),
        rect_el(1, 1, width - 2, height - 2, "url(#heat-dots-%s)" % theme, rx=17),
        rect_el(0.5, 0.5, width - 1, height - 1, "none", rx=18,
                stroke=p["line"], stroke_width=1.0, opacity=0.26),
        circle_el(41, 38, 3.4, fill=amber if contributions.partial or not contributions.available else mint),
        text_el(54, 42, "CONTRIBUTION PULSE", ink, size=14.5,
                spacing=2.0, weight="700"),
        text_el(800, 42, "PUBLIC CALENDAR / SYNC " + sync, muted, size=9.5,
                anchor="end", spacing=1.2),
        line_el(40, 60, 800, 60, p["line"], width=1, opacity=0.26),
        line_el(676, 76, 676, 246, p["line"], width=0.7, opacity=0.16),
        text_el(696, 92, "CURRENT STREAK", muted, size=9.5, spacing=1.6),
        text_el(696, 136, str(current), ink, size=42, family=SANS, weight="700"),
        text_el(790, 136, "DAYS", muted, size=10.5, anchor="end", spacing=1.2),
        text_el(696, 156, "THROUGH " + streak_label, muted, size=8.5,
                spacing=1.0),
        line_el(696, 168, 800, 168, p["line"], width=0.6, opacity=0.18),
        text_el(696, 188, "LONGEST STREAK", muted, size=8.9, spacing=0.8),
        text_el(800, 188, str(longest), ink, size=13, anchor="end", weight="600"),
        text_el(696, 212, "ACTIVE DAYS", muted, size=8.9, spacing=0.8),
        text_el(800, 212, str(active), ink, size=13, anchor="end", weight="600"),
        text_el(696, 236, "CALENDAR TOTAL", muted, size=8.9, spacing=0.8),
        text_el(800, 236, str(total), ink, size=13, anchor="end", weight="600"),
    ]

    months = []
    grid_x = 48.0
    grid_y = 88.0
    pitch = 11.4
    cell = 9.0
    weeks = contributions.weeks(53)
    for col, week in enumerate(weeks):
        first = next((day for day, value in week if value is not None), None)
        if first is not None:
            month = MONTHS[first.month - 1]
            if not months or months[-1][0] != month:
                months.append((month, grid_x + col * pitch + cell / 2.0))
        for row, (day, value) in enumerate(week):
            if value is None:
                continue
            level = contribution_level(value)
            parts.append(tag(
                "rect", None,
                x=num(grid_x + col * pitch),
                y=num(grid_y + row * pitch),
                width=num(cell),
                height=num(cell),
                rx=num(2.0),
                fill=colors[level],
                data_date=day.isoformat(),
                data_count=str(value),
                data_level=str(level),
            ))
    for month, x in months:
        parts.append(text_el(x, 80, month, muted, size=8.2, anchor="middle",
                             spacing=0.6))
    for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
        parts.append(text_el(40, grid_y + row * pitch + cell / 2.0 + 3.0,
                             label, muted, size=7.8, anchor="end", spacing=0.4))

    if through is not None:
        latest_day = max(contributions.days)
        for col, week in enumerate(weeks):
            for row, (day, value) in enumerate(week):
                if day == latest_day:
                    x = grid_x + col * pitch
                    y = grid_y + row * pitch
                    parts.append(
                        '<rect x="%s" y="%s" width="%s" height="%s" rx="2" '
                        'fill="none" stroke="%s" stroke-width="0.9" opacity="0.75">'
                        '<animate attributeName="opacity" values="0.30;0.95;0.30" '
                        'dur="3.6s" repeatCount="indefinite"/></rect>'
                        % (num(x - 1.2), num(y - 1.2), num(cell + 2.4),
                           num(cell + 2.4), amber)
                    )

    parts.append(text_el(40, 192, "LESS", muted, size=8.4, spacing=1.2))
    legend_x = 76.0
    for index, color in enumerate(colors):
        parts.append(rect_el(legend_x + index * 13, 183, 9, 9, color, rx=2.0))
    parts.append(text_el(legend_x + 5 * 13 + 4, 192, "MORE", muted, size=8.4,
                         spacing=1.2))
    parts.append(line_el(40, 252, 800, 252, p["line"], width=0.7, opacity=0.16))
    parts.append(text_el(40, 270, "LAST 12 MONTHS / PUBLIC CONTRIBUTION CALENDAR",
                         muted, size=8.6, spacing=1.0))
    parts.append(text_el(800, 270, "THROUGH " + through_label + " / SOURCE " + source_label,
                         muted, size=8.6, anchor="end", spacing=1.0))
    if not contributions.available:
        parts.append(rect_el(48, 88, 616, 74, "none", rx=6,
                             stroke=lav, stroke_width=0.8, opacity=0.40, dash="2 5"))
        parts.append(text_el(356, 130, "NO CALENDAR DATA", muted, size=12,
                             anchor="middle", spacing=2.4))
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
    contributions = collect_contributions()
    os.makedirs(ASSET_DIR, exist_ok=True)
    changed = []
    for theme in ("dark", "light"):
        renders = {
            "hero-%s.svg" % theme: render_hero(theme),
            "signal-%s.svg" % theme: render_signal(theme, activity, contributions),
            "stack-%s.svg" % theme: render_stack(theme),
            "heatmap-%s.svg" % theme: render_heatmap(theme, contributions),
        }
        for project in PROJECTS:
            renders["project-%s-%s.svg" % (project["key"], theme)] = (
                render_project_card(theme, project)
            )
        for link in LINK_ICONS:
            renders["link-%s-%s.svg" % (link, theme)] = render_link_icon(theme, link)
        for name, content in renders.items():
            path = os.path.join(ASSET_DIR, name)
            if write_if_changed(path, content):
                changed.append(name)
    update_readme(activity)
    languages = activity.languages()
    summary = ", ".join("%s %d" % (item["name"], item["touches"])
                        for item in languages[:6]) or "none"
    current, streak_end = contributions.current_streak()
    print("activity source: %s" % activity.source)
    print("activity coverage: %d commits, %d repos, %d file touches%s"
          % (activity.commits, activity.repos, activity.touches(),
             " (partial)" if activity.partial else ""))
    print("languages: %s" % summary)
    print("contributions: %d total, %d active days, streak %d (through %s), "
          "longest %d, source %s%s"
          % (contributions.total(), contributions.active_days(), current,
             streak_end or "n/a", contributions.longest_streak(),
             contributions.source,
             " (partial)" if contributions.partial else ""))
    print("updated assets: %s" % (", ".join(sorted(changed)) if changed else "none"))


if __name__ == "__main__":
    main()
