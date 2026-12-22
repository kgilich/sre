"""PostgreSQL via postgres_exporter."""

from sretools.grafana import RED, YELLOW, Dashboard, Q, steps

INSTANCE = 'job="postgres", cluster=~"$cluster", instance=~"$instance"'
DB = f'{INSTANCE}, datname=~"$datname", datname!=""'
R = "[$__rate_interval]"
CONNECTIONS = f"sum by (instance) (pg_stat_activity_count{{{INSTANCE}}})"
LIMIT = f"max by (instance) (pg_settings_max_connections{{{INSTANCE}}})"

dashboard = Dashboard("postgres", "PostgreSQL", "Is the database up, and what limits it?", tags=["database"])
dashboard.variable("cluster", 'label_values(pg_up{job="postgres"}, cluster)')
dashboard.variable("instance", 'label_values(pg_up{job="postgres", cluster=~"$cluster"}, instance)')
dashboard.variable("datname", 'label_values(pg_database_size_bytes{job="postgres", instance=~"$instance"}, datname)', label="Database")

dashboard.row("Overview")
dashboard.stat("Instances up", f"sum(pg_up{{{INSTANCE}}}) / count(pg_up{{{INSTANCE}}})", unit="percentunit", thresholds=steps((1, "green"), base=RED),
               description="Share of the selected instances that accept connections.")
dashboard.stat("Connections used", f"max({CONNECTIONS} / {LIMIT})", unit="percentunit", thresholds=steps((0.7, YELLOW), (0.85, RED)),
               description="The fullest instance, as a share of max_connections.")
dashboard.stat("Transactions/s", f"sum(rate(pg_stat_database_xact_commit{{{DB}}}{R}) + rate(pg_stat_database_xact_rollback{{{DB}}}{R}))", unit="ops",
               description="Commits plus rollbacks.")
dashboard.stat("Cache hit ratio", f"sum(rate(pg_stat_database_blks_hit{{{DB}}}{R})) / sum(rate(pg_stat_database_blks_hit{{{DB}}}{R}) + rate(pg_stat_database_blks_read{{{DB}}}{R}))",
               unit="percentunit", decimals=1, description="Reads served from shared buffers. A sudden drop often means a new sequential scan.")
dashboard.stat("Replication lag", f"max(pg_replication_lag_seconds{{{INSTANCE}}})", unit="s", thresholds=steps((10, YELLOW), (60, RED)), description="The replica furthest behind.")
dashboard.stat("Longest transaction", f'max(pg_stat_activity_max_tx_duration{{{DB}, state=~"active|idle in transaction.*"}})', unit="s", thresholds=steps((300, YELLOW), (3600, RED)),
               description="Long transactions hold locks and block vacuum.")

dashboard.row("Load")
dashboard.timeseries("Connections by state", [
    Q(f"sum by (state) (pg_stat_activity_count{{{INSTANCE}, state!=\"\"}})", "{{state}}"), Q(f"sum ({LIMIT})", "limit"),
], unit="none", stack=True, colors={"limit": RED}, dashed=["limit"],
    description="Many idle connections call for a pooler. Many idle in transaction are an application bug.")
dashboard.timeseries("Transactions", [
    Q(f"sum(rate(pg_stat_database_xact_commit{{{DB}}}{R}))", "commit"), Q(f"sum(rate(pg_stat_database_xact_rollback{{{DB}}}{R}))", "rollback"),
], unit="ops", colors={"commit": "green", "rollback": RED}, description="A rising share of rollbacks means errors in the application.")
dashboard.timeseries("Rows", [
    Q(f"sum(rate(pg_stat_database_tup_{kind}{{{DB}}}{R}))", kind) for kind in ("returned", "fetched", "inserted", "updated", "deleted")
], unit="ops", description="Returned far above fetched means large scans: look for a missing index.")
dashboard.timeseries("Contention", [
    Q(f"sum by (datname) (increase(pg_stat_database_deadlocks{{{DB}}}[10m]))", "{{datname}} deadlocks"),
    Q(f'sum by (datname) (pg_stat_activity_count{{{DB}, wait_event_type="Lock"}})', "{{datname}} waiting for locks"),
], unit="none", description="Sessions blocked by others right now, and deadlocks in 10 minutes.")

dashboard.row("Storage and maintenance")
dashboard.timeseries("Database size", Q(f"pg_database_size_bytes{{{DB}}}", "{{instance}} {{datname}}"), unit="bytes", w=8, description="On-disk size with indexes and bloat.")
dashboard.timeseries("Temporary files", Q(f"sum by (datname) (rate(pg_stat_database_temp_bytes{{{DB}}}{R}))", "{{datname}}"), unit="Bps", w=8,
                     description="Sorts and hashes that did not fit in work_mem.")
dashboard.timeseries("WAL kept by slots", Q(f"pg_replication_slots_pg_wal_lsn_diff{{{INSTANCE}}}", "{{instance}} {{slot_name}}"), unit="bytes", w=8,
                     description="Steady growth means an abandoned slot. It will fill the disk.")
dashboard.timeseries("Dead rows", Q(f"topk(10, pg_stat_user_tables_n_dead_tup{{{DB}}})", "{{datname}} {{relname}}"), unit="short",
                     description="Tables that wait for vacuum. Only databases the exporter connects to.")
dashboard.timeseries("Transaction ID age", Q(f"pg_database_wraparound_age_datfrozenxid{{{DB}}}", "{{instance}} {{datname}}"), unit="short",
                     thresholds=[{"color": "transparent", "value": None}, {"color": RED, "value": 1e9}],
                     description="Should drop back regularly near 200 million. Needs --collector.database_wraparound.")
