---
name: toolkit-setup
description: Adapt this SRE toolkit to an environment and roll it out - map job names, find alerts without data, set thresholds and routing, deploy rules and dashboards. Use when somebody wants to install, configure, customise or upgrade the toolkit, or asks why its alerts or dashboards show no data.
---

# Set up the toolkit

Full description: [setup.md](../../docs/setup.md).

1. **Ask** for the Prometheus URL, how Prometheus and Grafana are deployed (Operator, Helm, files), and which components are used. If you cannot reach Prometheus, ask for the output of `count by (job) (up)`.
2. **Map jobs.** Compare the names with the exporter table in setup.md, and enter differences in `toolkit.yaml` under `jobs`.
3. **Set** `runbook_url`, `alert_labels` and, for Kubernetes, the labels that the Operator and the Grafana sidecar select on. Read them from the cluster: `kubectl get prometheus -A -o yaml | grep -A5 ruleSelector`.
4. **Build and audit:**
   ```shell
   uv run python -m sretools build
   uv run python -m sretools audit --url <prometheus>
   ```
5. **Discuss each finding.** The metric does not exist: exporter missing or collector disabled? The labels do not match: is a mapping missing? Component not in use: remove its files from the deployment. Repeat until the audit is clean or every remaining point is explained.
6. **Look for duplicates.** Does kube-prometheus-stack or another mixin already bring similar alerts? Then choose one.
7. **Start quietly.** Suggest to route everything to a test channel for one or two weeks, then review with the `alert-noise-review` skill, and only then switch on paging.
8. **Test the whole way** to the pager with a test alert. Ask first, because somebody will be paged.

Change only `toolkit.yaml` and new files if possible, so that upgrades stay simple. Never edit `dist/` by hand. Deploy only after the user has seen the diff and agreed. Tokens belong into `PROMETHEUS_TOKEN`, never into a file or into the chat.
