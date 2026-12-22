# SRE toolkit

Tested Prometheus alerts, Grafana dashboards, SLOs, runbooks and AI agent skills for Site Reliability
Engineers. Not tied to any company or product. Take what you need, change what you like.

## What is inside

| | |
| --- | --- |
| [rules/](rules/) | 73 alerts for hosts, Kubernetes, PostgreSQL, Redis, Kafka, NGINX, probes, the telemetry pipeline and Prometheus itself. Each one has a unit test and a runbook |
| [slo/](slo/) | SLOs in a few lines of YAML, turned into multiwindow burn-rate alerts and error budgets |
| [dashboards/](dashboards/) | 12 Grafana dashboards, defined in short Python files, with finished JSON in [dist/grafana/](dist/grafana/) |
| [runbooks/](runbooks/README.md) | Impact, check and fix for every alert |
| [alertmanager/](alertmanager/alertmanager.yaml) | Routing by severity, safe inhibition rules, message templates |
| [skills/](skills/) | 10 skills for Claude Code: incidents, alerts, PromQL, SLOs, dashboards, postmortems and more |
| [docs/](docs/) | Guides and cookbooks for people |
| [templates/](templates/README.md) | Incident, postmortem, production readiness, SLO, error budget policy, handover |
| [stack/](stack/README.md) | Everything running on your computer, with simulated infrastructure and faults |

## Quick start

**Try it.** With Docker, then open http://localhost:3000:

```shell
docker compose -f stack/compose.yaml up -d
```

**Use it as it is.** Take [dist/prometheus/](dist/prometheus/) and [dist/grafana/](dist/grafana/), or run
`kubectl apply --server-side -k dist/` with the Prometheus Operator. First set `runbook_url` and your job names.

**Adapt it.** Edit [toolkit.yaml](toolkit.yaml), build, and let the audit tell you what does not fit your
Prometheus. Needs [uv](https://docs.astral.sh/uv/). More in [docs/setup.md](docs/setup.md).

```shell
uv run python -m sretools build
uv run python -m sretools audit --url http://prometheus.example.com:9090
```

**Use the skills** in Claude Code:

```shell
claude plugin marketplace add <owner>/<repository>
claude plugin install sre-toolkit@sre-toolkit
```

Then ask, for example, "write an alert for our job queue" or "we have an outage in checkout".
The skills are plain Markdown, so they are useful as checklists without an agent too.

## Commands

All start with `uv run python -m sretools`. The last three only read from Prometheus.

| Command | What it does |
| --- | --- |
| `build` | Generates `dist/` from `rules/`, `slo/`, `dashboards/` and `toolkit.yaml` |
| `check` | Lints everything and runs the rule tests. Uses `promtool` and `amtool` |
| `audit` | Finds alerts that can never fire, and panels without data, because metrics or labels are missing |
| `cardinality` | Shows which metrics and labels cost the most |
| `noise` | Ranks alerts by how long and how often they fired |

## Principles

- **Page on symptoms.** Users notice errors and latency, not CPU usage. Causes become tickets.
- **Every alert can be acted on**, has a runbook, and is tested against healthy targets too.
- **Missing data is a problem, not silence.** That is why there are `audit`, `SLODataMissing` and `Watchdog`.
- **Configuration instead of forks.** Your changes live in `toolkit.yaml`, so updates merge cleanly.
- **Few dependencies.** Python and PyYAML. The output needs neither.

## Guides

[Set up and adapt](docs/setup.md) ·
[Alerting](docs/alerting.md) ·
[SLOs](docs/slo.md) ·
[Dashboards](docs/dashboards.md) ·
[PromQL cookbook](docs/promql.md) ·
[Logs and traces](docs/logs-and-traces.md) ·
[Cardinality and cost](docs/cardinality.md) ·
[Incident response](docs/incident-response.md) ·
[Contributing](CONTRIBUTING.md)
