# Linux hosts

Dashboard: *Host / USE*. All commands run on the affected host.

## HostFilesystemFillingUp

**Impact:** None yet. The filesystem will be full within a day.

**Check:** ```shell
df -h <mountpoint>
sudo du -xh --max-depth=2 <mountpoint> | sort -h | tail -20
sudo lsof +L1    # deleted files that are still open keep their space
```

**Fix:** Usual suspects are logs without rotation, old releases, container images (`docker system df`, `crictl images`), core dumps and database WAL. Remove what is safe, then fix retention, or grow the disk. Do not delete database files by hand.

## HostFilesystemAlmostFull

**Impact:** Writes fail or will fail within hours. Databases stop, services crash, logs are lost.

**Check:** The same commands as for [HostFilesystemFillingUp](#hostfilesystemfillingup).

**Fix:** Free space quickly:

```shell
sudo journalctl --vacuum-size=500M
sudo truncate -s 0 <large log file>   # do not rm it: an open file keeps its space
```
Grow the volume if you can, which is often the fastest safe option. Then find what filled it.

## HostInodesRunningOut

**Impact:** At zero no file can be created, although `df -h` shows free space.

**Check:** ```shell
df -i <mountpoint>
sudo du --inodes -x --max-depth=3 <mountpoint> | sort -n | tail -20
```

**Fix:** Delete the many small files, typically sessions, mail queues or caches, and add a cleanup job. On ext4 the number of inodes is fixed when the filesystem is created. XFS allocates them as needed.

## HostFilesystemReadOnly

**Impact:** Every write fails. Services may look alive and lose data.

**Check:** `dmesg -T | grep -iE 'error|ext4|xfs|nvme|sd[a-z]'` and `sudo smartctl -a /dev/<disk>`. For cloud volumes, check the provider's status.

**Fix:** Move the workload away first. Do not remount read-write before you know the cause. Replace a failing disk. If the disk is healthy, unmount it, run `fsck` and mount it again. The alert resolves by itself 24 hours later at the latest.

## HostDiskStalled

**Impact:** Everything that touches the disk is slow, often the whole host.

**Check:** `iostat -xz 5` shows which device and `sudo iotop -oPa` which process. Compare throughput and IOPS with the limits of the volume. Check whether burst credits ran out.

**Fix:** Reschedule or throttle batch jobs and backups, raise the volume's IOPS, or move the noisy workload. With memory pressure at the same time, solve that first: swapping causes disk load.

## HostMemoryLow

**Impact:** None yet. The next spike may trigger the OOM killer.

**Check:** `ps aux --sort=-rss | head`, `free -h`, and the memory panel over a week. Steady growth means a leak, a step means a change.

**Fix:** Restart a leaking process to gain time. Lower configured heaps and caches, move workloads, or add memory.

## HostMemoryPressure

**Impact:** Processes wait for memory. Requests are slow or time out.

**Check:** `vmstat 5`: values in `si` and `so` mean swapping. `cat /proc/pressure/memory`. Find the largest process as in [HostMemoryLow](#hostmemorylow).

**Fix:** Stop or move the largest nonessential process now. In the long term, set memory limits per service (`MemoryMax=` in systemd) so that one process cannot take the host down.

## HostOOMKill

**Impact:** A process was killed. It may have been the important one.

**Check:** `journalctl -k --since "1 hour ago" | grep -iE 'out of memory|oom'` names the victim. `constraint=CONSTRAINT_MEMCG` means it hit its own limit, not that the host ran out.

**Fix:** Verify that the service is running again. Then fix the leak, raise the limit, or move the workload. Protect critical daemons with `OOMScoreAdjust=`.

## HostCPUStarved

**Impact:** Work queues up for CPU. Latency rises.

**Check:** `top -c`, `pidstat 5`, and the CPU mode panel. High `steal` means that the hypervisor is overcommitted. High `iowait` points to storage instead.

**Fix:** Move or limit batch work, scale out, or use a larger instance. If it started with a release, profile that release.

## HostClockSkew

**Impact:** TLS, tokens, Kerberos and distributed databases may fail. Log timestamps mislead you.

**Check:** `chronyc tracking` and `chronyc sources -v`, or `timedatectl timesync-status`. Is UDP 123 to the time servers open?

**Fix:** Restart the time daemon and repair its configuration. `sudo chronyc makestep` corrects the clock at once, but jumps in time can upset databases, so check with their owners first.

## HostNetworkErrors

**Impact:** Retransmissions, so slow and unreliable connections.

**Check:** `ip -s link show <device>`, `ethtool <device>` for speed and duplex, `ethtool -S <device> | grep -iE 'err|drop|crc'`.

**Fix:** CRC errors: replace the cable or transceiver. Wrong speed or duplex: fix negotiation on both sides. In a VM: move it to another host and report it.

## HostConntrackNearLimit

**Impact:** At 100% new connections are dropped at random, which is hard to recognise.

**Check:** `sudo conntrack -S` and `sudo conntrack -L | awk '{print $1, $4}' | sort | uniq -c | sort -n | tail`.

**Fix:** Raise the limit: `sudo sysctl -w net.netfilter.nf_conntrack_max=<double>` and persist it in `/etc/sysctl.d/`. Then find the reason, usually missing connection reuse or a scan.

## HostSystemdUnitFailed

**Impact:** Depends on the unit.

**Check:** `systemctl status <unit>` and `journalctl -u <unit> -n 100 --no-pager`.

**Fix:** Fix the cause and run `systemctl restart <unit>`. For a unit that nobody needs, run `systemctl disable --now <unit>` and `systemctl reset-failed <unit>`.
