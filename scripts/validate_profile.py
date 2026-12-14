#!/usr/bin/env python3
import glob
import os
import re
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
README = os.path.join(ROOT, "README.md")
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")

REQUIRED_ASSETS = [
    "hero-dark.svg", "hero-light.svg",
    "stack-dark.svg", "stack-light.svg",
    "heatmap-dark.svg", "heatmap-light.svg",
    "project-cloudforge-dark.svg", "project-cloudforge-light.svg",
    "project-taskflow-dark.svg", "project-taskflow-light.svg",
    "project-kubesage-dark.svg", "project-kubesage-light.svg",
    "project-azuremlops-dark.svg", "project-azuremlops-light.svg",
    "signal-dark.svg", "signal-light.svg",
    "link-site-dark.svg", "link-site-light.svg",
    "link-email-dark.svg", "link-email-light.svg",
    "link-linkedin-dark.svg", "link-linkedin-light.svg",
    "link-instagram-dark.svg", "link-instagram-light.svg",
    "link-github-dark.svg", "link-github-light.svg",
]
SVG_FAMILIES = ("hero", "stack", "signal", "heatmap",
                "project-cloudforge", "project-taskflow",
                "project-kubesage", "project-azuremlops",
                "link-site", "link-email", "link-linkedin", "link-instagram",
                "link-github")
LINK_ICONS = ("site", "email", "linkedin", "instagram", "github")
PROJECT_KEYS = ("cloudforge", "taskflow", "kubesage", "azuremlops")
PROJECT_NAMES = {
    "cloudforge": "CLOUDFORGE",
    "taskflow": "TASKFLOW",
    "kubesage": "KUBESAGE",
    "azuremlops": "AZURE MLOPS",
}
THEMES = ("dark", "light")
CONTRIBUTION_SOURCES = ("github-graphql", "github-contributions-html", "unavailable")


def fail(message):
    print("FAIL: " + message)
    sys.exit(1)


def ok(message):
    print("ok: " + message)


def read(path):
    with open(path, encoding="utf-8") as source:
        return source.read()


def local_asset_path(reference):
    clean = reference.split("#", 1)[0].split("?", 1)[0]
    if clean.startswith("./"):
        clean = clean[2:]
    return os.path.normpath(os.path.join(ROOT, clean))


def validate_python():
    proc = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", os.path.join(ROOT, "scripts")],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr)
        fail("python -m compileall scripts")
    ok("python -m compileall scripts")


