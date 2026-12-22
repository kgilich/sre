"""Simulated exporters, so that every dashboard and alert has data to show.

Serves /metrics/<job>. Some components are broken on purpose:

    host web-2            swaps and is slow             kafka group billing    has stopped
    host db-1             disk is filling up            postgres slot old_cdc  is abandoned
    pod  mailer-...       crash loops                   pod  worker-...        is CPU throttled
    certificate of legacy.example.com expires in 10 days

Standard library only.
"""

import math
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", 9100))
START = time.time()
CLUSTER = "demo"
GIB = 1024**3


def wave(base, swing=0.2, period=900, phase=0.0):
    """A gauge that moves slowly around its base value."""
    return base * (1 + swing * math.sin(2 * math.pi * time.time() / period + phase))


def counter(rate, swing=0.3, period=900, phase=0.0):
    """A counter whose rate follows wave(rate). Starts at zero with the process."""
    k = 2 * math.pi / period
    t = time.time()
    return rate * ((t - START) - swing / k * (math.cos(k * t + phase) - math.cos(k * START + phase)))


class Page:
    def __init__(self):
        self.lines = []

    def add(self, metric, value, /, **labels):
        text = ",".join(f'{k}="{v}"' for k, v in {"cluster": CLUSTER, **labels}.items())
        self.lines.append(f"{metric}{{{text}}} {float(value)!r}")


