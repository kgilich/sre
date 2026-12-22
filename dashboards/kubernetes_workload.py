"""Pods of a namespace: why is my workload slow, restarting or not starting?"""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, steps

POD = 'cluster=~"$cluster", namespace=~"$namespace", pod=~"$pod"'
KSM = f'job="kube-state-metrics", {POD}'
KUBELET = f'job="kubelet", {POD}'
CPU = f"namespace_pod_container:container_cpu_usage_seconds:rate5m{{{POD}}}"
MEMORY = f'container_memory_working_set_bytes{{{KUBELET}, container!=""}}'


def limit(kind, resource):
    return f'sum by (pod) (kube_pod_container_resource_{kind}{{{KSM}, resource="{resource}"}})'


dashboard = Dashboard("kubernetes-workload", "Kubernetes / Workload",
                      "Why is my workload slow, restarting or not starting?", tags=["kubernetes"])
dashboard.variable("cluster", 'label_values(kube_pod_info{job="kube-state-metrics"}, cluster)')
dashboard.variable("namespace", 'label_values(kube_pod_info{job="kube-state-metrics", cluster=~"$cluster"}, namespace)')
dashboard.variable("pod", 'label_values(kube_pod_info{job="kube-state-metrics", cluster=~"$cluster", namespace=~"$namespace"}, pod)')

dashboard.row("Health")
dashboard.timeline("Pod phase", f'max by (pod) (kube_pod_status_phase{{{KSM}, phase="Pending"}} * 1 + ignoring (phase) kube_pod_status_phase{{{KSM}, phase="Running"}} * 2 + ignoring (phase) kube_pod_status_phase{{{KSM}, phase="Failed"}} * 3)',
                   legend="{{pod}}", w=12, states={"1": ("Pending", YELLOW), "2": ("Running", "green"), "3": ("Failed", RED), "0": ("Finished or unknown", "gray")},
                   description="Lifecycle of each pod. A pod can be Running and still crash loop, so check restarts too.")
dashboard.timeseries("Restarts", Q(f"sum by (pod, container) (increase(kube_pod_container_status_restarts_total{{{KSM}}}[10m]))", "{{pod}} {{container}}"),
                     unit="none", w=12, description="Restarts within 10 minutes.")
dashboard.table("Pods", [
    ("Restarts 24h", f"sum by (pod) (increase(kube_pod_container_status_restarts_total{{{KSM}}}[24h]))", "none", steps((1, YELLOW), (5, RED))),
    ("CPU of request", f"sum by (pod) ({CPU}) / {limit('requests', 'cpu')}", "percentunit", None),
    ("CPU throttled", f'sum by (pod) (rate(container_cpu_cfs_throttled_periods_total{{{KUBELET}, container!=""}}[$__rate_interval])) / sum by (pod) (rate(container_cpu_cfs_periods_total{{{KUBELET}, container!=""}}[$__rate_interval]))', "percentunit", steps((0.1, YELLOW), (0.25, RED))),
    ("Memory of limit", f"sum by (pod) ({MEMORY}) / {limit('limits', 'memory')}", "percentunit", steps((0.8, YELLOW), (0.9, RED))),
], by={"pod": "Pod"}, sort="Restarts 24h",
    description="Memory close to its limit ends in an OOM kill. CPU at its limit is throttled, which shows as latency.")

dashboard.row("Resources")
dashboard.timeseries("CPU", Q(f"sum by (pod) ({CPU})", "{{pod}}"), description="CPU cores used by each pod.")
dashboard.timeseries("CPU throttling", Q(
    f'sum by (pod) (rate(container_cpu_cfs_throttled_periods_total{{{KUBELET}, container!=""}}[$__rate_interval])) / sum by (pod) (rate(container_cpu_cfs_periods_total{{{KUBELET}, container!=""}}[$__rate_interval]))', "{{pod}}"),
    unit="percentunit", description="Share of scheduling periods in which the pod hit its CPU limit.")
dashboard.timeseries("Memory", Q(f"sum by (pod) ({MEMORY})", "{{pod}}"), unit="bytes",
                     description="Working set, the value the kubelet compares with the limit. Steady growth suggests a leak.")
dashboard.timeseries("Network", [
    Q(f"sum by (pod) (rate(container_network_receive_bytes_total{{{KUBELET}}}[$__rate_interval])) * 8", "{{pod}} in"),
    Q(f"sum by (pod) (rate(container_network_transmit_bytes_total{{{KUBELET}}}[$__rate_interval])) * 8", "{{pod}} out"),
], unit="bps", description="Traffic per pod.")
