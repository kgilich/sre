"""NGINX via nginx-prometheus-exporter (stub_status)."""

from sretools.grafana import RED, Dashboard, Q, steps

SEL = 'job="nginx", cluster=~"$cluster", instance=~"$instance"'
R = "[$__rate_interval]"
DROPPED = f"rate(nginx_connections_accepted{{{SEL}}}{R}) - rate(nginx_connections_handled{{{SEL}}}{R})"

dashboard = Dashboard("nginx", "NGINX", "Is NGINX up, and does it hit a connection limit? For errors and latency see Service / RED.", tags=["web"])
dashboard.variable("cluster", 'label_values(nginx_up{job="nginx"}, cluster)')
dashboard.variable("instance", 'label_values(nginx_up{job="nginx", cluster=~"$cluster"}, instance)')

dashboard.row("Overview")
dashboard.stat("Instances up", f"sum(nginx_up{{{SEL}}}) / count(nginx_up{{{SEL}}})", unit="percentunit", w=6, thresholds=steps((1, "green"), base=RED), description="Share of the selected instances that respond.")
dashboard.stat("Requests/s", f"sum(rate(nginx_http_requests_total{{{SEL}}}{R}))", unit="reqps", w=6, description="All requests.")
dashboard.stat("Active connections", f"sum(nginx_connections_active{{{SEL}}})", unit="none", w=6, description="Including idle keep-alive connections.")
dashboard.stat("Dropped connections/s", f"sum({DROPPED})", unit="cps", w=6, thresholds=steps((0.001, RED)), description="Accepted but not handled: a limit such as worker_connections is reached.")

dashboard.row("Details")
dashboard.timeseries("Requests", Q(f"rate(nginx_http_requests_total{{{SEL}}}{R})", "{{instance}}"), unit="reqps", description="Uneven lines mean uneven load balancing.")
dashboard.timeseries("Connections by state", [Q(f"sum(nginx_connections_{s}{{{SEL}}})", s) for s in ("reading", "writing", "waiting")], unit="none", stack=True,
                     description="Many in writing means slow upstreams or slow clients. Waiting is idle keep-alive.")
dashboard.timeseries("Requests per connection", Q(f"rate(nginx_http_requests_total{{{SEL}}}{R}) / (rate(nginx_connections_handled{{{SEL}}}{R}) > 0)", "{{instance}}"), unit="none",
                     description="Close to 1 means keep-alive does not work.")
dashboard.timeseries("Dropped connections", Q(DROPPED, "{{instance}}"), unit="cps", description="Should be zero.")
