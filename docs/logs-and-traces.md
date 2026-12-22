# Logs and traces

Metrics tell you **that** something is wrong, traces **where**, and logs **why**. Going from one to the
next has to take one click. In the [stack](../stack/README.md) it does.

## What to send

- Use OpenTelemetry SDKs and send everything to a Collector. Then a new backend does not change any
  application. A working configuration: [stack/otel-collector/config.yaml](../stack/otel-collector/config.yaml).
- Set `service.name`, `service.version` and `deployment.environment.name` on everything. They tie the
  signals together.
- Follow the [semantic conventions](https://opentelemetry.io/docs/specs/semconv/). The dashboard
  *Service / RED* then works without changes.
- Write structured logs with the trace ID. One event per line, no secrets, no personal data.
- Choose log levels by action. ERROR: somebody should look at it. WARN: unexpected but handled.
  INFO: what happened. DEBUG: off in production.

## Labels in Loki

Labels select streams, and each combination is a stream. Use only a few with few values, such as
`service_name`, `namespace` and `cluster`. Trace IDs, user IDs and paths belong into structured metadata
or the line itself. See [cardinality.md](cardinality.md).

## LogQL

```logql
# Errors of a service. The cheap text filter comes first
{service_name="checkout"} |= "error" | json | level="error"

# Everything about one trace
{service_name=~".+"} | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"

# Error lines per second
sum by (service_name) (rate({namespace="shop"} |= "error" [5m]))

# Most frequent messages
topk(10, sum by (msg) (count_over_time({service_name="checkout"} | json [1h])))

# 99th percentile of a duration found in the line
quantile_over_time(0.99, {service_name="checkout"} | logfmt | unwrap duration(duration) [5m]) by (route)
```

## TraceQL

```traceql
// Failed requests of a service
{ resource.service.name = "checkout" && kind = server && status = error }

// Slow requests that touched a database
{ resource.service.name = "checkout" && duration > 1s } >> { span.db.system.name != nil }

// Traces with a suspicious number of database calls (N+1)
{ span.db.system.name != nil } | count() > 50
```

## Sampling

At low volume keep everything. Later use tail sampling in the Collector: all errors, all slow requests, and
a few percent of the rest. All spans of a trace must reach the same Collector instance, so put a layer with
the `loadbalancing` exporter in front. Calculate metrics **before** sampling, or they will be wrong.

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    policies:
      - {name: errors, type: status_code, status_code: {status_codes: [ERROR]}}
      - {name: slow, type: latency, latency: {threshold_ms: 1000}}
      - {name: rest, type: probabilistic, probabilistic: {sampling_percentage: 5}}
```
