# Redis

Dashboard: *Redis*. The commands also work with `valkey-cli`.

## RedisDown

**Impact:** Depends on its use. As a cache: more load on the database behind it. As a session or queue store: an outage.

**Check:** `redis-cli -h <host> ping`, the process, and the log. Was it killed for memory (`dmesg -T | grep -i oom`)? *LOADING* means it is still reading its data from disk.

**Fix:** Restart it, or promote a replica (`redis-cli -h <replica> REPLICAOF NO ONE`, or let Sentinel or Cluster do it). If it was a cache, bring traffic back slowly, because an empty cache overloads the database.

## RedisMemoryNearLimit

**Impact:** With `noeviction`, writes soon fail. With other policies, keys disappear early.

**Check:** `redis-cli info memory`, `redis-cli config get maxmemory-policy`, `redis-cli --bigkeys`. Do keys lack a TTL? Compare `keys` with `expires` in `redis-cli info keyspace`.

**Fix:** Raise `maxmemory` if the host has room, and leave some for snapshots. Set TTLs. Delete large keys with `UNLINK`, not `DEL`, which blocks. If it is a pure cache, disable this alert for it.

## RedisRejectingConnections

**Impact:** New clients get *max number of clients reached*.

**Check:** `redis-cli client list | awk '{print $2}' | cut -d= -f2 | cut -d: -f1 | sort | uniq -c | sort -n | tail` shows clients per address.

**Fix:** Restart the leaking client and repair its pooling. `redis-cli config set timeout 300` closes idle connections. Raise `maxclients` together with the open files limit.

## RedisReplicationBroken

**Impact:** The replica is stale and no safe failover target.

**Check:** `redis-cli info replication` on both sides, and the logs. Repeated full synchronisations point to a backlog that is too small.

**Fix:** Restore the network or credentials (`masterauth`). For a sync loop raise `repl-backlog-size` and the replica class in `client-output-buffer-limit`.

## RedisPersistenceFailing

**Impact:** A restart would lose data. By default Redis also rejects writes (*MISCONF*).

**Check:** `redis-cli info persistence` and the log. Usually the disk is full, or `fork` failed for lack of memory.

**Fix:** Free disk space or memory. For fork failures set `vm.overcommit_memory=1`. Then run `redis-cli bgsave` and verify. Switching off `stop-writes-on-bgsave-error` restores writes, but it accepts data loss.
