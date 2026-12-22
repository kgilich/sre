# PromQL cookbook

Replace the metric names with yours. `$__rate_interval` is for Grafana. In rules use a fixed range of at
least four times the scrape interval, usually `5m`.

## Rate, errors, duration

```promql
# Requests per second by service
sum by (job) (rate(http_requests_total[5m]))

# Error ratio that shows 0 instead of nothing while there are no errors
(sum by (job) (rate(http_requests_total{code=~"5.."}[5m])) or 0 * sum by (job) (rate(http_requests_total[5m])))
  / sum by (job) (rate(http_requests_total[5m]))

# 99th percentile over all instances. Keep le, aggregate the rest
histogram_quantile(0.99, sum by (le, job) (rate(http_request_duration_seconds_bucket[5m])))

# The same with native histograms
histogram_quantile(0.99, sum by (job) (rate(http_request_duration_seconds[5m])))

# Share of requests faster than 500 ms. 0.5 must be a bucket boundary
sum(rate(http_request_duration_seconds_bucket{le="0.5"}[5m])) / sum(rate(http_request_duration_seconds_count[5m]))

# Average duration
sum(rate(http_request_duration_seconds_sum[5m])) / sum(rate(http_request_duration_seconds_count[5m]))
```

## Compare and predict

```promql
# Traffic compared with the same time last week
sum(rate(http_requests_total[5m])) / sum(rate(http_requests_total[5m] offset 1w))

# Hours until the disk is full, at the speed of the last 6 hours
node_filesystem_avail_bytes / -deriv(node_filesystem_avail_bytes[6h]) / 3600 > 0

# Instances that differ from the rest: more than 3 standard deviations
abs(m - on (job) group_left avg by (job) (m)) > on (job) group_left 3 * stddev by (job) (m)
```

## Join and find

```promql
# Add a label from an info metric
sum by (pod, namespace) (rate(container_cpu_usage_seconds_total[5m]))
  * on (namespace, pod) group_left (node) kube_pod_info

# Something should exist, but does not
absent(up{job="checkout"})

# Expected in every cluster, but missing in some
count by (cluster) (up{job="node"}) unless count by (cluster) (up{job="checkout"})

# Restarts in the last hour
changes(process_start_time_seconds[1h]) > 0

# What changed: deployments in the last 30 minutes
changes(kube_deployment_status_observed_generation[30m]) > 0
```

## Traps

| Trap | Why | Instead |
| --- | --- | --- |
| `rate(sum(x))` | The sum hides counter resets | `sum(rate(x))` |
| `avg` of percentiles | Has no meaning | Aggregate buckets, then calculate the quantile |
| `avg` of ratios | A quiet instance counts as much as a busy one | Sum both sides, then divide |
| `rate(gauge)`, `delta(counter)` | Wrong for the type | `deriv` or `delta` for gauges, `rate` or `increase` for counters |
| `irate` in alerts | Looks at two samples only, so it flaps | `rate` |
| `increase()` returns 1.3 | It extrapolates to the edges of the range | Expect it, or use `round()` |
| `errors / total` is empty | No error series exists yet | `errors or 0 * total` |
| `a / b` is empty | The label sets differ | `on (...)` or `ignoring (...)`, `group_left` |
| `label=""` | Also matches series without that label | Use this on purpose |
| `code=~"5"` | Expressions are anchored at both ends | `code=~"5.."` |
| `a or b` with different labels | Returns both, not one or the other | `a or on () b` |

## When a query returns nothing

1. Remove parts from the outside inwards until something appears.
2. Check the labels: `count by (job, instance) (metric)`.
3. Check the range: it must contain at least two samples.
4. Check both sides of an operator on their own and compare their labels.
