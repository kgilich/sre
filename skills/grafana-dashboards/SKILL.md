---
name: grafana-dashboards
description: Create, review or improve Grafana dashboards as code, including layout, queries, variables, units and thresholds. Use when somebody asks for a dashboard or panel, wants to visualise metrics, logs or traces, or has a cluttered or slow dashboard.
---

# Grafana dashboards

Principles: [dashboards.md](../../docs/dashboards.md). Panel types and options: [sretools/grafana.py](../../sretools/grafana.py).

## Create

1. **Write down the question** that the dashboard answers, and who asks it. It becomes the description.
2. **Look for something similar** in `dashboards/`. Extend it rather than adding a second one.
3. **Choose the structure:** RED for services, USE for resources. Overview row, then details, then rarely used panels collapsed. At most 20 panels.
4. **Check metric names** in the live Prometheus or in the exporter's source. Never invent them.
5. **Copy** [templates/dashboard.py](../../templates/dashboard.py) to `dashboards/<name>.py`. Put common matchers into a constant.
6. **Build, check and look:**
   ```shell
   uv run python -m sretools build
   uv run python -m sretools check
   uv run python -m sretools audit --url <prometheus>
   ```
   With Docker, `docker compose -f stack/compose.yaml up -d` shows it on http://localhost:3000. Data for new metrics can be added to `stack/demo/simulator.py`. If you have not seen it rendered, say so.

## Choose the panel

| You want to show | Panel |
| --- | --- |
| Is it fine right now? | `stat` with thresholds |
| Development over time | `timeseries` |
| The largest ones | `bars` with `topk` |
| Many objects with several values | `table` |
| Distribution of latency | `heatmap` |
| States over time | `timeline` |

## Every panel needs

A title without the unit, a description that says what a bad value means, a unit, a short legend, and `=~` for variables. Use colours only where they mean something, and red only for broken.

## Review

Ask of each panel: which decision depends on it? No answer means delete it. Then look for: averages that hide outliers, percentiles that were averaged, fixed ranges instead of `$__rate_interval`, missing units, more than ten lines in one graph, axes that do not start at zero, and queries over many series without a recording rule.

An existing dashboard from the UI: do not convert everything by hand. Ask which panels are really used, and rebuild those.
