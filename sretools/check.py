"""Static checks and rule unit tests. Needs promtool and amtool for the full set."""

import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .build import dashboards, existing, iter_panels, outputs
from .common import ROOT, ToolkitError, load_config, load_yaml

SEVERITIES = {"critical", "warning", "info", "none"}
ANNOTATIONS = {"summary", "description"}
RUNBOOK_SECTIONS = ("**Impact:**", "**Check:**", "**Fix:**")
MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def anchor(heading: str) -> str:
    """GitHub's heading anchor."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def without_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


def headings(text: str) -> set[str]:
    return {anchor(h) for h in re.findall(r"^#{1,6} (.+)$", without_code(text), re.M)}


def source_alerts(root: Path) -> dict[str, dict]:
    """Alert name -> rule, with the source file name added."""
    alerts = {}
    for path in sorted((root / "rules").glob("*.yaml")):
        for group in load_yaml(path)["groups"]:
            for rule in group["rules"]:
                if "alert" in rule:
                    name = rule["alert"]
                    if name in alerts:
                        raise ToolkitError(f"alert {name} is defined twice")
                    alerts[name] = {**rule, "file": path.stem}
    return alerts


def check_dist(root):
    wanted, current = outputs(root), existing(root)
    stale = sorted(p for p in set(wanted) | set(current) if wanted.get(p) != current.get(p))
    return [f"dist/{p} is out of date, run: python -m sretools build" for p in stale]


def check_rules(root):
    problems = []
    for name, rule in source_alerts(root).items():
        where = f"rules/{rule['file']}.yaml: {name}"
        if rule.get("labels", {}).get("severity") not in SEVERITIES:
            problems.append(f"{where}: severity must be one of {sorted(SEVERITIES)}")
        missing = ANNOTATIONS - set(rule.get("annotations", {}))
        if missing:
            problems.append(f"{where}: missing annotations: {', '.join(sorted(missing))}")
    return problems


def check_runbooks(root):
    problems = []
    alerts = {name: rule["file"] for name, rule in source_alerts(root).items()}
    alerts |= dict.fromkeys(("SLOErrorBudgetBurnFast", "SLOErrorBudgetBurnSlow", "SLODataMissing"), "slo")
    documented = {}
    for path in sorted((root / "runbooks").glob("*.md")):
        if path.stem == "README":
            continue
        sections = re.split(r"^## (.+)$", without_code(path.read_text(encoding="utf-8")), flags=re.M)
        for title, body in zip(sections[1::2], sections[2::2]):
            documented[title.strip()] = path.stem
            if alerts.get(title.strip()):
                problems += [f"runbooks/{path.name}: {title.strip()}: missing {s}" for s in RUNBOOK_SECTIONS if s not in body]
            else:
                problems.append(f"runbooks/{path.name}: there is no alert named {title.strip()}")
    for name, file in alerts.items():
        if documented.get(name) != file:
            problems.append(f"runbooks/{file}.md: missing section '## {name}'")
    return problems


def check_test_coverage(root):
    text = "".join(p.read_text(encoding="utf-8") for p in (root / "rules" / "tests").glob("*.yaml"))
    fired = set(re.findall(r'alertname="(\w+)"', text))
    return [f"rules/tests/: no test makes {name} fire" for name in source_alerts(root) if name not in fired]


def check_dashboards(root):
    problems, uids = [], {}
    for name, model in dashboards(load_config(root), root).items():
        where = f"dashboards/{name}"
        if model["uid"] in uids:
            problems.append(f"{where}: uid {model['uid']} is also used by {uids[model['uid']]}")
        uids[model["uid"]] = name
        if len(model["uid"]) > 40:
            problems.append(f"{where}: uid is longer than 40 characters")
        variables = {v["name"] for v in model["templating"]["list"]}
        text = json.dumps([p for p in iter_panels(model)])
        # $__x and ${__x} are Grafana built-ins, $1 is a regex group
        for used in sorted(set(re.findall(r"\$\{?([a-zA-Z][a-zA-Z0-9_]*)", text)) - variables):
            problems.append(f"{where}: variable ${used} is not defined")
        for panel in iter_panels(model):
            if panel["type"] != "row" and not panel.get("description"):
                problems.append(f"{where}: panel {panel['title']!r} has no description")
    for name, model in dashboards(load_config(root), root).items():
        for target in re.findall(r"/d/([\w-]+)", json.dumps(model)):
            if target not in uids:
                problems.append(f"dashboards/{name}: links to unknown dashboard {target}")
    return problems


def check_skills(root):
    problems = []
    for folder in sorted(p for p in (root / "skills").iterdir() if p.is_dir()):
        path = folder / "SKILL.md"
        where = f"skills/{folder.name}/SKILL.md"
        if not path.is_file():
            problems.append(f"{where} does not exist")
            continue
        match = re.match(r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
        meta = _front_matter(match[1]) if match else {}
        if meta.get("name") != folder.name:
            problems.append(f"{where}: name must equal the folder name")
        if not 40 <= len(meta.get("description") or "") <= 1024:
            problems.append(f"{where}: description must have 40 to 1024 characters")
    return problems


def _front_matter(text):
    import yaml

    try:
        return yaml.safe_load(text) or {}
    except yaml.YAMLError:
        return {}


def check_links(root):
    problems = []
    files = [p for p in root.rglob("*.md") if not {".venv", ".git", "node_modules"} & set(p.relative_to(root).parts)]
    for path in files:
        for target in MARKDOWN_LINK.findall(without_code(path.read_text(encoding="utf-8"))):
            if re.match(r"[a-z]+:|<", target):
                continue
            file, _, fragment = target.partition("#")
            destination = (path.parent / file).resolve() if file else path
            where = path.relative_to(root).as_posix()
            if not destination.exists():
                problems.append(f"{where}: broken link {target}")
            elif fragment and destination.suffix == ".md":
                if fragment not in headings(destination.read_text(encoding="utf-8")):
                    problems.append(f"{where}: broken anchor {target}")
    return problems


def find_tool(name):
    return os.environ.get(name.upper()) or shutil.which(name)


def run_tool(command, root):
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode == 0:
        return []
    return [f"{Path(command[0]).stem} {' '.join(command[1:3])} failed:\n{(result.stdout + result.stderr).strip()}"]


def tool_checks(root):
    """Label, tool, arguments."""
    rel = lambda pattern: sorted(p.relative_to(root).as_posix() for p in root.glob(pattern))
    yield "rule syntax", "promtool", ["check", "rules", *rel("dist/prometheus/*.yaml")]
    yield "stack configuration", "promtool", ["check", "config", "--syntax-only", "stack/prometheus/prometheus.yaml"]
    for test in rel("rules/tests/*.yaml"):
        yield f"rule tests {Path(test).stem}", "promtool", ["test", "rules", test]
    yield "Alertmanager configuration", "amtool", ["check-config", "alertmanager/alertmanager.yaml"]
    for expected, labels in ROUTES:
        yield f"route {' '.join(labels)}", "amtool", [
            "config", "routes", "test", "--config.file=alertmanager/alertmanager.yaml",
            f"--verify.receivers={expected}", *labels,
        ]


# Expected receiver for a set of labels in alertmanager/alertmanager.yaml.
ROUTES = [
    ("heartbeat", ["alertname=Watchdog", "severity=none"]),
    ("page", ["alertname=PostgresDown", "severity=critical"]),
    ("ticket", ["alertname=HostMemoryLow", "severity=warning"]),
    ("null", ["alertname=KubeQuotaNearLimit", "severity=info"]),
]

CHECKS = [
    ("generated files", check_dist),
    ("rules", check_rules),
    ("runbooks", check_runbooks),
    ("test coverage", check_test_coverage),
    ("dashboards", check_dashboards),
    ("skills", check_skills),
    ("links", check_links),
]


def check(root: Path = ROOT, require_tools: bool = False) -> int:
    failed = 0

    def report(label, problems):
        nonlocal failed
        print(f"{'FAIL' if problems else 'ok  '} {label}")
        for problem in problems:
            print("     " + problem.replace("\n", "\n     "))
        failed += len(problems)

    for label, function in CHECKS:
        report(label, function(root))

    skipped, jobs = set(), []
    for label, name, arguments in tool_checks(root):
        tool = find_tool(name)
        if tool:
            jobs.append((label, [tool, *arguments]))
        else:
            skipped.add(name)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (label, _), problems in zip(jobs, pool.map(lambda job: run_tool(job[1], root), jobs)):
            report(label, problems)

    for name in sorted(skipped):
        print(f"SKIP {name} not found: put it on PATH or set {name.upper()}. Its checks did not run")
    if skipped and require_tools:
        failed += 1
    print(f"\n{failed} problem(s)" if failed else "\nAll checks that ran passed")
    return 1 if failed else 0
