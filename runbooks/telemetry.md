# Telemetry pipeline

Applications are usually fine while these fire, but you are losing sight of them. Dashboard: *Telemetry pipeline*.

## OtelCollectorExportFailing

**Impact:** Data is retried for a while (5 minutes by default) and then lost.

**Check:** The Collector log names the error. Is the backend healthy? *429*: rate limit. *401/403*: credentials. *413*: batches are too large. *Unavailable* or timeouts: network or overload.

**Fix:** Repair the backend or adjust its limits. If outages happen repeatedly, add a persistent queue (`file_storage`) to the exporter.

## OtelCollectorDroppingData

**Impact:** Data is being lost for good.

**Check:** Is the backend slow or down ([OtelCollectorExportFailing](#otelcollectorexportfailing)), or did the volume rise? Compare *Received* and *Sent*.

**Fix:** Backend slow: repair it first. More volume: scale the Collector, raise `num_consumers`, or reduce data by sampling and filtering. A larger `queue_size` only buys time and costs memory.

## OtelCollectorQueueFilling

**Impact:** None yet. Losses start at 100%.

**Check:** The same as [OtelCollectorDroppingData](#otelcollectordroppingdata).

**Fix:** Act before the queue is full. The options are the same.

## OtelCollectorRefusingData

**Impact:** Applications must retry, use more memory, and finally drop data.

**Check:** Search the Collector log for *memory_limiter*. Compare memory use with its limit.

**Fix:** Give the Collector more memory or replicas. For tail sampling, shorten `decision_wait` or lower `num_traces`. Find the application that sends much more than before.

## LokiRequestErrors

**Impact:** Logs are missing, or searches fail.

**Check:** The route tells you which: `push` is ingestion, `query` is search. Read the Loki log for that component. Is object storage reachable? Is a disk full? Are ring members unhealthy (`/ring`)?

**Fix:** Ingestion comes first. Restore storage and forget dead ring members. For queries, limit range and parallelism.

## LokiDiscardingLogs

**Impact:** The rejected lines are lost.

**Check:** The `reason` label: `rate_limited`, `per_stream_rate_limit`, `stream_limit` (too many label combinations), `line_too_long`, `greater_than_max_sample_age` (too old).

**Fix:** Find the noisy source first and reduce its logging. For stream limits, move labels with many values to structured metadata. Raise `limits_config` values only on purpose. See [docs/cardinality.md](../docs/cardinality.md).

## TempoDiscardingSpans

**Impact:** Traces have gaps or are missing.

**Check:** The `reason` label: `trace_too_large`, `live_traces_exceeded` or `rate_limited`.

**Fix:** `trace_too_large` often comes from an endless loop or a batch job in a single trace: split it with span links. Otherwise sample more in the Collector or raise the limits in `overrides`.
