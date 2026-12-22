"""On-call health: what fires now, and which alerts are noise."""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, steps

FIRING = 'ALERTS{alertstate="firing", severity=~"$severity", alertname!="Watchdog"}'
SUMMARY = "sum by (alertname, severity)"

dashboard = Dashboard(
    "alerts", "On-call / Alerts",
    "What is firing, and which alerts should be fixed or deleted?",
    tags=["on-call"], time_from="now-24h",
)
dashboard.variable("severity", "label_values(ALERTS, severity)")

dashboard.row("Now")
for name, color in (("critical", RED), ("warning", ORANGE), ("info", "blue")):
    dashboard.stat(f"Firing: {name}", f'count(ALERTS{{alertstate="firing", severity="{name}"}}) or vector(0)',
                   thresholds=steps((1, color)), w=6, description=f"Alerts with severity {name} that fire right now.")
dashboard.stat("Heartbeat", 'count(ALERTS{alertname="Watchdog", alertstate="firing"}) or vector(0)',
               thresholds=steps((1, "green"), base=RED), w=6, sparkline=False,
               mappings=[{"type": "value", "options": {"0": {"text": "Missing"}, "1": {"text": "OK"}}}],
               description="The Watchdog alert must always fire. If it is missing, rules are not evaluated.")
dashboard.table("Firing alerts", [
    ("Count", f"count by (severity, alertname, cluster, namespace, service, instance) ({FIRING})", "none", None),
], by={"severity": "Severity", "alertname": "Alert", "cluster": "Cluster", "namespace": "Namespace", "service": "Service", "instance": "Instance"},
    sort="Severity", no_value="Nothing is firing", description="Everything that fires right now, except the Watchdog heartbeat.")

dashboard.row("Over the selected time range")
dashboard.timeseries("Firing alerts over time", Q(f"sum by (alertname) ({FIRING})", "{{alertname}}"), unit="none", stack=True, w=24,
                     description="Look for alerts that never resolve and for ones that flap.")
dashboard.bars("Longest firing", f"sort_desc(topk(15, sum by (alertname) (sum_over_time({FIRING}[$__range:1m])) / 60))",
               legend="{{alertname}}", unit="h", h=11,
               description="Total hours, added up over all instances. Alerts that fire for days are ignored: fix the cause, the threshold, or delete them.")
dashboard.bars("Most often triggered", 'sort_desc(topk(15, sum by (alertname) (changes(ALERTS_FOR_STATE{severity=~"$severity", alertname!="Watchdog"}[$__range]) + 1)))',
               legend="{{alertname}}", unit="none", h=11,
               description="How often the condition became true, including times it resolved before firing. High counts mean flapping.")
