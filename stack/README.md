# Local stack

Prometheus, Alertmanager, Grafana, Loki, Tempo and an OpenTelemetry Collector with the toolkit preloaded.
A fake shop sends real telemetry, and a simulator pretends to be hosts, Kubernetes and databases. Some of
it is broken on purpose, so that you see alerts.

```shell
docker compose -f stack/compose.yaml up -d
```

| | |
| --- | --- |
| Grafana (no login) | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Alertmanager | http://localhost:9093 |
| Shop | http://localhost:8080 |

Give it five minutes to collect data.

## Practise an incident

```shell
curl "http://localhost:8080/chaos?error_rate=0.2"   # 20% of requests fail
curl "http://localhost:8080/chaos?slow_rate=0.3"    # 30% take longer than a second
curl "http://localhost:8080/chaos"                  # back to normal
```

After a few minutes `SLOErrorBudgetBurnFast` fires. Follow the alert to its runbook, find the failing requests
on *Service / RED*, and go from a trace to its logs.

## Change something

- Rules: run `uv run python -m sretools build`, then `curl -X POST http://localhost:9090/-/reload`.
- Dashboards: run the build. Grafana picks up the change by itself.
- Alert destinations are placeholders, so `AlertmanagerNotificationsFailing` fires. That is correct.

## Clean up

```shell
docker compose -f stack/compose.yaml down --volumes
```

This is a playground: no authentication, no redundancy, no backups. All ports listen on localhost only.
