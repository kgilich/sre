---
name: promql
description: Write, explain, debug or optimise PromQL queries, including rates, percentiles, joins, and queries that return nothing, wrong numbers or run slowly. Use for any question about querying Prometheus, Mimir, Thanos or a Grafana panel with a Prometheus data source.
---

# PromQL

Recipes and traps: [promql.md](../../docs/promql.md).

## Method

1. **Clarify the question** in one sentence: which number, per what, over which time?
2. **Find out the type.** Counter (`_total`, `_count`, `_sum`, `_bucket`) needs `rate` or `increase`. A gauge must not have them. A native histogram has no `_bucket`.
3. **Check names and labels** against real data if you can reach a Prometheus:
   ```shell
   curl -sG "$PROM/api/v1/series" --data-urlencode 'match[]=<metric>' --data-urlencode "start=$(date -d '-10 min' +%s)" | head -c 2000
   ```
   If you cannot, state which names you assumed.
4. **Build from the inside out:** selector, `rate`, aggregation, ratio, threshold.
5. **Check plausibility:** the unit, the order of magnitude, and what happens with no traffic or no errors.

## Always

- `rate` before `sum`. `le` stays inside `histogram_quantile`. Sum both sides before dividing.
- `$__rate_interval` in Grafana. A fixed range of at least four scrape intervals in rules.
- Name the labels you keep with `by (...)`. `without (...)` lets new labels through.

## Returns nothing

Take it apart from the outside inwards. The usual causes in order of frequency: a wrong label value, different label sets on both sides, a range with fewer than two samples, a comparison that filters everything, no error series yet (`or 0 * total`).

## Too slow

Narrow the selector first, then shorten the range, then create a recording rule named `level:metric:operation`, for example `job:http_requests:rate5m`. Avoid `=~".*"` on metrics with many series, and subqueries with a small step.

## Answer with

The query, one sentence per part that is not obvious, the unit of the result, and the assumptions you made.
