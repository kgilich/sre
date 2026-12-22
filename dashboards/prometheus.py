"""Prometheus itself: health, capacity and cardinality."""

from sretools.grafana import RED, YELLOW, Dashboard, Q, steps

SEL = 'job="prometheus", cluster=~"$cluster", instance=~"$instance"'
R = "[$__rate_interval]"

dashboard = Dashboard("prometheus", "Prometheus / Health", "Can we trust the monitoring, and what makes it expensive?", tags=["meta"])
dashboard.variable("cluster", 'label_values(prometheus_build_info{job="prometheus"}, cluster)')
dashboard.variable("instance", 'label_values(prometheus_build_info{job="prometheus", cluster=~"$cluster"}, instance)')

dashboard.row("Health")
dashboard.stat("Targets down", 'count(up{cluster=~"$cluster"} == 0) or vector(0)', thresholds=steps((1, RED)), description="Scrape targets that do not respond.")
dashboard.stat("Rule failures", f"sum(increase(prometheus_rule_evaluation_failures_total{{{SEL}}}[15m]))", thresholds=steps((1, RED)),
               description="Failed rule evaluations in 15 minutes. Failing alert rules cannot fire.")
dashboard.stat("Alerts dropped", f"sum(increase(prometheus_notifications_dropped_total{{{SEL}}}[15m]))", thresholds=steps((1, RED)),
               description="Notifications that never reached Alertmanager, in 15 minutes.")
dashboard.stat("Active series", f"sum(prometheus_tsdb_head_series{{{SEL}}})", description="The main driver of memory use. Plan roughly 4 to 8 KiB each.")
dashboard.stat("Samples per second", f"sum(rate(prometheus_tsdb_head_samples_appended_total{{{SEL}}}{R}))", description="Ingestion rate. The main driver of disk use.")
dashboard.stat("Memory per series", f"sum(process_resident_memory_bytes{{{SEL}}}) / sum(prometheus_tsdb_head_series{{{SEL}}})", unit="bytes",
               description="Resident memory divided by active series. Much higher than usual suggests expensive queries.")

dashboard.row("Cardinality")
dashboard.timeseries("Active series", Q(f"prometheus_tsdb_head_series{{{SEL}}}", "{{instance}}"), description="A step means a new metric or label. Slow growth means churn.")
dashboard.timeseries("New series per second", Q(f"rate(prometheus_tsdb_head_series_created_total{{{SEL}}}{R})", "{{instance}}"),
                     description="Churn. Constantly high values come from labels such as pod, version or request ID.")
dashboard.bars("Largest jobs", 'sort_desc(topk(15, sum by (job) (scrape_samples_post_metric_relabeling{cluster=~"$cluster"})))', legend="{{job}}", h=10,
               description="Samples per scrape after relabeling. Continue with: python -m sretools cardinality")
dashboard.bars("Slowest scrapes", 'sort_desc(topk(15, max by (job, instance) (scrape_duration_seconds{cluster=~"$cluster"})))', legend="{{job}} {{instance}}", unit="s", h=10,
               description="Scrapes that exceed the timeout count as down.")

dashboard.row("Rules, queries and remote write")
dashboard.timeseries("Rule group duration", Q(f"topk(10, prometheus_rule_group_last_duration_seconds{{{SEL}}} / prometheus_rule_group_interval_seconds{{{SEL}}})", "{{rule_group}}"),
                     unit="percentunit", w=8, description="Evaluation time as a share of the interval. At 100% evaluations are skipped.")
dashboard.timeseries("Query duration p90", Q(f'max by (slice) (prometheus_engine_query_duration_seconds{{{SEL}, quantile="0.9"}})', "{{slice}}"),
                     unit="s", w=8, description="By phase. A long queue_time means too many concurrent queries.")
dashboard.timeseries("Remote write lag", Q(
    f"prometheus_remote_storage_queue_highest_timestamp_seconds{{{SEL}}} - prometheus_remote_storage_queue_highest_sent_timestamp_seconds{{{SEL}}}", "{{instance}} {{remote_name}}"),
    unit="s", w=8, description="Empty when remote write is not used.")