def node(p):
    #        name     cores mem  cpu   mem   stall  disk
    hosts = [("web-1", 4, 16, 0.35, 0.55, 0.00, 0.40), ("web-2", 4, 16, 0.80, 0.96, 0.18, 0.45), ("db-1", 8, 64, 0.50, 0.70, 0.01, 0.80)]
    for i, (name, cores, memory, cpu, used, stall, disk) in enumerate(hosts):
        def add(metric, value, /, **labels):
            p.add(metric, value, instance=name, **labels)

        for core in range(cores):
            for mode, share in (("user", 0.7), ("system", 0.2), ("iowait", 0.07), ("softirq", 0.03)):
                add("node_cpu_seconds_total", counter(cpu * share, phase=i), cpu=core, mode=mode)
            busy = counter(cpu, phase=i)
            add("node_cpu_seconds_total", time.time() - START - busy, cpu=core, mode="idle")
        add("node_pressure_cpu_waiting_seconds_total", counter(cpu**3, phase=i))
        add("node_pressure_memory_waiting_seconds_total", counter(stall * 1.5, phase=i))
        add("node_pressure_memory_stalled_seconds_total", counter(stall, swing=0.1, phase=i))
        add("node_pressure_io_stalled_seconds_total", counter(0.02 + stall / 2, phase=i))
        add("node_memory_MemTotal_bytes", memory * GIB)
        add("node_memory_MemAvailable_bytes", memory * GIB * (1 - wave(used, 0.01, phase=i)))
        add("node_vmstat_oom_kill", 1 + (time.time() - START) // 1800 if name == "web-2" else 0)
        shrink = (time.time() - START) / 3600 * 0.01 if name == "db-1" else 0
        fs = dict(device="/dev/sda1", mountpoint="/", fstype="ext4")
        add("node_filesystem_size_bytes", 200 * GIB, **fs)
        add("node_filesystem_avail_bytes", 200 * GIB * max(0, 1 - disk - shrink), **fs)
        add("node_filesystem_files", 13e6, **fs)
        add("node_filesystem_files_free", 12e6, **fs)
        add("node_filesystem_readonly", 0, **fs)
        for metric, rate in (("read_bytes", 5e6), ("written_bytes", 12e6), ("reads_completed", 300), ("writes_completed", 700),
                             ("read_time_seconds", 0.3), ("write_time_seconds", 1.1)):
            add(f"node_disk_{metric}_total", counter(rate, phase=i), device="sda")
        for direction, rate in (("receive", 4e6), ("transmit", 9e6)):
            add(f"node_network_{direction}_bytes_total", counter(rate, phase=i), device="eth0")
            add(f"node_network_{direction}_packets_total", counter(rate / 900, phase=i), device="eth0")
            add(f"node_network_{direction}_errs_total", 0, device="eth0")
            add(f"node_network_{direction}_drop_total", counter(0.05, phase=i), device="eth0")
        add("node_timex_offset_seconds", wave(0.0004, phase=i))
        add("node_timex_sync_status", 1)
        add("node_timex_maxerror_seconds", 0.02)
        add("node_nf_conntrack_entries", wave(20000, phase=i))
        add("node_nf_conntrack_entries_limit", 262144)
        add("node_systemd_unit_state", 0, name="backup.service", state="failed")
        add("node_boot_time_seconds", START - 86400 * (i * 20 + 3))


#        namespace, pod,                  cpu used, request, limit, memory, request, limit (GiB), throttled
PODS = [("shop", "frontend-6c9f7-abcde", 0.30, 0.5, 1.0, 0.4, 0.5, 1.0, 0.02), ("shop", "frontend-6c9f7-fghij", 0.25, 0.5, 1.0, 0.4, 0.5, 1.0, 0.01),
        ("shop", "worker-7d8b5-klmno", 0.48, 0.2, 0.5, 0.9, 0.8, 1.0, 0.45), ("shop", "mailer-5f6d8-pqrst", 0.01, 0.1, 0.2, 0.1, 0.2, 0.3, 0.0),
        ("data", "analytics-0", 1.60, 2.0, 4.0, 6.0, 8.0, 8.0, 0.05), ("monitoring", "agent-x1y2z", 0.10, 0.1, 0.5, 0.2, 0.3, 0.5, 0.0)]


def kube_state_metrics(p):
    for i in range(3):
        name = f"node-{i + 1}"
        p.add("kube_node_info", 1, node=name)
        p.add("kube_node_spec_unschedulable", 0, node=name)
        p.add("kube_node_status_allocatable", 4, node=name, resource="cpu", unit="core")
        p.add("kube_node_status_allocatable", 16 * GIB, node=name, resource="memory", unit="byte")
        p.add("kube_node_status_condition", 1, node=name, condition="Ready", status="true")
        for condition in ("MemoryPressure", "DiskPressure", "PIDPressure"):
            p.add("kube_node_status_condition", 0, node=name, condition=condition, status="true")
    for i, (namespace, pod, _, request, limit, _, mrequest, mlimit, _) in enumerate(PODS):
        ids = dict(namespace=namespace, pod=pod)
        broken = pod.startswith("mailer")
        p.add("kube_pod_info", 1, node=f"node-{i % 3 + 1}", **ids)
        for phase in ("Pending", "Running", "Succeeded", "Failed", "Unknown"):
            p.add("kube_pod_status_phase", phase == "Running", phase=phase, **ids)
        for kind, cpu, memory in (("requests", request, mrequest), ("limits", limit, mlimit)):
            p.add(f"kube_pod_container_resource_{kind}", cpu, container="app", resource="cpu", unit="core", **ids)
            p.add(f"kube_pod_container_resource_{kind}", memory * GIB, container="app", resource="memory", unit="byte", **ids)
        p.add("kube_pod_container_status_restarts_total", (time.time() - START) // 300 if broken else 0, container="app", **ids)
        if broken:
            p.add("kube_pod_container_status_waiting_reason", 1, container="app", reason="CrashLoopBackOff", **ids)
            p.add("kube_pod_container_status_last_terminated_reason", 1, container="app", reason="OOMKilled", **ids)
    for name, wanted, available in (("frontend", 2, 2), ("worker", 1, 1), ("mailer", 1, 0)):
        ids = dict(namespace="shop", deployment=name)
        p.add("kube_deployment_spec_replicas", wanted, **ids)
        p.add("kube_deployment_status_replicas_available", available, **ids)
        p.add("kube_deployment_status_replicas_updated", wanted, **ids)
        p.add("kube_deployment_status_condition", 0, condition="Progressing", status="false", **ids)
    ids = dict(namespace="data", statefulset="analytics")
    for metric in ("replicas", "status_replicas_ready", "status_replicas_updated"):
        p.add(f"kube_statefulset_{metric}", 1, **ids)
    for metric in ("desired_number_scheduled", "number_available", "updated_number_scheduled"):
        p.add(f"kube_daemonset_status_{metric}", 3, namespace="monitoring", daemonset="agent")
    p.add("kube_job_failed", 0, namespace="shop", job_name="migrate", condition="true")
    p.add("kube_cronjob_next_schedule_time", time.time() + 600, namespace="data", cronjob="report")
    p.add("kube_cronjob_spec_suspend", 0, namespace="data", cronjob="report")
    for metric, value in (("status_current", 2), ("spec_max", 10), ("spec_min", 2)):
        p.add(f"kube_horizontalpodautoscaler_{metric}_replicas", value, namespace="shop", horizontalpodautoscaler="frontend")
    for kind, value in (("used", 6), ("hard", 20)):
        p.add("kube_resourcequota", value, namespace="shop", resourcequota="default", resource="pods", type=kind)


def kubelet(p):
    for i, (namespace, pod, cpu, _, _, memory, _, _, throttled) in enumerate(PODS):
        ids = dict(namespace=namespace, pod=pod)
        p.add("container_cpu_usage_seconds_total", counter(cpu, phase=i), container="app", **ids)
        p.add("container_memory_working_set_bytes", wave(memory * GIB, 0.05, phase=i), container="app", **ids)
        p.add("container_cpu_cfs_periods_total", counter(10, 0), container="app", **ids)
        p.add("container_cpu_cfs_throttled_periods_total", counter(10 * throttled, 0.1, phase=i), container="app", **ids)
        p.add("container_network_receive_bytes_total", counter(2e5, phase=i), interface="eth0", **ids)
        p.add("container_network_transmit_bytes_total", counter(5e5, phase=i), interface="eth0", **ids)
    ids = dict(namespace="data", persistentvolumeclaim="data-analytics-0")
    p.add("kubelet_volume_stats_capacity_bytes", 100 * GIB, **ids)
    p.add("kubelet_volume_stats_available_bytes", 42 * GIB, **ids)


def apiserver(p):
    p.add("apiserver_request_total", counter(80), code="200", verb="GET")
    p.add("apiserver_request_total", counter(0.05), code="500", verb="LIST")


def postgres(p):
    for i, name in enumerate(("pg-primary", "pg-replica")):
        def add(metric, value, /, **labels):
            p.add(metric, value, instance=name, **labels)

        add("pg_up", 1)
        add("pg_settings_max_connections", 200)
        add("pg_replication_is_replica", i)
        add("pg_replication_lag_seconds", wave(2, 0.8) if i else 0)
        for state, count, event in (("active", 12, "IO"), ("active", 2, "Lock"), ("idle", 60, "Client"), ("idle in transaction", 4, "Client")):
            add("pg_stat_activity_count", round(wave(count, 0.4, phase=i)), datname="shop", state=state, wait_event_type=event)
        add("pg_stat_activity_max_tx_duration", wave(40, 0.9), datname="shop", state="active")
        for metric, rate in (("xact_commit", 400), ("xact_rollback", 3), ("blks_hit", 90000), ("blks_read", 700), ("tup_returned", 60000), ("tup_fetched", 9000),
                             ("tup_inserted", 80), ("tup_updated", 120), ("tup_deleted", 10), ("temp_bytes", 2e5), ("deadlocks", 0.0005)):
            add(f"pg_stat_database_{metric}", counter(rate, phase=i), datname="shop")
        add("pg_database_size_bytes", 48 * GIB + counter(2000), datname="shop")
        add("pg_database_wraparound_age_datfrozenxid", 9e7 + counter(400), datname="shop")
        for table, dead in (("orders", 120000), ("sessions", 900000)):
            add("pg_stat_user_tables_n_dead_tup", wave(dead, phase=i), datname="shop", schemaname="public", relname=table)
    p.add("pg_replication_slots_pg_wal_lsn_diff", wave(3e6), instance="pg-primary", slot_name="replica_1", slot_type="physical")
    p.add("pg_replication_slots_pg_wal_lsn_diff", 14 * GIB + counter(1e5), instance="pg-primary", slot_name="old_cdc", slot_type="logical")


def redis(p):
    for i, name in enumerate(("redis-0", "redis-1")):
        def add(metric, value, /, **labels):
            p.add(metric, value, instance=name, **labels)

        add("redis_up", 1)
        add("redis_memory_used_bytes", wave(1.4 * GIB, 0.05, phase=i))
        add("redis_memory_used_rss_bytes", wave(1.7 * GIB, 0.05, phase=i))
        add("redis_memory_max_bytes", 2 * GIB)
        add("redis_connected_clients", round(wave(85, phase=i)))
        add("redis_config_maxclients", 10000)
        add("redis_max_clients", 10000)
        add("redis_rdb_last_bgsave_status", 1)
        for metric, rate in (("commands_processed", 2600), ("keyspace_hits", 1500), ("keyspace_misses", 90), ("evicted_keys", 0), ("expired_keys", 25), ("rejected_connections", 0)):
            add(f"redis_{metric}_total", counter(rate, phase=i))
        for command, rate, seconds in (("get", 1600, 2e-6), ("set", 700, 4e-6), ("hgetall", 280, 3e-5), ("zrange", 20, 4e-4)):
            add("redis_commands_total", counter(rate, phase=i), cmd=command)
            add("redis_commands_duration_seconds_total", counter(rate * seconds, phase=i), cmd=command)
    p.add("redis_master_link_up", 1, instance="redis-1")
    p.add("redis_connected_slave_lag_seconds", 1, instance="redis-0", slave_ip="10.0.0.12", slave_port="6379", slave_state="online")


def kafka(p):
    p.add("kafka_brokers", 3)
    elapsed = time.time() - START
    for topic, partitions, rate in (("orders", 3, 40), ("events", 6, 300)):
        p.add("kafka_topic_partitions", partitions, topic=topic)
        for n in range(partitions):
            ids = dict(topic=topic, partition=n)
            head = 1e6 + counter(rate / partitions, phase=n)
            p.add("kafka_topic_partition_leader", n % 3 + 1, **ids)
            p.add("kafka_topic_partition_under_replicated_partition", 0, **ids)
            p.add("kafka_topic_partition_current_offset", int(head), **ids)
            groups = [("warehouse", int(head - max(5, 3000 - elapsed)))]
            if topic == "orders":
                groups.append(("billing", 999000))
            for group, offset in groups:
                p.add("kafka_consumergroup_current_offset", offset, consumergroup=group, **ids)
                p.add("kafka_consumergroup_lag", int(head) - offset, consumergroup=group, **ids)
    p.add("kafka_consumergroup_members", 3, consumergroup="warehouse")
    p.add("kafka_consumergroup_members", 0, consumergroup="billing")


def nginx(p):
    for i, name in enumerate(("nginx-1", "nginx-2")):
        p.add("nginx_up", 1, instance=name)
        p.add("nginx_http_requests_total", counter(140, phase=i), instance=name)
        p.add("nginx_connections_accepted", int(counter(12, phase=i)), instance=name)
        p.add("nginx_connections_handled", int(counter(12, phase=i)), instance=name)
        for state, count in (("active", 210), ("reading", 2), ("writing", 18), ("waiting", 190)):
            p.add(f"nginx_connections_{state}", round(wave(count, phase=i)), instance=name)


def blackbox(p):
    for target, days in (("https://shop.example.com", 60), ("https://legacy.example.com", 10)):
        p.add("probe_success", 1, instance=target)
        p.add("probe_ssl_earliest_cert_expiry", START + days * 86400, instance=target)


PAGES = {f.__name__.replace("_", "-"): f for f in (node, kube_state_metrics, kubelet, apiserver, postgres, redis, kafka, nginx, blackbox)}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        job = self.path.removeprefix("/metrics/")
        page = Page()
        if job in PAGES:
            PAGES[job](page)
        self.send_response(200 if job in PAGES else 404)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.end_headers()
        self.wfile.write(("\n".join(page.lines or [f"# try /metrics/<job>: {', '.join(PAGES)}"]) + "\n").encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"simulator is listening on :{PORT}")
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
