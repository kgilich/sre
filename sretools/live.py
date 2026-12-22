"""Read-only diagnostics against a running Prometheus (or a compatible API)."""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .build import dashboards, iter_panels, rule_files
from .common import ToolkitError, load_config

# Selectors on these labels are often empty on a healthy system: no errors, no failed pods.
CONDITIONAL_LABELS = {
    "code", "status_code", "http_response_status_code", "reason", "state", "phase", "condition",
    "status", "wait_event_type", "alertstate", "alertname", "severity", "quantile",
}
# These exist only after something went wrong once, or while an optional feature is used.
CONDITIONAL_METRICS = re.compile(
    r"^(ALERTS|ALERTS_FOR_STATE|tempo_discarded_spans_total|loki_discarded_samples_total"
    r"|kube_pod_container_status_(waiting|last_terminated)_reason|kube_job_failed)$|failed|_refused_|_remote_storage_"
)


class Prometheus:
    def __init__(self, url):
        self.url = url.rstrip("/")

    def get(self, path, **params):
        request = urllib.request.Request(f"{self.url}/api/v1/{path}?{urllib.parse.urlencode(params)}")
        token = os.environ.get("PROMETHEUS_TOKEN")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)["data"]
        except urllib.error.HTTPError as e:
            raise ToolkitError(f"{self.url}: HTTP {e.code} for {path}: {e.read(500).decode(errors='replace')}") from e
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
            raise ToolkitError(f"cannot read from Prometheus at {self.url}: {e}") from e

    def query(self, expr):
        return self.get("query", query=expr)["result"]


def substitute(expr: str) -> str:
    """Replace Grafana variables so that the expression parses."""
    expr = re.sub(r"\$\{?__(rate_interval|interval)\}?", "5m", expr)
    expr = re.sub(r"\$\{?__range\}?", "1h", expr)
    return re.sub(r"\$\{?[a-zA-Z]\w*(:\w+)?\}?", ".*", expr)


def selectors(node):
    """All vector selectors in a syntax tree from /api/v1/parse_query."""
    if isinstance(node, list):
        for item in node:
            yield from selectors(item)
    elif isinstance(node, dict):
        if node.get("type") in ("vectorSelector", "matrixSelector"):
            yield node["name"], tuple((m["name"], m["type"], m["value"]) for m in node["matchers"])
        for value in node.values():
            if isinstance(value, (dict, list)):
                yield from selectors(value)


def render(name, matchers):
    parts = ",".join(f"{n}{op}{json.dumps(v)}" for n, op, v in matchers if not (n == "__name__" and op == "=" and name))
    return f"{name}{{{parts}}}" if parts else name


def is_conditional(name, matchers):
    if any(n in CONDITIONAL_LABELS for n, _, _ in matchers):
        return True
    return any(CONDITIONAL_METRICS.search(v) for v in [name] + [v for n, _, v in matchers if n == "__name__"] if v)


def expressions(config):
    for file, content in rule_files(config).items():
        for group in content["groups"]:
            for rule in group["rules"]:
                yield f"{file}: {rule.get('alert') or rule['record']}", rule["expr"]
    for name, model in dashboards(config).items():
        for panel in iter_panels(model):
            for target in panel.get("targets", []):
                if (target.get("datasource") or {}).get("type") == "prometheus":
                    yield f"dashboard {name}: {panel['title']}", substitute(target["expr"])


def audit(url, show_all=False) -> int:
    """Alerts on metrics that do not exist never fire, and nobody notices. Find them."""
    prometheus = Prometheus(url)
    users = {}
    items = list(expressions(load_config()))
    with ThreadPoolExecutor(max_workers=8) as pool:
        trees = pool.map(lambda item: prometheus.get("parse_query", query=item[1]), items)
        for (where, _), tree in zip(items, trees):
            for selector in selectors(tree):
                users.setdefault(selector, set()).add(where)

        def has_data(selector):
            return bool(prometheus.query(f"count(last_over_time({render(*selector)}[1h]))"))

        found = dict(zip(users, pool.map(has_data, users)))

        def evaluation_error(item):
            try:
                prometheus.query(item[1])
            except ToolkitError as e:
                return f"{item[0]}\n  {e}"

        broken = [e for e in pool.map(evaluation_error, items) if e]

    for problem in broken:
        print(f"\nQuery fails: {problem}")

    empty = [s for s, ok in found.items() if not ok]
    certain = [s for s in empty if not is_conditional(*s)]
    conditional = [s for s in empty if is_conditional(*s)]
    known = set(prometheus.get("label/__name__/values"))

    for selector in sorted(certain, key=str):
        name = selector[0]
        hint = "metric exists, labels do not match" if name in known else "metric does not exist"
        print(f"\n{render(*selector)}\n  {hint}")
        for user in sorted(users[selector]):
            print(f"  - {user}")
    if show_all and conditional:
        print("\nEmpty, which is normal while nothing is wrong:")
        for selector in sorted(conditional, key=str):
            print(f"  {render(*selector)}")

    print(f"\n{len(found)} selectors: {len(found) - len(empty)} have data, {len(certain)} have none, "
          f"{len(conditional)} are empty but may be fine" + ("" if show_all else " (--all lists them)"))
    print(f"{len(items)} queries: {len(broken)} fail to evaluate")
    if certain:
        print("Fix job names in toolkit.yaml, enable the missing exporter, or disable what you do not use.")
    return 1 if certain or broken else 0


def cardinality(url, top=10) -> int:
    status = Prometheus(url).get("status/tsdb", limit=top)
    total = status["headStats"]["numSeries"]
    print(f"{total:,} active series")

    def section(title, rows, share=False, unit=""):
        print(f"\n{title}")
        for row in rows[:top]:
            value = int(row["value"])
            percent = f"{value / total:7.1%}" if share and total else ""
            print(f"  {value:>14,}{unit}{percent}  {row['name']}")

    section("Metrics with the most series", status["seriesCountByMetricName"], share=True)
    section("Labels with the most values", status["labelValueCountByLabelName"])
    section("Label pairs with the most series", status["seriesCountByLabelValuePair"], share=True)
    print("\nWhat to do about it: docs/cardinality.md")
    return 0


def noise(url, days=7, top=20) -> int:
    prometheus = Prometheus(url)
    window = f"{days}d"

    def by_alert(expr):
        return {r["metric"].get("alertname", ""): float(r["value"][1]) for r in prometheus.query(expr)}

    # One sample per 5 minutes is enough for a ranking and keeps the query cheap.
    hours = by_alert(f'sum by (alertname) (sum_over_time(ALERTS{{alertstate="firing", alertname!="Watchdog"}}[{window}:5m])) / 12')
    times = by_alert(f'sum by (alertname) (changes(ALERTS_FOR_STATE{{alertname!="Watchdog"}}[{window}]) + 1)')
    if not hours:
        print(f"No alert fired in the last {window}.")
        return 0
    print(f"Last {window}, all instances added up:\n\n{'hours firing':>12}  {'triggered':>9}  alert")
    for name, value in sorted(hours.items(), key=lambda x: -x[1])[:top]:
        print(f"{value:>12.1f}  {times.get(name, 0):>9.0f}  {name}")
    print("\nFor each one: did somebody act on it? If not, fix, downgrade or delete it. See docs/alerting.md")
    return 0
