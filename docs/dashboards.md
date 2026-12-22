# Dashboards

A dashboard answers a question. If you cannot write the question down, you do not need the dashboard.

## Principles

- **The answer comes first.** The top row says whether everything is fine. Details follow below.
- **One dashboard per question**, with links between them: service, then workload, then host.
- **RED for services** (rate, errors, duration), **USE for resources** (utilisation, saturation, errors).
- **Colour means something.** Red means broken. Only values with a threshold get a colour.
- **At most 20 panels.** Collapse what people rarely need.
- **Every panel has a description** that says what a bad value means. The build checks that.
- **Always set units**, and start axes at zero unless there is a reason not to.
- **Dashboards are code.** Try things out in the UI, then put them into the repository.

## Included

| Dashboard | Question |
| --- | --- |
| Service / RED | Is the service healthy for its users? |
| SLO / Error budgets | Do we keep our promises, and can we afford risk? |
| On-call / Alerts | What is firing, and which alerts are noise? |
| Kubernetes / Cluster | Is the cluster healthy, and does it have room? |
| Kubernetes / Workload | Why is my workload slow, restarting or not starting? |
| Host / USE | Which host is in trouble, and what is the bottleneck? |
| PostgreSQL, Redis, Kafka, NGINX | Is it up, and what limits it? |
| Prometheus / Health | Can we trust the monitoring, and what makes it expensive? |
| Telemetry pipeline | Do we lose logs, metrics or traces? |

## Write one

Each file in `dashboards/` defines one dashboard. Start with
[templates/dashboard.py](../templates/dashboard.py):

```python
from sretools.grafana import RED, YELLOW, Dashboard, Q, steps

dashboard = Dashboard("queue", "Queue", "Do messages get processed in time?", tags=["messaging"])
dashboard.variable("queue", "label_values(queue_depth, queue)")

dashboard.row("Overview")
dashboard.stat("Oldest message", 'max(queue_oldest_message_age_seconds{queue=~"$queue"})', unit="s",
               thresholds=steps((60, YELLOW), (600, RED)), description="Above 10 minutes customers notice.")
dashboard.timeseries("Depth", Q('queue_depth{queue=~"$queue"}', "{{queue}}"),
                     description="Steady growth means that consumers do not keep up.")
```

Panel types are `stat`, `timeseries`, `bars`, `heatmap`, `timeline`, `table`, `logs` and `traces`. The options
are documented in [sretools/grafana.py](../sretools/grafana.py). Panels arrange themselves. Units use
[Grafana's identifiers](https://github.com/grafana/grafana/blob/main/packages/grafana-data/src/valueFormats/categories.ts),
such as `s`, `bytes`, `reqps` and `percentunit` (0 to 1).

Then run `python -m sretools build`. The `uid` must never change, because links depend on it.

**You prefer the UI?** Export the JSON model and keep it in a directory of your own. `dist/` is overwritten.

## Queries

- Use `$__rate_interval` with `rate`, never a fixed range. Set the scrape interval in the data source.
- Match variables with `=~`, so that several values and *All* work.
- In tables use instant queries.
- If a panel needs more than a few seconds, add a recording rule.
