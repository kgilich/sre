# Set up and adapt

## 1. Requirements

- Prometheus, Grafana and Alertmanager. Developed against Prometheus 3.17, Alertmanager 0.35 and Grafana 13.4.
  Older versions may lack some metrics; `audit` (below) finds those.
- To build: Python 3.12+ with [uv](https://docs.astral.sh/uv/), or `pip install pyyaml`.
- To run all checks: `promtool` and `amtool`, from the Prometheus and Alertmanager releases.

To use `dist/` as it is, you need none of the build tools.

## 2. Tell the toolkit about your environment

Everything you usually need is in [toolkit.yaml](../toolkit.yaml):

| Setting | Why |
| --- | --- |
| `runbook_url` | Every alert links to its runbook. The default is a placeholder |
| `jobs` | Alerts select on `job`. If your names differ, they never fire |
| `disabled_alerts`, `overrides` | Thresholds, severity and duration without editing `rules/` |
| `alert_labels` | For routing, for example by team |
| `kubernetes` | Namespace, and the labels your Prometheus Operator and Grafana sidecar select on |

Then build, and compare with your live Prometheus:

```shell
uv run python -m sretools build
uv run python -m sretools audit --url http://prometheus.example.com:9090
```

`audit` lists every alert and panel whose metrics do not exist or whose labels do not match.
**Do not skip it.** An alert on a missing metric looks healthy and never fires.
For exporters you do not run, delete the file in `rules/` and `dashboards/`, or do not deploy it.

## 3. Install

**Prometheus and Grafana on hosts.** Copy `dist/prometheus/*.yaml` to a directory listed in
`rule_files` and reload. Import `dist/grafana/*.json`, or provision them as in
[stack/grafana/provisioning](../stack/grafana/provisioning/dashboards/dashboards.yaml).

**Kubernetes with the Prometheus Operator.**

```shell
kubectl apply --server-side -k dist/
```

This creates PrometheusRule objects and dashboard ConfigMaps. kube-prometheus-stack brings its own
Kubernetes and node alerts: use either those or these, or people get everything twice.

**Alertmanager.** Take [alertmanager.yaml](../alertmanager/alertmanager.yaml) as a starting point
and replace the receivers.

## 4. Exporters

| Job | Exporter | Not enabled by default, but used here |
| --- | --- | --- |
| `node` | node_exporter | `--collector.systemd` for HostSystemdUnitFailed. Pressure metrics need `psi=1` as a boot option on RHEL |
| `kube-state-metrics`, `kubelet`, `apiserver` | built in, or kube-state-metrics | |
| `blackbox` | blackbox_exporter | Relabel so that `instance` is the probed URL |
| `postgres` | postgres_exporter | `--collector.database_wraparound` for PostgresWraparoundRisk |
| `redis` | redis_exporter | |
| `kafka` | kafka_exporter | |
| `nginx` | nginx-prometheus-exporter | `stub_status` in NGINX |
| `otel-collector`, `loki`, `tempo` | built in | |

## 5. Multiple clusters

Rules and dashboards keep a `cluster` label if there is one, and work without it. If several
clusters share one Prometheus or Mimir, add `cluster` when scraping or in `external_labels`.
External labels are only added when data leaves Prometheus, not to local queries.

## 6. Keep it up to date

Keep your changes in `toolkit.yaml` and in new files, so that upstream updates merge cleanly.
Review the diff of `dist/` like code: it shows exactly what changes in production.
