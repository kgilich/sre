"""SLOs and error budgets. Reads the recording rules generated from slo/*.yaml."""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, steps

SEL = 'service=~"$service", slo=~"$slo"'
# Burn rate 1 spends exactly the whole budget over the SLO window.
BUDGET = f"(1 - slo:objective:ratio{{{SEL}}})"
REMAINING = steps((0, ORANGE), (0.25, YELLOW), (0.5, "green"), base=RED)


def burn(window):
    return f"slo:error_ratio:rate{window}{{{SEL}}} / {BUDGET}"


dashboard = Dashboard(
    "slo", "SLO / Error budgets",
    "Are we keeping our promises, and can we afford risk right now?",
    tags=["slo"], time_from="now-7d", refresh="5m",
)
dashboard.variable("service", "label_values(slo:objective:ratio, service)")
dashboard.variable("slo", 'label_values(slo:objective:ratio{service=~"$service"}, slo)', label="SLO")

dashboard.row("All SLOs")
dashboard.table("Status", [
    ("Objective", f"slo:objective:ratio{{{SEL}}}", "percentunit", None),
    ("Achieved", f"1 - slo:error_ratio:window{{{SEL}}}", "percentunit", None),
    ("Budget left", f"slo:error_budget_remaining:ratio{{{SEL}}}", "percentunit", REMAINING),
    ("Burn rate 1h", burn("1h"), "none", steps((1, YELLOW), (14.4, RED))),
    ("Burn rate 1d", burn("1d"), "none", steps((1, YELLOW), (3, RED))),
], by={"service": "Service", "slo": "SLO"},
    description="Achieved and budget left cover the whole SLO window. Burn rate 1 spends exactly the full budget in one window.")

dashboard.row("Error budget")
dashboard.timeseries("Budget left", Q(f"slo:error_budget_remaining:ratio{{{SEL}}}", "{{service}} {{slo}}"),
                     unit="percentunit", minimum=None, maximum=1, thresholds=[{"color": RED, "value": None}, {"color": "transparent", "value": 0}],
                     description="Below zero the SLO is violated. Agree in advance what happens then, see docs/slo.md.")
dashboard.timeseries("Burn rate", [
    Q(burn("1h"), "{{service}} {{slo}} 1h"), Q(burn("6h"), "{{service}} {{slo}} 6h"),
], unit="none", description="With a 30-day window, 14.4 over 1h or 6 over 6h pages someone.")
dashboard.timeseries("Bad events", Q(f"slo:errors:rate5m{{{SEL}}}", "{{service}} {{slo}}"), unit="reqps",
                     description="Requests per second that count against the budget.")
dashboard.timeseries("All events", Q(f"slo:requests:rate5m{{{SEL}}}", "{{service}} {{slo}}"), unit="reqps",
                     description="With little traffic single failures move the ratio a lot. Consider min_request_rate.")
