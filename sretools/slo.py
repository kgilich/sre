"""Turn SLO definitions (slo/*.yaml) into recording rules and burn-rate alerts.

Method: multiwindow, multi-burn-rate alerting from the Google SRE Workbook,
chapter "Alerting on SLOs". See docs/slo.md for the reasoning.
"""

import re
from pathlib import Path

from .common import ToolkitError, load_yaml

# alert, severity, share of the budget spent, long window (h), short window
BURN_WINDOWS = [
    ("SLOErrorBudgetBurnFast", "critical", 0.02, 1, "5m"),
    ("SLOErrorBudgetBurnFast", "critical", 0.05, 6, "30m"),
    ("SLOErrorBudgetBurnSlow", "warning", 0.10, 24, "2h"),
    ("SLOErrorBudgetBurnSlow", "warning", 0.10, 72, "6h"),
]
RATIO_WINDOWS = ["5m", "30m", "1h", "2h", "6h", "1d", "3d"]
HOURS = {1: "1h", 6: "6h", 24: "1d", 72: "3d"}
SLUG = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")
SLO_KEYS = {"name", "description", "objective", "window", "sli", "min_request_rate", "alerting"}


def number(x: float) -> str:
    return f"{x:.10g}"


def validate(spec: dict, where: str) -> None:
    def fail(message):
        raise ToolkitError(f"{where}: {message}")

    if not isinstance(spec, dict) or not spec.get("slos"):
        fail("needs `service` and a non-empty `slos` list")
    if not SLUG.match(str(spec.get("service", ""))):
        fail("`service` must be lower-case letters, digits and dashes")
    seen = set()
    for slo in spec["slos"]:
        name = str(slo.get("name", ""))
        if not SLUG.match(name):
            fail(f"SLO name {name!r} must be lower-case letters, digits and dashes")
        if name in seen:
            fail(f"SLO {name} is defined twice")
        seen.add(name)
        unknown = set(slo) - SLO_KEYS
        if unknown:
            fail(f"{name}: unknown keys: {', '.join(sorted(unknown))}")
        objective = slo.get("objective")
        if not isinstance(objective, (int, float)) or not 0 < objective < 100:
            fail(f"{name}: `objective` must be a percentage between 0 and 100 (exclusive)")
        if not re.fullmatch(r"\d+d", str(slo.get("window", "30d"))):
            fail(f"{name}: `window` must be in days, for example 30d")
        if window_days(slo) < 7:
            fail(f"{name}: `window` must be at least 7d")
        sli = slo.get("sli") or {}
        if "total" not in sli or ("errors" in sli) == ("good" in sli):
            fail(f"{name}: `sli` needs `total` and exactly one of `errors` or `good`")
        for key, query in sli.items():
            if "$window" not in query:
                fail(f"{name}: sli.{key} must use [$window] as its range")
        budget = 1 - objective / 100
        for alert, _, spent, long, _ in BURN_WINDOWS:
            threshold = burn_rate(slo, spent, long) * budget
            if slo.get("alerting", True) and threshold >= 1:
                fail(
                    f"{name}: with an objective of {objective}% {alert} could never fire "
                    f"(it would need an error ratio of {threshold:.0%}). "
                    "Raise the objective or set `alerting: false`"
                )


def window_days(slo: dict) -> int:
    return int(str(slo.get("window", "30d"))[:-1])


def burn_rate(slo: dict, spent: float, long_hours: int) -> float:
    return spent * window_days(slo) * 24 / long_hours


