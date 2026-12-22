"""The telemetry pipeline: OpenTelemetry Collector, Loki and Tempo."""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, steps

C = 'job="otel-collector", cluster=~"$cluster"'
R = "[$__rate_interval]"
SIGNALS = (("traces", "spans"), ("metrics", "metric_points"), ("logs", "log_records"))


def otel(name, unit):
    # The _total suffix depends on the Collector's version and settings.
    return f'sum(rate({{__name__=~"otelcol_{name}_{unit}(_total)?", {C}}}{R}))'


dashboard = Dashboard("telemetry", "Telemetry pipeline", "Do logs, metrics and traces arrive, or do we lose data?", tags=["meta"])
dashboard.variable("cluster", 'label_values(up{job=~"otel-collector|loki|tempo"}, cluster)')

dashboard.row("Data loss")
dashboard.stat("Export failures", 'max(exporter:otelcol_send_failed:ratio_rate5m{cluster=~"$cluster"})', unit="percentunit", w=6, thresholds=steps((0.01, YELLOW), (0.05, RED)),
               description="The worst exporter of the Collector. Failed data is retried first.")
dashboard.stat("Dropped by the Collector", 'sum(exporter:otelcol_enqueue_failed:rate5m{cluster=~"$cluster"})', unit="ops", w=6, thresholds=steps((0.001, RED)),
               description="Items per second lost because the sending queue is full.")
dashboard.stat("Discarded by Loki", 'sum(rate(loki_discarded_samples_total{job="loki", cluster=~"$cluster"}[$__rate_interval])) or vector(0)', unit="ops", w=6, thresholds=steps((0.001, RED)),
               description="Log lines per second rejected because of limits or bad timestamps.")
dashboard.stat("Discarded by Tempo", 'sum(rate(tempo_discarded_spans_total{job="tempo", cluster=~"$cluster"}[$__rate_interval])) or vector(0)', unit="ops", w=6, thresholds=steps((0.001, RED)),
               description="Spans per second rejected because of limits.")

dashboard.row("OpenTelemetry Collector")
dashboard.timeseries("Received", [Q(otel("receiver_accepted", u), s) for s, u in SIGNALS], unit="ops", w=8, description="Accepted from applications and agents.")
dashboard.timeseries("Sent", [Q(otel("exporter_sent", u), s) for s, u in SIGNALS], unit="ops", w=8, description="Should follow Received, except for sampling and filtering.")
dashboard.timeseries("Queue usage", Q(f"max by (exporter) (otelcol_exporter_queue_size{{{C}}} / otelcol_exporter_queue_capacity{{{C}}})", "{{exporter}}"),
                     unit="percentunit", maximum=1, w=8, description="A growing queue means the backend is too slow. At 100% data is dropped.")

dashboard.row("Loki")
LOKI = 'job="loki", cluster=~"$cluster"'
dashboard.timeseries("Requests by status", Q(f"sum by (status_code) (rate(loki_request_duration_seconds_count{{{LOKI}}}{R}))", "{{status_code}}"), unit="reqps", stack=True, w=8,
                     description="429 means rate limiting.")
dashboard.timeseries("Latency p99 by route", Q(f"histogram_quantile(0.99, sum by (le, route) (rate(loki_request_duration_seconds_bucket{{{LOKI}}}{R})))", "{{route}}"), unit="s", w=8,
                     description="Slow queries usually lack a selective label matcher or cover too long a range.")
dashboard.timeseries("Discarded lines", Q(f"sum by (tenant, reason) (rate(loki_discarded_samples_total{{{LOKI}}}{R}))", "{{tenant}} {{reason}}"), unit="ops", w=8, description="By reason.")

dashboard.row("Tempo")
TEMPO = 'job="tempo", cluster=~"$cluster"'
dashboard.timeseries("Spans received", Q(f"sum by (tenant) (rate(tempo_distributor_spans_received_total{{{TEMPO}}}{R}))", "{{tenant}}"), unit="ops", description="By tenant.")
dashboard.timeseries("Discarded spans", Q(f"sum by (tenant, reason) (rate(tempo_discarded_spans_total{{{TEMPO}}}{R}))", "{{tenant}} {{reason}}"), unit="ops", description="By reason.")
