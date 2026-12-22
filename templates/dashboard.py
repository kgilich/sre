"""<Component>. Copy this file to dashboards/<name>.py and run: python -m sretools build"""

from sretools.grafana import RED, YELLOW, Dashboard, Q, steps

# Every query uses the same matchers. Use =~ so that "All" works.
SEL = 'job="my-job", cluster=~"$cluster", instance=~"$instance"'
R = "[$__rate_interval]"

# The first argument becomes the uid. Never change it: links depend on it.
dashboard = Dashboard("my-component", "My component", "The question this dashboard answers.", tags=["my-tag"])
dashboard.variable("cluster", 'label_values(up{job="my-job"}, cluster)')
dashboard.variable("instance", 'label_values(up{job="my-job", cluster=~"$cluster"}, instance)')

dashboard.row("Overview")
dashboard.stat("Instances up", f"sum(up{{{SEL}}}) / count(up{{{SEL}}})", unit="percentunit",
               thresholds=steps((1, "green"), base=RED), description="What a bad value means.")
dashboard.stat("CPU", f"max(rate(process_cpu_seconds_total{{{SEL}}}{R}))", unit="short", decimals=2,
               thresholds=steps((0.8, YELLOW), (1, RED)), description="Cores used by the busiest instance.")

dashboard.row("Details")
dashboard.timeseries("Memory", Q(f"process_resident_memory_bytes{{{SEL}}}", "{{instance}}"), unit="bytes",
                     description="Steady growth suggests a leak.")
dashboard.timeseries("Open files", [
    Q(f"max(process_open_fds{{{SEL}}})", "open"), Q(f"min(process_max_fds{{{SEL}}})", "limit"),
], unit="none", colors={"limit": RED}, dashed=["limit"], description="At the limit new connections fail.")
