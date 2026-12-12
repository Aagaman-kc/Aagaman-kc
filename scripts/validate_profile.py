#!/usr/bin/env python3
import glob
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fail(msg):
    print("FAIL: " + msg)
    sys.exit(1)


def ok(msg):
    print("ok: " + msg)


proc = subprocess.run([sys.executable, "-m", "compileall", "-q", os.path.join(ROOT, "scripts")], capture_output=True, text=True)
if proc.returncode != 0:
    print(proc.stdout)
    print(proc.stderr)
    fail("python -m compileall scripts")
ok("python -m compileall scripts")

svg_files = glob.glob(os.path.join(ROOT, "assets", "*.svg"))
if not svg_files:
    fail("no SVG assets found")
for f in svg_files:
    try:
        ET.parse(f)
    except Exception as exc:
        fail("invalid XML in %s: %s" % (f, exc))
ok("SVG XML parse (%d files)" % len(svg_files))

readme_path = os.path.join(ROOT, "README.md")
with open(readme_path, encoding="utf-8") as f:
    readme = f.read()
if "<!-- pulse:languages -->" not in readme or "<!-- /pulse:languages -->" not in readme:
    fail("README language markers missing")
refs = set(re.findall(r"\./assets/[A-Za-z0-9_.\-/]+", readme))
for ref in sorted(refs):
    if not os.path.isfile(os.path.join(ROOT, ref)):
        fail("missing asset referenced by README: " + ref)
ok("README asset references exist (%d)" % len(refs))

try:
    import yaml
except ImportError:
    fail("PyYAML is required for workflow validation")
workflow_files = sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")))
if not workflow_files:
    fail("no workflow files found")
for wf in workflow_files:
    with open(wf, encoding="utf-8") as f:
        yaml.safe_load(f)
    ok("YAML parse: " + wf)
print("all checks passed")
