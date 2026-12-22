"""A fake web shop: request metrics on /metrics; logs, traces and a gauge via OTLP. Standard library only.

    curl "localhost:8080/chaos?error_rate=0.2"        20% of requests fail
    curl "localhost:8080/chaos?slow_rate=0.3"         30% of requests take over a second
    curl "localhost:8080/chaos"                       back to normal
"""

import json
import os
import random
import secrets
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("PORT", 8080))
OTLP = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")
BUCKETS = [0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10]
# method, route, share of traffic, typical latency in seconds
ROUTES = [("GET", "/", 5, 0.02), ("GET", "/products/{id}", 8, 0.04), ("GET", "/search", 3, 0.12), ("POST", "/checkout", 1, 0.2)]
NORMAL = {"error_rate": 0.0002, "slow_rate": 0.001, "rps": 20.0}

chaos = dict(NORMAL)
lock = threading.Lock()
series = {}  # (method, route, status) -> [bucket counts, sum, count]
spans, logs = [], []


def attributes(**values):
    return [{"key": k.replace("__", "."), "value": {"intValue": str(v)} if isinstance(v, int) else {"stringValue": str(v)}}
            for k, v in values.items()]


def handle_request():
    method, route, _, typical = random.choices(ROUTES, [r[2] for r in ROUTES])[0]
    failed = random.random() < chaos["error_rate"]
    status = 500 if failed else 404 if random.random() < 0.01 else 200
    duration = random.lognormvariate(0, 0.4) * typical
    if random.random() < chaos["slow_rate"]:
        duration += random.uniform(1, 2)
    with lock:
        entry = series.setdefault((method, route, status), [[0] * len(BUCKETS), 0.0, 0])
        for i, bound in enumerate(BUCKETS):
            entry[0][i] += duration <= bound
        entry[1] += duration
        entry[2] += 1
        if OTLP:
            record_telemetry(method, route, status, duration)


def record_telemetry(method, route, status, duration):
    end = time.time_ns()
    start = end - int(duration * 1e9)
    trace, server, database = secrets.token_hex(16), secrets.token_hex(8), secrets.token_hex(8)
    error = {"code": 2} if status >= 500 else {}
    times = {"startTimeUnixNano": str(start), "endTimeUnixNano": str(end)}
    http = attributes(http__request__method=method, http__route=route, http__response__status_code=status)
    spans.append({"traceId": trace, "spanId": server, "name": f"{method} {route}", "kind": 2, "attributes": http, "status": error, **times})
    spans.append({"traceId": trace, "spanId": database, "parentSpanId": server, "name": "SELECT products", "kind": 3,
                  "attributes": attributes(db__system__name="postgresql"), "status": error, **times})
    level = (17, "ERROR") if status >= 500 else (9, "INFO")
    message = "database query failed: connection timeout" if status >= 500 else "request handled"
    logs.append({"timeUnixNano": str(end), "severityNumber": level[0], "severityText": level[1], "traceId": trace, "spanId": server,
                 "body": {"stringValue": f"{message} method={method} route={route} status={status} duration={duration:.3f}s"},
                 "attributes": http})


def send(path, body):
    request = urllib.request.Request(OTLP + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request, timeout=5).close()
    except OSError as e:
        print(f"cannot export to {OTLP}{path}: {e}")


def export_loop():
    resource = {"attributes": attributes(service__name="shop", service__version="1.0.0", deployment__environment__name="demo")}
    while True:
        time.sleep(2)
        with lock:
            s, l = spans[:], logs[:]
            spans.clear()
            logs.clear()
        if s:
            send("/v1/traces", {"resourceSpans": [{"resource": resource, "scopeSpans": [{"scope": {"name": "shop"}, "spans": s}]}]})
            send("/v1/logs", {"resourceLogs": [{"resource": resource, "scopeLogs": [{"scope": {"name": "shop"}, "logRecords": l}]}]})
        point = {"asDouble": random.uniform(20, 40), "timeUnixNano": str(time.time_ns())}
        gauge = {"name": "shop.active_carts", "unit": "{cart}", "gauge": {"dataPoints": [point]}}
        send("/v1/metrics", {"resourceMetrics": [{"resource": resource, "scopeMetrics": [{"scope": {"name": "shop"}, "metrics": [gauge]}]}]})


def traffic_loop():
    while True:
        time.sleep(random.expovariate(chaos["rps"]))
        handle_request()


def metrics():
    name = "http_server_request_duration_seconds"
    lines = [f"# HELP {name} Duration of HTTP server requests.", f"# TYPE {name} histogram"]
    with lock:
        for (method, route, status), (buckets, total, count) in sorted(series.items()):
            labels = f'http_request_method="{method}",http_route="{route}",http_response_status_code="{status}"'
            lines += [f'{name}_bucket{{{labels},le="{b}"}} {n}' for b, n in zip(BUCKETS, buckets)]
            lines += [f'{name}_bucket{{{labels},le="+Inf"}} {count}', f"{name}_sum{{{labels}}} {total}", f"{name}_count{{{labels}}} {count}"]
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        status, body = 200, ""
        if url.path == "/metrics":
            body = metrics()
        elif url.path == "/chaos":
            try:
                wanted = {k: float(v[0]) for k, v in parse_qs(url.query).items()}
                if set(wanted) - set(NORMAL) or wanted.get("rps", 1) <= 0:
                    raise ValueError
                chaos.update({**NORMAL, **wanted})
                body = json.dumps(chaos) + "\n"
            except ValueError:
                status, body = 400, f"use numbers for: {', '.join(NORMAL)}\n"
        else:
            body = __doc__
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    threading.Thread(target=traffic_loop, daemon=True).start()
    if OTLP:
        threading.Thread(target=export_loop, daemon=True).start()
    print(f"shop is listening on :{PORT}")
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
