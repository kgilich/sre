"""Generate dist/ from rules/, slo/ and dashboards/."""

import importlib.util
import json
import sys
from pathlib import Path

from . import slo
from .common import ROOT, ToolkitError, dump_yaml, load_config, load_yaml, rename_jobs

OVERRIDABLE = {"for", "expr", "labels", "annotations"}


def runbook_file(source: str, alert: str) -> str:
    return "slo" if alert.startswith("SLO") else source


def customise(groups: list[dict], source: str, config: dict) -> list[dict]:
    """Apply toolkit.yaml to a list of rule groups."""
    result = []
    for group in groups:
        rules = []
        for rule in group["rules"]:
            rule = {**rule, "expr": str(rule["expr"]).strip()}
            alert = rule.get("alert")
            if alert:
                if alert in config["disabled_alerts"]:
                    continue
                change = config["overrides"].get(alert) or {}
                rule.update({k: change[k] for k in ("for", "expr") if k in change})
                rule["labels"] = {
                    **rule.get("labels", {}), **config["alert_labels"], **change.get("labels", {}),
                }
                rule["annotations"] = {**rule.get("annotations", {})}
                if config["runbook_url"]:
                    rule["annotations"]["runbook_url"] = config["runbook_url"].format(
                        file=runbook_file(source, alert), anchor=alert.lower()
                    )
                rule["annotations"].update(change.get("annotations", {}))
            rule["expr"] = rename_jobs(rule["expr"], config["jobs"])
            rules.append(rule)
        if rules:
            result.append({**group, "rules": rules})
    return result


def rule_files(config: dict, root: Path = ROOT) -> dict[str, dict]:
    """Output name -> rule file content."""
    files = {}
    for path in sorted((root / "rules").glob("*.yaml")):
        files[path.stem] = {"groups": customise(load_yaml(path)["groups"], path.stem, config)}
    for path in sorted((root / "slo").glob("*.yaml")):
        files[f"slo-{path.stem}"] = {"groups": customise(slo.generate(path)["groups"], "slo", config)}
    files = {name: content for name, content in files.items() if content["groups"]}
    check_config_names(files, config, root)
    return files


def check_config_names(files: dict, config: dict, root: Path) -> None:
    known = {r["alert"] for f in files.values() for g in f["groups"] for r in g["rules"] if "alert" in r}
    known |= set(config["disabled_alerts"]) & {
        r["alert"]
        for path in (root / "rules").glob("*.yaml")
        for g in load_yaml(path)["groups"] for r in g["rules"] if "alert" in r
    } | {"SLOErrorBudgetBurnFast", "SLOErrorBudgetBurnSlow", "SLODataMissing"}
    for key in ("disabled_alerts", "overrides"):
        for alert in config[key]:
            if alert not in known:
                raise ToolkitError(f"toolkit.yaml: {key}: there is no alert named {alert}")
    for alert, change in config["overrides"].items():
        if set(change or {}) - OVERRIDABLE:
            raise ToolkitError(f"toolkit.yaml: overrides.{alert}: allowed keys are {sorted(OVERRIDABLE)}")


def dashboards(config: dict, root: Path = ROOT) -> dict[str, dict]:
    """Output name -> dashboard JSON model."""
    result = {}
    for path in sorted((root / "dashboards").glob("*.py")):
        spec = importlib.util.spec_from_file_location(f"dashboard_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        bytecode, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = bytecode
        model = module.dashboard.model()
        for query in iter_queries(model):
            for key in ("expr", "query", "definition"):
                if isinstance(query.get(key), str):
                    query[key] = rename_jobs(query[key], config["jobs"])
        result[path.stem.replace("_", "-")] = model
    return result


def iter_queries(model: dict):
    """Every dict in a dashboard that holds a query: panel targets, variables, annotations."""
    for panel in iter_panels(model):
        yield from panel.get("targets", [])
    for variable in model["templating"]["list"]:
        yield variable
        if isinstance(variable.get("query"), dict):
            yield variable["query"]
    yield from model["annotations"]["list"]


def iter_panels(model: dict):
    for panel in model["panels"]:
        yield panel
        yield from panel.get("panels", [])


def outputs(root: Path = ROOT) -> dict[str, str]:
    """Relative path in dist/ -> file content."""
    config = load_config(root)
    k8s = config["kubernetes"]
    namespace = k8s.get("namespace", "monitoring")
    files, resources = {}, []

    for name, content in rule_files(config, root).items():
        files[f"prometheus/{name}.yaml"] = dump_yaml(content)
        files[f"kubernetes/{name}.yaml"] = dump_yaml({
            "apiVersion": "monitoring.coreos.com/v1",
            "kind": "PrometheusRule",
            "metadata": {
                "name": f"sre-toolkit-{name}",
                "namespace": namespace,
                "labels": k8s.get("rule_labels") or {},
            },
            "spec": content,
        })
        resources.append(f"kubernetes/{name}.yaml")

    generators = []
    for name, model in dashboards(config, root).items():
        files[f"grafana/{name}.json"] = json.dumps(model, indent=2, ensure_ascii=False) + "\n"
        generators.append({"name": f"sre-toolkit-dashboard-{name}", "files": [f"grafana/{name}.json"]})

    files["kustomization.yaml"] = dump_yaml({
        "apiVersion": "kustomize.config.k8s.io/v1beta1",
        "kind": "Kustomization",
        "namespace": namespace,
        "resources": resources,
        "configMapGenerator": generators,
        "generatorOptions": {
            "disableNameSuffixHash": True,
            "labels": k8s.get("dashboard_labels") or {},
        },
    })
    return files


def existing(root: Path = ROOT) -> dict[str, str]:
    """Generated files on disk. Anything else in dist/ is left alone."""
    dist = root / "dist"
    paths = [p for d in ("prometheus", "kubernetes", "grafana") for p in (dist / d).rglob("*") if p.is_file()]
    if (dist / "kustomization.yaml").is_file():
        paths.append(dist / "kustomization.yaml")
    return {p.relative_to(dist).as_posix(): p.read_text(encoding="utf-8") for p in paths}


def build(root: Path = ROOT) -> tuple[list[str], list[str]]:
    """Write dist/. Returns changed and removed paths."""
    wanted, current = outputs(root), existing(root)
    changed = [p for p, text in wanted.items() if current.get(p) != text]
    removed = sorted(set(current) - set(wanted))
    for path in changed:
        target = root / "dist" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(wanted[path], encoding="utf-8", newline="\n")
    for path in removed:
        (root / "dist" / path).unlink()
    return changed, removed
