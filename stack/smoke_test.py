"""End-to-end test of the running stack: python stack/smoke_test.py

Checks that Prometheus has data for everything, that Grafana loaded all dashboards and can
run their queries, and that logs and traces arrive. Standard library only, except for the audit.
"""

import json
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRAFANA, PROMETHEUS, LOKI, TEMPO = (f"http://127.0.0.1:{port}" for port in (3000, 9090, 3100, 3200))


def request(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=10) as r:
        text = r.read().decode()
    try:
        return json.loads(text)
    except ValueError:
        return text


def wait_for(what, condition, seconds=240):
    deadline, error = time.time() + seconds, ""
    while time.time() < deadline:
        try:
            if condition():
                print(f"ok   {what}")
                return
        except (OSError, KeyError, IndexError, TypeError) as e:
            error = f" ({e})"
        time.sleep(3)
    sys.exit(f"FAIL {what}: not within {seconds} s{error}")


def dashboards_loaded():
    wanted = {json.loads(p.read_text(encoding="utf-8"))["uid"] for p in (ROOT / "dist/grafana").glob("*.json")}
    return wanted <= {d["uid"] for d in request(f"{GRAFANA}/api/search?type=dash-db&limit=1000")}


def grafana_queries_prometheus():
    query = {"refId": "A", "datasource": {"uid": "prometheus"}, "expr": "up", "instant": True}
    result = request(f"{GRAFANA}/api/ds/query", {"from": "now-5m", "to": "now", "queries": [query]})
    return bool(result["results"]["A"]["frames"])


def all_targets_up():
    targets = request(f"{PROMETHEUS}/api/v1/targets")["data"]["activeTargets"]
    down = [t["labels"]["job"] for t in targets if t["health"] != "up"]
    if down:
        raise KeyError(f"down: {', '.join(down)}")
    return bool(targets)


def logs_arrive():
    query = urllib.parse.urlencode({"query": '{service_name="shop"}', "limit": 1})
    return bool(request(f"{LOKI}/loki/api/v1/query_range?{query}")["data"]["result"])


def traces_arrive():
    query = urllib.parse.urlencode({"q": '{ resource.service.name = "shop" }', "limit": 1})
    return bool(request(f"{TEMPO}/api/search?{query}")["traces"])


def audit_is_clean():
    result = subprocess.run([sys.executable, "-m", "sretools", "audit"], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise KeyError(result.stdout[-3000:] + result.stderr[-1000:])
    return True


if __name__ == "__main__":
    wait_for("Grafana loaded all dashboards", dashboards_loaded)
    wait_for("Grafana can query Prometheus", grafana_queries_prometheus)
    wait_for("all Prometheus targets are up", all_targets_up)
    wait_for("logs arrive in Loki", logs_arrive)
    wait_for("traces arrive in Tempo", traces_arrive)
    wait_for("every alert and panel has data", audit_is_clean)
