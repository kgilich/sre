# Kubernetes

Dashboards: *Kubernetes / Cluster*, *Kubernetes / Workload*. A good first command for almost anything:

```shell
kubectl get events -n <namespace> --sort-by=.lastTimestamp | tail -30
```

## KubePodCrashLooping

**Impact:** Reduced capacity, or an outage if all replicas are affected.

**Check:** ```shell
kubectl describe pod -n <namespace> <pod>              # exit code and reason
kubectl logs -n <namespace> <pod> -c <container> --previous
```
Exit code 137 with reason OOMKilled means memory. Code 137 without it is often a failed liveness probe. Code 1 is an application error. Code 127 means the command was not found.

**Fix:** After a release: `kubectl rollout undo -n <namespace> deployment/<name>`. Otherwise repair the configuration, Secret or dependency named in the log. A liveness probe must not check dependencies, or one slow database restarts everything.

## KubeContainerCannotStart

**Impact:** The new version is not running. Old pods usually still serve.

**Check:** `kubectl describe pod -n <namespace> <pod>`, section *Events*. *ErrImagePull*: wrong tag, registry down, missing `imagePullSecrets` or a rate limit. *CreateContainerConfigError*: a ConfigMap, Secret or key does not exist.

**Fix:** Correct the image or create the missing object. If users are affected, roll back.

## KubePodPending

**Impact:** The workload has less capacity than requested.

**Check:** `kubectl describe pod -n <namespace> <pod>` shows the scheduler's reason: *Insufficient cpu/memory*, taints, affinity, or a volume bound to another zone.

**Fix:** Add nodes or check why the autoscaler did not. Lower exaggerated requests. Correct affinity or tolerations. For volumes, check the PVC and its StorageClass.

## KubeDeploymentUnavailable

**Impact:** The workload is completely down.

**Check:** `kubectl get pods -n <namespace>` and `kubectl rollout history -n <namespace> deployment/<name>`. Pods exist but are not ready: check readiness probes and logs. No pods at all: check quota and admission webhooks with `kubectl describe replicaset -n <namespace>`.

**Fix:** If a release came just before: `kubectl rollout undo -n <namespace> deployment/<name>`. Otherwise treat it as an incident. Afterwards add a PodDisruptionBudget and more than one replica.

## KubeDeploymentReplicasMismatch

**Impact:** Less capacity and redundancy.

**Check:** `kubectl get pods -n <namespace> -o wide` and find the pods that are not ready. Their own alert, for example crash looping or pending, usually names the reason.

**Fix:** Solve the reason for the individual pods.

## KubeDeploymentRolloutStuck

**Impact:** Old and new version run side by side. The new one does not become ready.

**Check:** `kubectl rollout status -n <namespace> deployment/<name>`, then describe and read the logs of a new pod.

**Fix:** Roll back unless the cause is obvious and quick to fix.

## KubeStatefulSetReplicasMismatch

**Impact:** For clustered data stores possibly lost redundancy. One more failure may cost quorum.

**Check:** `kubectl describe pod -n <namespace> <pod>`. Pods start in order, so look at the lowest one that is not ready. Check its volume: `kubectl get pvc -n <namespace>`.

**Fix:** Ask the data store about its health before you restart anything. Never delete a PVC to "fix" a pod, because that deletes the data. After a node failure the pod may need `kubectl delete pod --force`, but only once you are sure that the node is really off.

## KubeDaemonSetNotReady

**Impact:** Some nodes lack an agent, for example networking, storage or logging.

**Check:** `kubectl get pods -n <namespace> -o wide | grep <name>` to find the nodes. Are they healthy? Do taints keep the pod away?

**Fix:** Repair the node or add the toleration. Agents for networking or storage come first, because new pods on those nodes fail.

## KubeJobFailed

**Impact:** The work was not done: a backup, migration or report.

**Check:** `kubectl logs -n <namespace> job/<name>` and `kubectl describe job -n <namespace> <name>`.

**Fix:** Repair the cause and run it again: `kubectl create job -n <namespace> <new-name> --from=cronjob/<name>`. Make sure that running twice is safe. The alert ends when the failed Job is deleted. Set `ttlSecondsAfterFinished` to automate that.