def validate_git_state():
    proc = subprocess.run(
        ["git", "diff", "--check"], cwd=ROOT, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr)
        fail("git diff --check")
    ok("git diff --check")
    if os.environ.get("CHECK_REMOTE_BRANCHES") == "1":
        proc = subprocess.run(
            ["git", "ls-remote", "--heads", "origin"],
            cwd=ROOT, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            fail("git ls-remote --heads origin: " + proc.stderr.strip())
        heads = sorted(
            line.split("\t", 1)[1].strip()
            for line in proc.stdout.splitlines()
            if "\t" in line
        )
        if heads != ["refs/heads/main"]:
            fail("remote branches must be exactly main, found: " + ", ".join(heads))
        ok("remote branches: main only")


def current_streak(days):
    if not days:
        return 0
    cursor = max(days)
    if days.get(cursor, 0) <= 0:
        cursor -= timedelta(days=1)
    count = 0
    while days.get(cursor, 0) > 0:
        count += 1
        cursor -= timedelta(days=1)
    return count


def current_streak_end(days):
    if not days:
        return None
    cursor = max(days)
    if days.get(cursor, 0) <= 0:
        cursor -= timedelta(days=1)
    end = cursor
    count = 0
    while days.get(cursor, 0) > 0:
        count += 1
        cursor -= timedelta(days=1)
    return end if count else None


def longest_streak(days):
    best = 0
    current = 0
    previous = None
    for day in sorted(days):
        if days[day] > 0 and previous is not None and day == previous + timedelta(days=1):
            current += 1
        elif days[day] > 0:
            current = 1
        else:
            current = 0
        best = max(best, current)
        previous = day
    return best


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


def heatmap_days(raw):
    days = {}
    for cell in re.findall(r"<rect\b[^>]*data-date=\"[^\"]+\"[^>]*>", raw):
        date_match = re.search(r'data-date="([0-9-]+)"', cell)
        count_match = re.search(r'data-count="([0-9]+)"', cell)
        level_match = re.search(r'data-level="([0-4])"', cell)
        if not (date_match and count_match and level_match):
            fail("heatmap cell is missing date, count, or level")
        day = date.fromisoformat(date_match.group(1))
        if day in days:
            fail("duplicate heatmap date: " + day.isoformat())
        count = int(count_match.group(1))
        level = int(level_match.group(1))
        if level != contribution_level(count):
            fail("heatmap level does not match count for " + day.isoformat())
        days[day] = count
    return days


def validate_heatmap(root, raw):
    source = root.get("data-source")
    if source not in CONTRIBUTION_SOURCES:
        fail("heatmap has an invalid data-source")
    if root.get("data-partial") not in ("true", "false"):
        fail("heatmap has an invalid data-partial")
    for attr in ("data-total", "data-current-streak", "data-longest-streak",
                 "data-active-days", "data-days"):
        if not (root.get(attr) or "").isdigit():
            fail("heatmap has invalid " + attr)
    days = heatmap_days(raw)
    total = sum(days.values())
    active = sum(1 for count in days.values() if count > 0)
    longest = longest_streak(days)
    current = current_streak(days)
    through = max(days).isoformat() if days else "none"
    checks = {
        "data-total": total,
        "data-active-days": active,
        "data-longest-streak": longest,
        "data-current-streak": current,
        "data-days": len(days),
    }
    for attr, expected in checks.items():
        if int(root.get(attr)) != expected:
            fail("heatmap %s is %s, expected %d" % (attr, root.get(attr), expected))
    if root.get("data-through") != through:
        fail("heatmap data-through does not match the latest cell")
    streak_end = current_streak_end(days)
    expected_streak_through = streak_end.isoformat() if streak_end else "none"
    if root.get("data-streak-through") != expected_streak_through:
        fail("heatmap data-streak-through does not match the current streak")
    if source == "unavailable":
        if days or total or active or longest or current:
            fail("unavailable heatmap must not contain contribution data")
    elif not days:
        fail("available heatmap has no contribution cells")


def validate_assets():
    for name in REQUIRED_ASSETS:
        path = os.path.join(ASSETS, name)
        if not os.path.isfile(path):
            fail("missing generated asset: " + name)
    present = sorted(os.path.basename(path) for path in glob.glob(os.path.join(ASSETS, "*.svg")))
    if present != sorted(REQUIRED_ASSETS):
        fail("assets directory must contain exactly the required generated SVGs")
    ok("required generated assets exist")

    svg_files = sorted(glob.glob(os.path.join(ASSETS, "*.svg")))
    parsed = {}
    raw_by_path = {}
    for path in svg_files:
        raw = read(path)
        if "\ufffd" in raw:
            fail("replacement characters found in " + os.path.basename(path))
        try:
            root = ET.parse(path).getroot()
        except Exception as exc:
            fail("invalid SVG XML in %s: %s" % (os.path.basename(path), exc))
        if not root.tag.endswith("svg"):
            fail("root element is not svg: " + os.path.basename(path))
        width = root.get("width")
        height = root.get("height")
        view_box = root.get("viewBox")
        if not width or not height or not view_box:
            fail("SVG missing width, height, or viewBox: " + os.path.basename(path))
        if "<script" in raw.lower() or "onload=" in raw.lower():
            fail("script content found in " + os.path.basename(path))
        if re.search(r'https?://(?!www\.w3\.org/2000/svg)', raw):
            fail("external URL found in " + os.path.basename(path))
        if "xlink:href" in raw or re.search(r'\shref="', raw):
            fail("linked resource found in " + os.path.basename(path))
        ids = set(re.findall(r'\sid="([^"]+)"', raw))
        refs = set(re.findall(r"url\(#([^)]+)\)", raw))
        missing = refs - ids
        if missing:
            fail("unresolved SVG references in %s: %s"
                 % (os.path.basename(path), ", ".join(sorted(missing))))
        parsed[path] = root
        raw_by_path[path] = raw
    ok("SVG XML, safety, and internal references (%d files)" % len(svg_files))

    for theme in THEMES:
        hero = parsed[os.path.join(ASSETS, "hero-%s.svg" % theme)]
        hero_text = " ".join(hero.itertext())
        if "AAGAMAN" not in hero_text or "INFRASTRUCTURE PULSE" not in hero_text:
            fail("hero-%s.svg lacks profile identity text" % theme)
        if "NOT LIVE TELEMETRY" not in hero_text:
            fail("hero-%s.svg must state that artwork is not live telemetry" % theme)
        if "AUTO DAILY" not in hero_text or "NEPAL" not in hero_text:
            fail("hero-%s.svg lacks the sync/time treatment" % theme)

        stack = parsed[os.path.join(ASSETS, "stack-%s.svg" % theme)]
        stack_text = " ".join(stack.itertext())
        for token in ("STACK / DELIVERY SURFACE", "CLOUD / DELIVERY", "RUNTIME",
                      "BUILD / OBSERVE", "AWS", "Grafana"):
            if token not in stack_text:
                fail("stack-%s.svg missing %s" % (theme, token))

        signal = parsed[os.path.join(ASSETS, "signal-%s.svg" % theme)]
        if signal.get("data-source") not in ("github-api", "local-git", "unavailable"):
            fail("signal-%s.svg has an invalid data-source" % theme)
        if signal.get("data-partial") not in ("true", "false"):
            fail("signal-%s.svg has an invalid data-partial" % theme)
        for attr in ("data-commits", "data-repos", "data-touches",
                     "data-contribution-total", "data-active-days",
                     "data-longest-streak"):
            if not (signal.get(attr) or "").isdigit():
                fail("signal-%s.svg has invalid %s" % (theme, attr))
        signal_text = " ".join(signal.itertext())
        if "CURRENT STREAK" in signal_text or "THROUGH " in signal_text:
            fail("signal-%s.svg must not include current streak details" % theme)

        heatmap = parsed[os.path.join(ASSETS, "heatmap-%s.svg" % theme)]
        validate_heatmap(heatmap, raw_by_path[os.path.join(ASSETS, "heatmap-%s.svg" % theme)])
        expected = {
            "data-contribution-total": heatmap.get("data-total"),
            "data-active-days": heatmap.get("data-active-days"),
            "data-longest-streak": heatmap.get("data-longest-streak"),
        }
        for attr, value in expected.items():
            if signal.get(attr) != value:
                fail("signal-%s.svg %s disagrees with the heatmap" % (theme, attr))

        for link in LINK_ICONS:
            icon = parsed[os.path.join(ASSETS, "link-%s-%s.svg" % (link, theme))]
            if icon.get("data-link") != link:
                fail("link-%s-%s.svg has the wrong data-link" % (link, theme))

        for project in PROJECT_KEYS:
            card = parsed[os.path.join(ASSETS, "project-%s-%s.svg" % (project, theme))]
            if card.get("data-project") != project:
                fail("project-%s-%s.svg has the wrong data-project" % (project, theme))
            card_text = " ".join(card.itertext())
            if PROJECT_NAMES[project] not in card_text or "VIEW REPOSITORY" not in card_text:
                fail("project-%s-%s.svg lacks its project identity" % (project, theme))
    ok("SVG identity, stack, project, and contribution metadata")

    for family in SVG_FAMILIES:
        dark = parsed[os.path.join(ASSETS, "%s-dark.svg" % family)]
        light = parsed[os.path.join(ASSETS, "%s-light.svg" % family)]
        dark_text = " ".join(" ".join(dark.itertext()).split())
        light_text = " ".join(" ".join(light.itertext()).split())
        if dark_text != light_text:
            fail("%s dark and light variants contain different text" % family)
        if read(os.path.join(ASSETS, "%s-dark.svg" % family)) == read(
                os.path.join(ASSETS, "%s-light.svg" % family)):
            fail("%s dark and light variants are identical" % family)
        if family == "signal":
            for attr in ("data-source", "data-commits", "data-repos",
                         "data-touches", "data-partial",
                         "data-contribution-total", "data-active-days",
                         "data-longest-streak"):
                if dark.get(attr) != light.get(attr):
                    fail("signal variants disagree on " + attr)
        if family == "heatmap":
            for attr in ("data-source", "data-total", "data-current-streak",
                         "data-longest-streak", "data-active-days", "data-days",
                         "data-through", "data-streak-through", "data-partial"):
                if dark.get(attr) != light.get(attr):
                    fail("heatmap variants disagree on " + attr)
        if family.startswith("project-"):
            if dark.get("data-project") != light.get("data-project"):
                fail(family + " variants disagree on data-project")
    ok("dark and light variants are consistent")

    forbidden = re.compile(
        r"\b(uptime|sla|healthy|operational|deployments per|requests per|"
        r"cpu usage|memory usage|latency)\b", re.IGNORECASE,
    )
    for path in svg_files:
        hit = forbidden.search(read(path))
        if hit:
            fail("possibly fabricated infrastructure claim '%s' in %s"
                 % (hit.group(0), os.path.basename(path)))
    ok("no fabricated telemetry claims in SVG assets")

    requirement_path = os.path.join(ROOT, "requirements.txt")
    if not os.path.isfile(requirement_path):
        fail("requirements.txt missing")
    if "PyYAML" not in read(requirement_path):
        fail("requirements.txt must include PyYAML")
    ok("runtime dependencies declared")


def validate_readme():
    if not os.path.isfile(README):
        fail("README.md missing")
    markdown = read(README)
    if "\ufffd" in markdown:
        fail("README contains replacement characters")
    lines = markdown.splitlines()
    if len(lines) > 80:
        fail("README.md is not compact: %d lines" % len(lines))
    if markdown.count("<!-- pulse:languages -->") != 1:
        fail("README must contain exactly one language marker opening")
    if markdown.count("<!-- /pulse:languages -->") != 1:
        fail("README must contain exactly one language marker closing")
    if "<details" in markdown.lower():
        fail("README must not include the old methodology details block")

    match = re.search(
        r"<!-- pulse:languages -->([\s\S]*?)<!-- /pulse:languages -->", markdown,
    )
    if not match:
        fail("README language markers are malformed")
    marker = match.group(1).strip()
    if not marker or marker.lower() == "pending":
        fail("README language marker has no generated data")
    normalized = marker.replace("\u00b7", "/")
    data_pattern = re.compile(
        r"^[A-Za-z0-9+#. ]+ \d+(?: / [A-Za-z0-9+#. ]+ \d+)*(?: / \+\d+ more)?$"
    )
    no_data_pattern = re.compile(
        r"^(No activity data collected in this build|No public commits in the last 90 days)$"
    )
    if not (data_pattern.match(normalized) or no_data_pattern.match(marker)):
        fail("README language marker content is malformed: " + marker)

    required_text = [
        "Aagaman K.C.", "Cloud & Platform Engineer", "CloudForge", "TaskFlow",
        "AWS", "Azure", "Terraform", "Kubernetes", "k3s", "Helm", "Argo CD",
        "Python", "FastAPI", "Django", "Django REST Framework", "PostgreSQL",
        "GitHub Actions", "Prometheus", "Grafana", "aagamankc.com.np",
        "kcaagaman4@gmail.com", "linkedin.com/in/", "instagram.com/",
        "https://github.com/Aagaman-kc",
        "KubeSage", "azure-mlops-pipeline",
        "CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform",
        "TaskFlow-FullStack-DevOps-on-AWS",
    ]
    for token in required_text:
        if token not in markdown:
            fail("README missing required content: " + token)

    if "<td nowrap" not in markdown:
        fail("README project rail must use a nowrap table row for horizontal scroll")

    for name in REQUIRED_ASSETS:
        if name not in markdown:
            fail("README does not reference generated asset: " + name)

    references = set(re.findall(r'(?:src|srcset)="([^"]+)"', markdown))
    references.update(re.findall(r'href="([^"]+)"', markdown))
    references.update(re.findall(r"\]\(([^)]+)\)", markdown))
    checked = 0
    for reference in sorted(references):
        if reference.startswith(("http://", "https://", "mailto:")):
            parsed = urllib.parse.urlparse(reference)
            if parsed.scheme in ("http", "https") and not parsed.netloc:
                fail("invalid external URL: " + reference)
            continue
        target = local_asset_path(reference)
        if not os.path.isfile(target):
            fail("README references missing local asset: " + reference)
        checked += 1
    if checked < len(REQUIRED_ASSETS):
        fail("README should reference all generated assets")
    ok("README content, marker, and local asset references")

    for tag_name in ("a", "picture", "div", "p", "sub", "table", "tr", "td"):
        open_count = len(re.findall(r"<%s(?=[\s>])" % re.escape(tag_name), markdown))
        close_count = markdown.count("</%s>" % tag_name)
        if open_count != close_count:
            fail("unbalanced <%s> tags in README" % tag_name)
    ok("README HTML tag balance")

    forbidden = [
        "github-readme-stats", "streak-stats", "github-profile-trophy",
        "contrib.rocks", "profile-summary-for-github", "snake", "gh-pages",
        "generated-assets", "contributions graph",
        "how the recent-language signal is measured", "every run reads commits",
        "Regenerated daily from public commit evidence",
    ]
    lowered = markdown.lower()
    for token in forbidden:
        if token.lower() in lowered:
            fail("README contains removed or forbidden element: " + token)
    for asset in ("pulse-dark.svg", "pulse-light.svg"):
        if asset in markdown:
            fail("README still references obsolete asset: " + asset)
    ok("README has no obsolete widgets, assets, or methodology block")


def validate_workflows():
    workflow_files = sorted(glob.glob(os.path.join(WORKFLOWS, "*.yml")))
    workflow_files += sorted(glob.glob(os.path.join(WORKFLOWS, "*.yaml")))
    if len(workflow_files) != 1:
        fail("expected exactly one workflow file, found %d" % len(workflow_files))
    path = workflow_files[0]
    if os.path.basename(path) != "profile-update.yml":
        fail("unified workflow must be .github/workflows/profile-update.yml")
    raw = read(path)

    try:
        import yaml
    except ImportError:
        fail("PyYAML is required for workflow validation")
    try:
        workflow = yaml.safe_load(raw)
    except Exception as exc:
        fail("invalid workflow YAML: %s" % exc)
    if not isinstance(workflow, dict):
        fail("workflow YAML must be a mapping")
    ok("YAML parse: " + os.path.basename(path))

    triggers = workflow.get("on", workflow.get(True))
    if not isinstance(triggers, dict):
        fail("workflow must define push, schedule, and workflow_dispatch triggers")
    if "push" not in triggers or "schedule" not in triggers or "workflow_dispatch" not in triggers:
        fail("workflow triggers must include push, schedule, and workflow_dispatch")
    push = triggers.get("push") or {}
    if push.get("branches") != ["main"]:
        fail("push trigger must target only main")
    schedule = triggers.get("schedule") or []
    if not schedule or not schedule[0].get("cron"):
        fail("schedule trigger needs a cron entry")
    ok("workflow triggers: main push, daily schedule, manual dispatch")

    permissions = workflow.get("permissions") or {}
    if permissions.get("contents") != "write":
        fail("workflow needs permissions.contents: write")
    if "concurrency" not in workflow:
        fail("workflow needs concurrency control")
    if workflow["concurrency"].get("cancel-in-progress") is not False:
        fail("concurrency must not cancel an in-flight profile update")
    ok("workflow permissions and concurrency")

    jobs = workflow.get("jobs") or {}
    if len(jobs) != 1:
        fail("workflow should have one update job")
    job = next(iter(jobs.values()))
    if job.get("runs-on") != "ubuntu-latest":
        fail("workflow job must run on ubuntu-latest")
    steps = job.get("steps") or []
    checkout_ref = None
    for step in steps:
        if str(step.get("uses", "")).startswith("actions/checkout@"):
            checkout_ref = (step.get("with") or {}).get("ref")
    if checkout_ref != "main":
        fail("checkout must explicitly target main")
    texts = []
    for step in steps:
        for key in ("uses", "run", "name"):
            value = step.get(key)
            if isinstance(value, str):
                texts.append(value)
        with_block = step.get("with") or {}
        for key, value in with_block.items():
            texts.append(key)
            if isinstance(value, str):
                texts.append(value)
        step_env = step.get("env") or {}
        for key, value in step_env.items():
            texts.append(key)
            if isinstance(value, str):
                texts.append(value)
    joined = "\n".join(texts)
    required_steps = [
        "actions/checkout@", "actions/setup-python@",
        "python scripts/build_profile.py",
        "python scripts/validate_profile.py",
        "git add README.md assets/*.svg",
        "git push origin HEAD:main",
    ]
    for token in required_steps:
        if token not in joined:
            fail("workflow missing required step: " + token)
    if "GH_TOKEN" not in joined or "github.token" not in joined:
        fail("workflow must use the built-in github.token")
    if "git add -A" in joined:
        fail("workflow must stage only generated files")
    for token in ("gh-pages", "generated-assets", "output branch", "git checkout -b"):
        if token in raw.lower():
            fail("workflow must never publish to another branch: " + token)
    if re.search(r"refs/heads/(?!main\b)", raw):
        fail("workflow references a branch other than main")
    if "CHECK_REMOTE_BRANCHES" not in joined:
        fail("workflow should verify the repository has only the main branch")
    ok("workflow generation, validation, and main-only publishing")


def main():
    validate_python()
    validate_git_state()
    validate_assets()
    validate_readme()
    validate_workflows()
    print("all checks passed")


if __name__ == "__main__":
    main()
