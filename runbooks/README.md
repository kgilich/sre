# Runbooks

One section per alert, always in the same shape, because people read these at 3 a.m.:

- **Impact:** who suffers and how much. Decides how fast you need to be.
- **Check:** the shortest path to the cause.
- **Fix:** stop the damage first, then repair the cause.

| File | Covers |
| --- | --- |
| [slo.md](slo.md) | Error budget alerts of your services. Start here for user-facing problems |
| [probes.md](probes.md) | Endpoints and TLS certificates seen from the outside |
| [host.md](host.md) | Linux hosts |
| [kubernetes.md](kubernetes.md) | Workloads, volumes, nodes, API |
| [postgres.md](postgres.md), [redis.md](redis.md), [kafka.md](kafka.md), [nginx.md](nginx.md) | Data stores and middleware |
| [prometheus.md](prometheus.md) | Prometheus and Alertmanager |
| [telemetry.md](telemetry.md) | OpenTelemetry Collector, Loki, Tempo |

These are generic. Add what only your team knows: links to dashboards, owners, how to fail
over, whom to call. After every incident, fix the runbook while you still remember what was missing.

`python -m sretools check` makes sure that every alert has a section here.
To write a new runbook with more depth, use [templates/runbook.md](../templates/runbook.md).
