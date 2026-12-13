#!/usr/bin/env python3
import glob
import os
import re
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
README = os.path.join(ROOT, "README.md")
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")

REQUIRED_ASSETS = [
    "hero-dark.svg", "hero-light.svg", "signal-dark.svg", "signal-light.svg",
]
THEMES = ("dark", "light")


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


def validate_assets():
    for name in REQUIRED_ASSETS:
        path = os.path.join(ASSETS, name)
        if not os.path.isfile(path):
            fail("missing generated asset: " + name)
    ok("required generated assets exist")

    svg_files = sorted(glob.glob(os.path.join(ASSETS, "*.svg")))
    parsed = {}
    for path in svg_files:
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
        raw = read(path)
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
    ok("SVG XML, safety, and internal references (%d files)" % len(svg_files))

    for theme in THEMES:
        hero = parsed.get(os.path.join(ASSETS, "hero-%s.svg" % theme))
        signal = parsed.get(os.path.join(ASSETS, "signal-%s.svg" % theme))
        if hero is None or signal is None:
            fail("missing parsed %s variant" % theme)
        hero_text = " ".join(hero.itertext())
        if "AAGAMAN" not in hero_text or "INFRASTRUCTURE PULSE" not in hero_text:
            fail("hero-%s.svg lacks profile identity text" % theme)
        if "NOT LIVE TELEMETRY" not in hero_text:
            fail("hero-%s.svg must state that artwork is not live telemetry" % theme)
        if signal.get("data-source") not in ("github-api", "local-git", "unavailable"):
            fail("signal-%s.svg has an invalid data-source" % theme)
        if signal.get("data-partial") not in ("true", "false"):
            fail("signal-%s.svg has an invalid data-partial" % theme)
        for attr in ("data-commits", "data-repos", "data-touches"):
            if not (signal.get(attr) or "").isdigit():
                fail("signal-%s.svg has invalid %s" % (theme, attr))
    ok("SVG identity and activity metadata")

    for asset in ("hero", "signal"):
        dark = parsed[os.path.join(ASSETS, "%s-dark.svg" % asset)]
        light = parsed[os.path.join(ASSETS, "%s-light.svg" % asset)]
        dark_text = " ".join(" ".join(dark.itertext()).split())
        light_text = " ".join(" ".join(light.itertext()).split())
        if dark_text != light_text:
            fail("%s dark and light variants contain different text" % asset)
        if asset == "signal":
            for attr in ("data-source", "data-commits", "data-repos",
                         "data-touches", "data-partial"):
                if dark.get(attr) != light.get(attr):
                    fail("signal variants disagree on " + attr)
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
    lines = markdown.splitlines()
    if len(lines) > 80:
        fail("README.md is not compact: %d lines" % len(lines))
    if markdown.count("<!-- pulse:languages -->") != 1:
        fail("README must contain exactly one language marker opening")
    if markdown.count("<!-- /pulse:languages -->") != 1:
        fail("README must contain exactly one language marker closing")

    match = re.search(
        r"<!-- pulse:languages -->([\s\S]*?)<!-- /pulse:languages -->", markdown,
    )
    if not match:
        fail("README language markers are malformed")
    marker = match.group(1).strip()
    if not marker or marker.lower() == "pending":
        fail("README language marker has no generated data")
    data_pattern = re.compile(r"^[A-Za-z0-9+#. ]+ \d+(?: · [A-Za-z0-9+#. ]+ \d+)*(?: · \+\d+ more)?$")
    no_data_pattern = re.compile(
        r"^(No activity data collected in this build|No public commits in the last 90 days)$"
    )
    if not (data_pattern.match(marker) or no_data_pattern.match(marker)):
        fail("README language marker content is malformed: " + marker)

    required_text = [
        "Aagaman K.C.", "Cloud & Platform Engineer", "CloudForge", "TaskFlow",
        "AWS", "Azure", "Terraform", "Kubernetes", "k3s", "Helm", "Argo CD",
        "Python", "FastAPI", "Django", "PostgreSQL", "GitHub Actions",
        "Prometheus", "Grafana", "aagamankc.com.np", "kcaagaman4@gmail.com",
        "https://github.com/Aagaman-kc",
        "CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform",
        "TaskFlow-FullStack-DevOps-on-AWS",
    ]
    for token in required_text:
        if token not in markdown:
            fail("README missing required content: " + token)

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
    if checked < 4:
        fail("README should reference all four generated assets")
    ok("README content, marker, and local asset references")

    for tag_name in ("picture", "details", "div", "p", "sub"):
        open_count = len(re.findall(r"<%s(?=[\s>])" % re.escape(tag_name), markdown))
        close_count = markdown.count("</%s>" % tag_name)
        if open_count != close_count:
            fail("unbalanced <%s> tags in README" % tag_name)
    ok("README HTML tag balance")

    forbidden = [
        "github-readme-stats", "streak-stats", "github-profile-trophy",
        "contrib.rocks", "profile-summary-for-github", "snake", "gh-pages",
        "generated-assets", "contributions graph",
    ]
    lowered = markdown.lower()
    for token in forbidden:
        if token.lower() in lowered:
            fail("README contains removed or forbidden element: " + token)
    for asset in ("pulse-dark.svg", "pulse-light.svg"):
        if asset in markdown:
            fail("README still references obsolete asset: " + asset)
    ok("README has no obsolete widgets or assets")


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
