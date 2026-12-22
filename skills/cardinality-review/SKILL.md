---
name: cardinality-review
description: Investigate high cardinality, Prometheus memory growth, series churn or observability costs, and propose relabeling and instrumentation fixes. Use when Prometheus is slow or killed for memory, a metrics or logs bill is too high, or when reviewing new metrics and labels.
---

# Cardinality review

Background: [cardinality.md](../../docs/cardinality.md).

## 1. Measure

```shell
uv run python -m sretools cardinality --url <prometheus> --top 20
```

Then for each large metric: which label causes it?

```promql
count(count by (<label>) (<metric>))
```

Is it **size** (many series all the time) or **churn** (new series all the time)? Compare `prometheus_tsdb_head_series` with `rate(prometheus_tsdb_head_series_created_total[5m])`.

## 2. Is it used?

Before you propose to drop something, search in `rules/`, `slo/`, `dashboards/`, and in the user's other dashboards and alerts. You cannot see ad-hoc queries and dashboards elsewhere, so say that.

## 3. Propose

Sort by saved series divided by effort. For each proposal give the saved series (measured, not guessed), what is lost, and the exact configuration.

1. Remove the label in the application. The best and slowest solution.
2. `metric_relabel_configs` with `action: drop`. Works at once, and is easy to undo.
3. Fewer histogram buckets, or native histograms.
4. Aggregate with recording rules, and keep the raw data only for a short time.

Danger: `labeldrop` on a label that distinguishes series creates duplicates and loses samples. Drop the metric, or aggregate it instead.

## 4. Prevent

`sample_limit` per job with some reserve, the alerts `PrometheusSeriesGrowth` and `PrometheusSampleLimitHit`, and a look at labels in code review: is the number of values limited, and who limits it?

For Loki, the same applies to stream labels. Values with high cardinality go into structured metadata.
