# PostgreSQL

Dashboard: *PostgreSQL*. Queries run in `psql` as a superuser or a member of `pg_monitor`.

## PostgresDown

**Impact:** Everything that needs this database fails.

**Check:** Is the process running? Read the end of the PostgreSQL log. Is the disk full? Can you log in locally with `psql`? If yes, the exporter's credentials or the network are the problem, not the database.

**Fix:** Full disk: free space outside the data directory, never delete files in `pg_wal`. Crash: let recovery finish, it can take minutes. If the primary is lost, fail over with your tool (Patroni, repmgr, the cloud provider), and make sure that the old primary cannot come back as a second one.

## PostgresConnectionsNearLimit

**Impact:** At the limit all new clients are rejected, including you.

**Check:** ```sql
SELECT usename, application_name, state, count(*), max(now() - state_change) AS longest
FROM pg_stat_activity GROUP BY 1, 2, 3 ORDER BY 4 DESC;
```

**Fix:** End sessions that have been idle in transaction for long: `SELECT pg_terminate_backend(<pid>)`. Shrink the pools of the applications, or put PgBouncer in front. Raising `max_connections` needs a restart, costs memory and rarely solves the cause.

## PostgresReplicationLagHigh

**Impact:** Stale reads. A failover now would lose data or take longer.

**Check:** On the primary: `SELECT client_addr, state, sent_lsn, replay_lsn, replay_lag FROM pg_stat_replication;`. No row means the replica is disconnected. On the replica look for long queries that block replay, and for disk or CPU limits.

**Fix:** End the blocking query on the replica. Spread large write batches. If the needed WAL is gone (*requested WAL segment has already been removed*), rebuild the replica.

## PostgresReplicationSlotRetainingWAL

**Impact:** The disk of the primary fills up. When it is full, the database stops.

**Check:** ```sql
SELECT slot_name, slot_type, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS retained
FROM pg_replication_slots ORDER BY pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) DESC;
```

**Fix:** If the consumer still exists, repair or restart it. If nobody needs the slot any more, confirm that with its owner and run `SELECT pg_drop_replication_slot('<slot>')`. The consumer then needs a new initial copy. Set `max_slot_wal_keep_size` as a safety net.

## PostgresLongTransaction

**Impact:** Vacuum cannot remove dead rows, tables bloat, and locks may block others.

**Check:** ```sql
SELECT pid, usename, application_name, state, now() - xact_start AS open_for, left(query, 100) AS query
FROM pg_stat_activity WHERE xact_start < now() - interval '30 minutes' ORDER BY xact_start;
```

**Fix:** Backups and reports may be legitimate, so ask. Otherwise try `pg_cancel_backend(<pid>)` first, then `pg_terminate_backend(<pid>)`. Prevent it with `idle_in_transaction_session_timeout`.

## PostgresWraparoundRisk

**Impact:** At about 2.1 billion PostgreSQL stops accepting writes to protect the data. You have time, but not much.

**Check:** ```sql
SELECT c.oid::regclass AS table, age(c.relfrozenxid) FROM pg_class c
WHERE relkind IN ('r', 't', 'm') ORDER BY 2 DESC LIMIT 10;
```
Then look for what holds vacuum back: long transactions, unused replication slots, forgotten prepared transactions (`pg_prepared_xacts`).

**Fix:** Remove the blocker, then run `VACUUM (FREEZE, VERBOSE) <table>` for the oldest tables, one after another. Do not use `VACUUM FULL`: it locks the table. Then give autovacuum more resources.

## PostgresDeadlocks

**Impact:** Some transactions are aborted. Without a retry in the application, users see errors.

**Check:** The PostgreSQL log shows both statements for every deadlock. Set `log_lock_waits = on` to see long waits too.

**Fix:** Update rows in the same order everywhere, keep transactions short, and retry on error 40P01.
