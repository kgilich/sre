"""Kubernetes cluster: health, capacity, and who uses it."""

from sretools.grafana import ORANGE, RED, YELLOW, Dashboard, Q, link, steps

KSM = 'job="kube-state-metrics", cluster=~"$cluster"'
CPU = 'namespace_pod_container:container_cpu_usage_seconds:rate5m{cluster=~"$cluster"}'
MEMORY = 'container_memory_working_set_bytes{job="kubelet", cluster=~"$cluster", container!=""}'
BAD = steps((1, ORANGE))


def requests(resource, by=""):
    return f'sum{by} (kube_pod_container_resource_requests{{{KSM}, resource="{resource}"}})'


def allocatable(resource):
    return f'sum (kube_node_status_allocatable{{{KSM}, resource="{resource}"}})'


dashboard = Dashboard("kubernetes-cluster", "Kubernetes / Cluster",
                      "Is the cluster healthy, does it have room, and who uses it?", tags=["kubernetes"])
dashboard.variable("cluster", 'label_values(kube_node_info{job="kube-state-metrics"}, cluster)')

dashboard.row("Health")
dashboard.stat("Nodes not ready", f'count(kube_node_status_condition{{{KSM}, condition="Ready", status="true"}} == 0) or vector(0)',
               thresholds=BAD, description="Nodes whose kubelet does not report Ready.")
dashboard.stat("Pods pending", f'sum(kube_pod_status_phase{{{KSM}, phase="Pending"}})', thresholds=BAD,
               description="A few are normal during rollouts. A lasting number means missing capacity.")
dashboard.stat("Containers waiting", f'count(kube_pod_container_status_waiting_reason{{{KSM}, reason!="ContainerCreating"}} == 1) or vector(0)',
               thresholds=BAD, description="Crash loops, image pull errors and configuration errors.")
dashboard.stat("API error ratio", '(sum(rate(apiserver_request_total{job="apiserver", cluster=~"$cluster", code=~"5.."}[$__rate_interval])) or vector(0)) / sum(rate(apiserver_request_total{job="apiserver", cluster=~"$cluster"}[$__rate_interval]))',
               unit="percentunit", decimals=2, thresholds=steps((0.01, YELLOW), (0.03, RED)), description="Share of API server requests answered with 5xx.")
dashboard.stat("CPU requested", f"{requests('cpu')} / {allocatable('cpu')}", unit="percentunit", thresholds=steps((0.8, YELLOW), (0.95, RED)),
               description="Requests, not usage, decide whether a new pod fits.")
dashboard.stat("Memory requested", f"{requests('memory')} / {allocatable('memory')}", unit="percentunit", thresholds=steps((0.8, YELLOW), (0.95, RED)),
               description="Requests, not usage, decide whether a new pod fits.")

dashboard.row("Capacity")
for name, resource, usage, unit in (("CPU", "cpu", f"sum ({CPU})", "short"), ("Memory", "memory", f"sum ({MEMORY})", "bytes")):
    dashboard.timeseries(f"{name}: used, requested, available", [
        Q(usage, "Used"), Q(requests(resource), "Requested"), Q(allocatable(resource), "Allocatable"),
    ], unit=unit, colors={"Used": "blue", "Requested": YELLOW, "Allocatable": RED}, dashed=["Allocatable"],
        description="A large gap between requested and used is capacity you pay for and do not use.")

dashboard.row("Namespaces")
dashboard.table("Usage by namespace", [
    ("Pods", f'sum by (namespace) (kube_pod_status_phase{{{KSM}, phase="Running"}})', "none", None),
    ("CPU used", f"sum by (namespace) ({CPU})", "short", None),
    ("CPU requested", requests("cpu", " by (namespace)"), "short", None),
    ("Memory used", f"sum by (namespace) ({MEMORY})", "bytes", None),
    ("Memory requested", requests("memory", " by (namespace)"), "bytes", None),
    ("Restarts 1h", f"sum by (namespace) (increase(kube_pod_container_status_restarts_total{{{KSM}}}[1h]))", "none", steps((1, YELLOW), (10, RED))),
], by={"namespace": "Namespace"}, sort="CPU used",
    links={"Namespace": link("kubernetes-workload", namespace='${__data.fields["Namespace"]}')},
    description="Click a namespace to see its pods.")
