"""Redis and Valkey via redis_exporter."""

from sretools.grafana import RED, YELLOW, Dashboard, Q, steps

SEL = 'job="redis", cluster=~"$cluster", instance=~"$instance"'
R = "[$__rate_interval]"

dashboard = Dashboard("redis", "Redis", "Is Redis up, fast and within its memory limit?", tags=["database"])
dashboard.variable("cluster", 'label_values(redis_up{job="redis"}, cluster)')
dashboard.variable("instance", 'label_values(redis_up{job="redis", cluster=~"$cluster"}, instance)')

dashboard.row("Overview")
dashboard.stat("Instances up", f"sum(redis_up{{{SEL}}}) / count(redis_up{{{SEL}}})", unit="percentunit", thresholds=steps((1, "green"), base=RED), description="Share of the selected instances that respond.")
dashboard.stat("Commands/s", f"sum(rate(redis_commands_processed_total{{{SEL}}}{R}))", unit="ops", description="All commands.")
dashboard.stat("Hit ratio", f"sum(rate(redis_keyspace_hits_total{{{SEL}}}{R})) / (sum(rate(redis_keyspace_hits_total{{{SEL}}}{R}) + rate(redis_keyspace_misses_total{{{SEL}}}{R})) > 0)",
               unit="percentunit", decimals=1, description="Relevant for caches. A drop moves load to the database behind it.")
dashboard.stat("Memory used", f"max(redis_memory_used_bytes{{{SEL}}} / (redis_memory_max_bytes{{{SEL}}} > 0))", unit="percentunit", thresholds=steps((0.8, YELLOW), (0.9, RED)),
               no_value="No limit", description="The fullest instance, as a share of maxmemory.")
dashboard.stat("Evictions/s", f"sum(rate(redis_evicted_keys_total{{{SEL}}}{R}))", unit="ops", description="Normal for a cache, data loss for a data store.")
dashboard.stat("Clients", f"sum(redis_connected_clients{{{SEL}}})", unit="none", description="Connected clients, without replicas.")

dashboard.row("Load")
dashboard.timeseries("Commands", Q(f"topk(10, sum by (cmd) (rate(redis_commands_total{{{SEL}}}{R})))", "{{cmd}}"), unit="ops", stack=True, description="The ten most frequent commands.")
dashboard.timeseries("Time per command", Q(f"topk(10, sum by (cmd) (rate(redis_commands_duration_seconds_total{{{SEL}}}{R})) / (sum by (cmd) (rate(redis_commands_total{{{SEL}}}{R})) > 0))", "{{cmd}}"),
                     unit="s", description="Redis runs commands one at a time, so a slow one (KEYS, large ranges) blocks all others.")

dashboard.row("Memory and connections")
dashboard.timeseries("Memory", [
    Q(f"sum(redis_memory_used_bytes{{{SEL}}})", "used"), Q(f"sum(redis_memory_used_rss_bytes{{{SEL}}})", "resident"), Q(f"sum(redis_memory_max_bytes{{{SEL}}} > 0)", "limit"),
], unit="bytes", colors={"limit": RED}, dashed=["limit"], description="Resident far above used means fragmentation.")
dashboard.timeseries("Evicted and expired keys", [
    Q(f"sum(rate(redis_evicted_keys_total{{{SEL}}}{R}))", "evicted"), Q(f"sum(rate(redis_expired_keys_total{{{SEL}}}{R}))", "expired"),
], unit="ops", colors={"evicted": RED, "expired": "blue"}, description="Expired keys reached their TTL. Evicted ones were removed to free memory.")
dashboard.timeseries("Clients", [
    Q(f"redis_connected_clients{{{SEL}}}", "{{instance}}"), Q(f"max(redis_config_maxclients{{{SEL}}} or redis_max_clients{{{SEL}}})", "limit"),
], unit="none", colors={"limit": RED}, dashed=["limit"], description="Steady growth suggests a connection leak.")
dashboard.timeseries("Replication lag", Q(f"redis_connected_slave_lag_seconds{{{SEL}}}", "{{instance}} to {{slave_ip}}"), unit="s", description="Seen from the primary. Empty without replicas.")
