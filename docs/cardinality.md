# Cardinality and cost

Every combination of label values is a series. Series cost memory in Prometheus, streams cost
performance in Loki, and both cost money in hosted services.

`series = metric names × label values × label values × ... × instances`

A histogram with 14 buckets, 50 routes, 5 methods, 6 status codes and 20 pods has up to
16 × 50 × 5 × 6 × 20 = 480,000 series.

## Find it

```shell
uv run python -m sretools cardinality --url http://prometheus.example.com:9090
```

```promql
# Series per job
sort_desc(sum by (job) (scrape_samples_post_metric_relabeling))

# Values of a label of one metric
count(count by (route) (http_requests_total))

# New series per second. High values mean churn
rate(prometheus_tsdb_head_series_created_total[5m])
```

## Reduce it

In this order:

1. **Fix the source.** Use route templates (`/users/{id}`), not paths. No user IDs, request IDs, e-mail
   addresses, error texts or timestamps in labels.
2. **Drop what nobody uses.** Compare with the metrics used in rules and dashboards.
3. **Aggregate** with recording rules, and send only the aggregate to long-term storage.
4. **Limit the damage** of the next mistake with `sample_limit` and `label_limit` per job.

```yaml
scrape_configs:
  - job_name: app
    sample_limit: 50000
    metric_relabel_configs:
      # Drop metrics
      - source_labels: [__name__]
        regex: go_gc_.*|http_response_size_bytes_bucket
        action: drop
      # Drop buckets that nobody needs
      - source_labels: [__name__, le]
        regex: http_request_duration_seconds_bucket;(0\.005|0\.075|7\.5)
        action: drop
```

Careful with `labeldrop`: if series differ only in that label, they collide and samples get lost.
Native histograms need one series instead of one per bucket, so consider them for new metrics.

## Which labels are fine?

| Good | Bad |
| --- | --- |
| `method`, `status_code`, `route` as a template, `region`, `version` | `user_id`, `trace_id`, `email`, `url`, `error_message`, `timestamp` |

As a rule of thumb, keep a label below 100 values and a metric below 10,000 series per job. Details about
single events belong into logs, traces and exemplars.
