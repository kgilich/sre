"""RED (rate, errors, duration) for HTTP services with OpenTelemetry metrics.

For another framework, change METRIC and the label names below.
"""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, steps

METRIC = "http_server_request_duration_seconds"
STATUS, ROUTE, METHOD = "http_response_status_code", "http_route", "http_request_method"
SELECTOR = f'cluster=~"$cluster", job=~"$job", {ROUTE}=~"$route"'


def rate(suffix, by="", extra=""):
    grouping = f" by ({by})" if by else ""
    return f"sum{grouping} (rate({METRIC}_{suffix}{{{SELECTOR}{extra}}}[$__rate_interval]))"


def errors(by=""):
    # "or 0 *" shows 0% instead of "No data" while there are no errors.
    return f"(({rate('count', by, f', {STATUS}=~"5.."')}) or 0 * {rate('count', by)}) / ({rate('count', by)} > 0)"


def quantile(q, by=""):
    return f"histogram_quantile({q}, {rate('bucket', f'le, {by}' if by else 'le')})"


dashboard = Dashboard(
    "service-red", "Service / RED",
    "Is the service healthy for its users? Traffic, errors and latency, then logs and traces.",
    tags=["service"],
)
dashboard.variable("cluster", f"label_values({METRIC}_count, cluster)")
dashboard.variable("job", f'label_values({METRIC}_count{{cluster=~"$cluster"}}, job)', label="Service")
dashboard.variable("route", f'label_values({METRIC}_count{{cluster=~"$cluster", job=~"$job"}}, {ROUTE})')
dashboard.datasource("loki", "Loki", "loki")
dashboard.datasource("tempo", "Tempo", "tempo")
dashboard.textbox("search", "Log search")

dashboard.row("Overview")
dashboard.stat("Request rate", rate("count"), unit="reqps", w=6, description="Requests per second, all status codes.")
dashboard.stat("Error ratio", errors(), unit="percentunit", decimals=2, w=6,
               thresholds=steps((0.001, YELLOW), (0.01, RED)),
               description="Share of requests answered with 5xx. Align the thresholds with your SLO.")
dashboard.stat("Latency p50", quantile(0.5), unit="s", w=6, description="The typical request.")
dashboard.stat("Latency p99", quantile(0.99), unit="s", w=6, thresholds=steps((0.5, YELLOW), (1, RED)),
               description="The slowest 1% of requests. Align the thresholds with your SLO.")

dashboard.row("Rate and errors")
dashboard.timeseries("Requests by status", Q(rate("count", STATUS), f"{{{{{STATUS}}}}}"), unit="reqps", stack=True,
                     description="A sudden drop in traffic is as suspicious as a rise in errors.")
dashboard.timeseries("Error ratio by route", Q(errors(ROUTE), f"{{{{{ROUTE}}}}}"), unit="percentunit",
                     description="Tells a single broken endpoint from a problem of the whole service.")

dashboard.row("Duration")
dashboard.timeseries("Latency percentiles", [Q(quantile(q), name) for q, name in ((0.5, "p50"), (0.9, "p90"), (0.99, "p99"))],
                     unit="s", colors={"p50": "blue", "p90": YELLOW, "p99": ORANGE},
                     description="Accuracy is limited by the histogram buckets. A flat line at the highest bucket means the real value is above it.")
dashboard.heatmap("Latency distribution", rate("bucket", "le"),
                  description="Shows what percentiles hide, such as two separate groups of fast and slow requests.")
dashboard.table("Routes", [
    ("Requests/s", rate("count", f"{ROUTE}, {METHOD}"), "reqps", None),
    ("Errors", errors(f"{ROUTE}, {METHOD}"), "percentunit", steps((0.001, YELLOW), (0.01, RED))),
    ("p99", quantile(0.99, f"{ROUTE}, {METHOD}"), "s", None),
], by={METHOD: "Method", ROUTE: "Route"}, sort="Requests/s",
    description="Where to look first: high traffic combined with errors or high latency.")

dashboard.row("Logs and traces", collapsed=True)
dashboard.logs("Logs", '{service_name=~"$job", service_name=~".+"} |= "$search"',
               description="Needs Loki with a service_name label. Click a trace_id to open the trace.")
dashboard.traces("Failed or slow requests", '{ resource.service.name =~ "$job" && kind = server && (status = error || duration > 1s) }',
                 description="Needs Tempo. Server spans that failed or took over a second.")