def rules_for(service: str, slo: dict, extra_labels: dict) -> list[dict]:
    name, sli = slo["name"], slo["sli"]
    ids = {"service": service, "slo": name}
    sel = f'{{service="{service}", slo="{name}"}}'
    budget = 1 - slo["objective"] / 100
    window = f"{window_days(slo)}d"

    def query(key):
        return sli[key].strip().replace("$window", "5m")

    total = query("total")
    if "errors" in sli:
        # No failed request yet means no error series. That is 0 errors, not "no data".
        errors = f"(\n{query('errors')}\n)\nor 0 * (\n{total}\n)"
    else:
        # Clamp: buckets and counts are not scraped atomically.
        errors = f"clamp_min(\n(\n{total}\n)\n- (\n{query('good')}\n),\n0)"

    def record(metric, expr):
        return {"record": metric, "labels": dict(ids), "expr": expr}

    def ratio(w):
        # Sum counts, do not average ratios: quiet hours must weigh less than busy ones.
        return (
            f"sum_over_time(slo:errors:rate5m{sel}[{w}])\n"
            f"  / (sum_over_time(slo:requests:rate5m{sel}[{w}]) > 0)"
        )

    fast = [
        record("slo:requests:rate5m", total),
        record("slo:errors:rate5m", errors),
        record("slo:objective:ratio", f"vector({number(slo['objective'] / 100)})"),
        record("slo:error_ratio:rate5m", f"slo:errors:rate5m{sel}\n  / (slo:requests:rate5m{sel} > 0)"),
    ]
    fast += [record(f"slo:error_ratio:rate{w}", ratio(w)) for w in RATIO_WINDOWS[1:]]
    slow = [
        record("slo:error_ratio:window", ratio(window)),
        record("slo:error_budget_remaining:ratio", f"1 - slo:error_ratio:window{sel} / {number(budget)}"),
    ]
    groups = [
        {"name": f"slo.{service}.{name}", "rules": fast},
        # The full window reads many samples, and its value moves slowly.
        {"name": f"slo.{service}.{name}.window", "interval": "5m", "rules": slow},
    ]
    if not slo.get("alerting", True):
        return groups

    alerts = {}
    for alert, severity, spent, long, short in BURN_WINDOWS:
        limit = number(burn_rate(slo, spent, long) * budget)
        condition = (
            f"(\n  slo:error_ratio:rate{HOURS[long]}{sel} > {limit}\n"
            f"  and slo:error_ratio:rate{short}{sel} > {limit}\n)"
        )
        alerts.setdefault((alert, severity), []).append(condition)

    objective = number(slo["objective"])
    text = {
        "SLOErrorBudgetBurnFast": (
            "2m",
            f"{service} is failing its {name} SLO right now",
            f"{{{{ $value | humanizePercentage }}}} of requests miss the {objective}% objective. "
            f"At this rate the {window} error budget is gone within days.",
        ),
        "SLOErrorBudgetBurnSlow": (
            "15m",
            f"{service} is slowly using up its {name} error budget",
            f"{{{{ $value | humanizePercentage }}}} of requests miss the {objective}% objective. "
            f"Sustained, this uses up the {window} error budget.",
        ),
    }
    rules = []
    for (alert, severity), conditions in alerts.items():
        expr = "\nor\n".join(conditions)
        if slo.get("min_request_rate"):
            floor = number(slo["min_request_rate"])
            expr = f"(\n{expr}\n)\nand avg_over_time(slo:requests:rate5m{sel}[1h]) >= {floor}"
        duration, summary, description = text[alert]
        rules.append({
            "alert": alert,
            "expr": expr,
            "for": duration,
            "labels": {"severity": severity, **ids, **extra_labels},
            "annotations": {"summary": summary, "description": description},
        })
    rules.append({
        "alert": "SLODataMissing",
        "expr": f"absent(slo:requests:rate5m{sel})",
        "for": "30m",
        "labels": {"severity": "warning", **ids, **extra_labels},
        "annotations": {
            "summary": f"No data for the {name} SLO of {service}",
            "description": "The SLI query returns nothing, so this SLO cannot alert. "
                           "The service is down, idle, or its metrics or labels changed.",
        },
    })
    groups.append({"name": f"slo.{service}.{name}.alerts", "rules": rules})
    return groups


def generate(path: Path) -> dict:
    spec = load_yaml(path)
    validate(spec, path.name)
    groups = []
    for slo in spec["slos"]:
        groups += rules_for(spec["service"], slo, spec.get("labels") or {})
    return {"groups": groups}
