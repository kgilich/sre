# Service level objectives

An SLO is an agreement on how reliable a service has to be. The rest is the **error budget**: the
failures you may have. While there is budget, you ship. When it is gone, you repair.

## Choose the indicator (SLI)

`SLI = good events / all valid events`. Measure as close to the user as you can.

| Kind of service | Usual indicators |
| --- | --- |
| API, website | Availability: share without 5xx. Latency: share faster than a threshold |
| Pipeline, queue | Freshness: share processed within a time. Correctness |
| Storage | Availability, durability |
| Batch job | Share of runs that finish in time |

- Two or three SLOs per service. Start with availability and latency of the most important user journey.
- Express latency as "99% faster than 500 ms", not as "p99 below 500 ms". A share can be added up over
  time and instances, a percentile cannot.
- Exclude what is not your fault (most 4xx) and what is not a user (health checks, bots).

## Choose the objective

Start with what you achieve today, minus a little. Then ask whether users are content with that.

| Objective | Allowed full outage in 30 days |
| --- | --- |
| 99% | 7 h 12 min |
| 99.5% | 3 h 36 min |
| 99.9% | 43 min |
| 99.95% | 22 min |
| 99.99% | 4 min 19 s |

Each additional nine costs far more than the one before. With 99.99%, no person reacts fast enough, so
everything must recover by itself. And you cannot be better than the services you hard-depend on.

## Define it

Copy [slo/example-shop.yaml](../slo/example-shop.yaml):

```yaml
service: checkout
labels: {team: payments}      # added to the alerts
slos:
  - name: availability
    objective: 99.9           # percent
    window: 30d               # default
    sli:
      errors: sum(rate(http_requests_total{job="checkout", code=~"5.."}[$window]))
      total: sum(rate(http_requests_total{job="checkout"}[$window]))
    min_request_rate: 0.1     # optional: do not alert below this many requests per second
```

- Use `good:` instead of `errors:` where that is easier, typically for latency with histogram buckets.
- Keep the literal `[$window]`. The generator fills it in.
- `alerting: false` records the SLO without alerts, which is good for a trial period.
- When you delete the example, delete `rules/tests/slo.yaml` too, because it tests the generator with it.
- To split by cluster, use `sum by (cluster) (...)` in both queries.

`python -m sretools build` creates these series, all with the labels `service` and `slo`:

| Series | Meaning |
| --- | --- |
| `slo:error_ratio:rate5m` ... `rate3d` | Share of bad events per time window |
| `slo:error_ratio:window` | The same for the whole SLO window |
| `slo:error_budget_remaining:ratio` | 1 = untouched, 0 = used up, negative = SLO missed |
| `slo:objective:ratio` | The objective, for dashboards |

Right after the installation the long windows contain little data. Budget figures become meaningful
once the recording rules have run for the length of the window.

## How the alerts work

**Burn rate** is how fast the budget disappears: at 1 it lasts exactly for the window. The alerts follow
the multiwindow, multi-burn-rate method of the SRE Workbook. Values for 30 days:

| Alert | Severity | Burn rate | Long and short window | Budget spent by then |
| --- | --- | --- | --- | --- |
| `SLOErrorBudgetBurnFast` | critical | 14.4 | 1h and 5m | 2% |
| `SLOErrorBudgetBurnFast` | critical | 6 | 6h and 30m | 5% |
| `SLOErrorBudgetBurnSlow` | warning | 3 | 1d and 2h | 10% |
| `SLOErrorBudgetBurnSlow` | warning | 1 | 3d and 6h | 10% |

The long window makes sure that it matters, the short one that it is still going on. For other SLO
windows the generator adjusts the burn rates.

**Low traffic** is the usual source of false pages: with 10 requests per hour, one failure is an error
ratio of 10%. Use `min_request_rate`, add synthetic requests, combine similar services into one SLO, or
choose a lower objective.

## Use the budget

An SLO without consequences is a chart. Agree on them in advance, with
[templates/error-budget-policy.md](../templates/error-budget-policy.md). Document the SLO itself with
[templates/slo-document.md](../templates/slo-document.md) and review it every quarter.

## Sources

- [Implementing SLOs](https://sre.google/workbook/implementing-slos/) and
  [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), The Site Reliability Workbook
