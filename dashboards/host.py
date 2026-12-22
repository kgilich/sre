"""Linux hosts by the USE method: utilisation, saturation, errors."""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, link, steps

ALL = 'job="node", cluster=~"$cluster"'
ONE = f'{ALL}, instance=~"$instance"'
FS = 'fstype!~"tmpfs|ramfs|squashfs|overlay"'
NIC = 'device!~"lo|veth.*|cali.*|cilium.*|docker.*|br-.*"'
R = "[$__rate_interval]"
LEVELS = steps((0.8, YELLOW), (0.9, RED))
PSI = steps((0.1, YELLOW), (0.3, RED))

dashboard = Dashboard("host", "Host / USE", "Which host is in trouble, and which resource is the bottleneck?", tags=["host"])
dashboard.variable("cluster", 'label_values(node_boot_time_seconds{job="node"}, cluster)')
dashboard.variable("instance", 'label_values(node_boot_time_seconds{job="node", cluster=~"$cluster"}, instance)')

dashboard.row("Fleet")
dashboard.table("Hosts", [
    ("CPU used", f"instance:node_cpu_utilisation:ratio_rate5m{{{ALL}}}", "percentunit", LEVELS),
    ("CPU waiting", f"rate(node_pressure_cpu_waiting_seconds_total{{{ALL}}}{R})", "percentunit", PSI),
    ("Memory used", f"instance:node_memory_utilisation:ratio{{{ALL}}}", "percentunit", LEVELS),
    ("Memory stalled", f"rate(node_pressure_memory_stalled_seconds_total{{{ALL}}}{R})", "percentunit", PSI),
    ("I/O stalled", f"rate(node_pressure_io_stalled_seconds_total{{{ALL}}}{R})", "percentunit", PSI),
    ("Fullest disk", f"max by (cluster, job, instance) (1 - node_filesystem_avail_bytes{{{ALL}, {FS}}} / node_filesystem_size_bytes{{{ALL}, {FS}}})", "percentunit", LEVELS),
    ("Uptime", f"time() - node_boot_time_seconds{{{ALL}}}", "s", None),
], by={"instance": "Host"}, sort="CPU waiting", links={"Host": link("host", instance='${__data.fields["Host"]}')},
    description="Utilisation shows how busy a resource is. Waiting and stalled show whether work suffers from it. Click a host for details.")

dashboard.row("CPU")
dashboard.timeseries("CPU by mode", Q(
    f'sum by (mode) (rate(node_cpu_seconds_total{{{ONE}, mode!="idle"}}{R})) / scalar(count(node_cpu_seconds_total{{{ONE}, mode="idle"}}))', "{{mode}}"),
    unit="percentunit", stack=True, maximum=1,
    description="High iowait points to storage, high steal to an overcommitted hypervisor, high softirq to network load.")
dashboard.timeseries("CPU pressure", Q(f"rate(node_pressure_cpu_waiting_seconds_total{{{ONE}}}{R})", "{{instance}}"),
                     unit="percentunit", description="Share of time in which at least one task waited for a CPU. The best single sign of CPU shortage.")

dashboard.row("Memory")
dashboard.timeseries("Memory", [
    Q(f"sum(node_memory_MemTotal_bytes{{{ONE}}} - node_memory_MemAvailable_bytes{{{ONE}}})", "Used"),
    Q(f"sum(node_memory_MemTotal_bytes{{{ONE}}})", "Total"),
], unit="bytes", colors={"Total": RED}, dashed=["Total"],
    description="Used excludes page cache that the kernel can reclaim.")
dashboard.timeseries("Memory pressure", [
    Q(f"rate(node_pressure_memory_waiting_seconds_total{{{ONE}}}{R})", "{{instance}} some tasks"),
    Q(f"rate(node_pressure_memory_stalled_seconds_total{{{ONE}}}{R})", "{{instance}} all tasks"),
], unit="percentunit", description="Share of time spent waiting for memory. Any sustained value means thrashing.")

dashboard.row("Disk")
dashboard.timeseries("Filesystem usage", Q(
    f"1 - node_filesystem_avail_bytes{{{ONE}, {FS}}} / node_filesystem_size_bytes{{{ONE}, {FS}}}", "{{instance}} {{mountpoint}}"),
    unit="percentunit", maximum=1, thresholds=[{"color": "transparent", "value": None}, {"color": RED, "value": 0.97}], w=8,
    description="Root-reserved blocks count as used.")
dashboard.timeseries("Disk throughput", [
    Q(f"rate(node_disk_read_bytes_total{{{ONE}}}{R})", "{{instance}} {{device}} read"),
    Q(f"rate(node_disk_written_bytes_total{{{ONE}}}{R})", "{{instance}} {{device}} write"),
], unit="Bps", w=8, description="Compare with the limits of the disk or cloud volume.")
dashboard.timeseries("Disk latency", [
    Q(f"rate(node_disk_read_time_seconds_total{{{ONE}}}{R}) / (rate(node_disk_reads_completed_total{{{ONE}}}{R}) > 0)", "{{instance}} {{device}} read"),
    Q(f"rate(node_disk_write_time_seconds_total{{{ONE}}}{R}) / (rate(node_disk_writes_completed_total{{{ONE}}}{R}) > 0)", "{{instance}} {{device}} write"),
], unit="s", w=8, description="Average time per operation. SSDs should stay in the low milliseconds.")

dashboard.row("Network")
dashboard.timeseries("Network traffic", [
    Q(f"rate(node_network_receive_bytes_total{{{ONE}, {NIC}}}{R}) * 8", "{{instance}} {{device}} in"),
    Q(f"rate(node_network_transmit_bytes_total{{{ONE}, {NIC}}}{R}) * 8", "{{instance}} {{device}} out"),
], unit="bps", description="Virtual container interfaces are hidden.")
dashboard.timeseries("Network errors and drops", [
    Q(f"rate(node_network_receive_errs_total{{{ONE}, {NIC}}}{R}) + rate(node_network_transmit_errs_total{{{ONE}, {NIC}}}{R})", "{{instance}} {{device}} errors"),
    Q(f"rate(node_network_receive_drop_total{{{ONE}, {NIC}}}{R}) + rate(node_network_transmit_drop_total{{{ONE}, {NIC}}}{R})", "{{instance}} {{device}} drops"),
], unit="pps", description="Should be zero. Errors suggest hardware, drops suggest full buffers.")