## KubeCronJobNotScheduled

**Impact:** The periodic work does not run, and nothing fails visibly.

**Check:** `kubectl describe cronjob -n <namespace> <name>`. With `concurrencyPolicy: Forbid`, a hanging earlier Job blocks all later ones. Too many missed starts also stop scheduling.

**Fix:** Delete the hanging Job and set `activeDeadlineSeconds` and `startingDeadlineSeconds`.

## KubeHpaMaxedOut

**Impact:** No reserve for more load.

**Check:** Is the load real, or do retries or slow dependencies cause it? `kubectl describe hpa -n <namespace> <name>`. Look at latency on *Service / RED*.

**Fix:** Raise `maxReplicas` if the cluster and the dependencies can take it. Mind the database: every replica opens more connections.

## KubeContainerOOMKilled

**Impact:** Requests in progress were lost. It will probably happen again.

**Check:** *Memory* on the workload dashboard. A slow climb is a leak. A sudden jump is one large request or a limit that is too low.

**Fix:** Raise the limit to gain time, then fix the leak. Tell the runtime about the limit: `-XX:MaxRAMPercentage` for Java, `GOMEMLIMIT` for Go, `--max-old-space-size` for Node.js.

## KubeContainerCPUThrottled

**Impact:** Possibly higher latency. If latency is fine, there is nothing to do.

**Check:** Compare *CPU throttling* with p99 latency on *Service / RED*. Do they move together?

**Fix:** Raise the CPU limit, or remove it and keep the request, which many teams prefer. Match the number of threads to the limit.

## KubeQuotaNearLimit

**Impact:** Soon new pods will be rejected, including those of rollouts and autoscaling.

**Check:** `kubectl describe resourcequota -n <namespace>`.

**Fix:** Remove unused workloads, lower exaggerated requests, or raise the quota with the owner of the cluster.

## KubePersistentVolumeAlmostFull

**Impact:** The application is about to fail. Databases may stop in a way that needs manual repair.

**Check:** `kubectl exec -n <namespace> <pod> -- df -h`. What grew: data, WAL, logs?

**Fix:** If `allowVolumeExpansion` is true for the StorageClass, grow it:

```shell
kubectl patch pvc -n <namespace> <pvc> -p '{"spec":{"resources":{"requests":{"storage":"<size>"}}}}'
```
A volume cannot be shrunk again. Then repair retention.

## KubePersistentVolumeFillingUp

**Impact:** None yet. Full within 4 days.

**Check:** The same as [KubePersistentVolumeAlmostFull](#kubepersistentvolumealmostfull).

**Fix:** Plan the expansion or the cleanup for this week.

## KubeNodeNotReady

**Impact:** Pods of this node restart elsewhere, if there is room. Pods with local volumes stay down.

**Check:** `kubectl describe node <node>`, then on the node `systemctl status kubelet containerd` and `journalctl -u kubelet -n 200`. If several nodes fail together, suspect the network or the control plane.

**Fix:** Replace the node instead of repairing it, if your platform allows that. Otherwise restart kubelet or containerd. Before planned work: `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data`.

## KubeNodePressure

**Impact:** The node evicts pods or refuses new ones.

**Check:** `kubectl describe node <node>` and `kubectl top pods -A --sort-by=memory`. For DiskPressure look at images and container logs: `crictl images`, `du -sh /var/log/pods/*`.

**Fix:** Move the largest consumer. Set requests and limits for pods without them. For disks: `crictl rmi --prune` and log rotation.

## KubeApiErrorsHigh

**Impact:** No deployments, scaling or self-healing. Running pods keep serving, so avoid touching what works.

**Check:** `kubectl get --raw '/readyz?verbose'`. Which requests fail?

```promql
topk(5, sum by (resource, verb, code) (rate(apiserver_request_total{code=~"5.."}[5m])))
```
Check etcd latency and disk, and failing admission webhooks.

**Fix:** Remove or repair a broken webhook. Stop a client that floods the API. For etcd: fast disks and free space. On a managed control plane, open a ticket with the provider at once.
