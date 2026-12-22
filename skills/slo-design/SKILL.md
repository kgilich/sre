---
name: slo-design
description: Define service level objectives, choose indicators and targets, generate multi-burn-rate alerts and error budget policies. Use when somebody asks about SLO, SLI, SLA, error budget, burn rate, reliability targets, or which alerts a service needs.
---

# SLO design

Background and file format: [slo.md](../../docs/slo.md).

## 1. Understand the service

Ask only for what you cannot find in the code or metrics:

- Who uses it, and which journey hurts most when it fails?
- Where can you measure closest to the user: load balancer, server, client?
- What was achieved in the last 30 to 90 days?
- Which hard dependencies are there, and what do they promise?

## 2. Propose

Two SLOs are a good start: availability and latency. For each one give the indicator in words, the query, the objective, the reason for it, and what it does not see. Convert the objective into minutes of outage per month, because that is what people can judge.

If data is available, check the objective against the past:

```promql
1 - sum(increase(<errors>[30d])) / sum(increase(<total>[30d]))
```

An objective that was missed every month gets ignored. One that is always at 100% teaches nothing.

## 3. Write

1. Copy `slo/example-shop.yaml` to `slo/<service>.yaml`. Keep the literal `[$window]` in the queries.
2. For latency, `le` must be an existing bucket boundary. Check it.
3. With little traffic (below about one request per second) set `min_request_rate` and explain the trade-off.
4. For the first two weeks suggest `alerting: false`, unless the service has no alerts at all.
5. Build and check:
   ```shell
   uv run python -m sretools build
   uv run python -m sretools check
   uv run python -m sretools audit --url <prometheus>
   ```

## 4. Agree

Fill in [slo-document.md](../../templates/slo-document.md) and [error-budget-policy.md](../../templates/error-budget-policy.md). The product owner has to agree: you can propose numbers, but not decide them.

## Push back when

- somebody wants 100%, or more than the dependencies offer
- the indicator is CPU, memory or uptime of a process, which users do not see
- an average or a percentile over time is to be the target. Suggest a share of requests instead
- there are more than three SLOs per service
