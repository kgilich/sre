# Kafka

Dashboard: *Kafka*. The scripts are in `bin/` of the Kafka distribution. Add `--command-config` if your cluster needs authentication.

## KafkaPartitionsWithoutLeader

**Impact:** Producers and consumers of these partitions are blocked.

**Check:** ```shell
kafka-topics.sh --bootstrap-server <broker> --describe --unavailable-partitions
```
Which brokers hold the replicas, and are they running?

**Fix:** Bring those brokers back. That is the only way without data loss. An unclean leader election (`kafka-leader-election.sh --election-type UNCLEAN`) restores service, but loses messages, so let the owner of the data decide.

## KafkaUnderReplicatedPartitions

**Impact:** Less redundancy. With `acks=all`, writes fail once fewer than `min.insync.replicas` remain.

**Check:** `kafka-topics.sh --bootstrap-server <broker> --describe --under-replicated-partitions`. One broker in common: that broker is down or slow. Many different ones: network, or overload.

**Fix:** Restore the broker and let it catch up. If it is overloaded, look at disk and network, and throttle reassignments. Do not restart other brokers until everything is in sync.

## KafkaBrokerMissing

**Impact:** Less capacity and redundancy.

**Check:** Is it planned? Otherwise check the process, the disk and the broker log.

**Fix:** Start it again. After a planned scale-in, silence the alert: it ends within 24 hours.

## KafkaConsumerStalled

**Impact:** Messages are not processed. If retention expires first, they are lost.

**Check:** ```shell
kafka-consumer-groups.sh --bootstrap-server <broker> --describe --group <group>
```
No members: the consumer is not running. Members, but one partition stands still: probably a message that it cannot process. Endless rebalances: processing takes longer than `max.poll.interval.ms`.

**Fix:** Restart or scale the consumer. For a bad message use a dead letter queue. Skipping it by hand with `--reset-offsets` loses it, so save it first. If retention is a risk, extend `retention.ms` right away.

## KafkaConsumerLagGrowing

**Impact:** Processing is late and gets later.

**Check:** Compare *Produced* and *Consumed*. More input than usual, or a slower consumer? Is the lag in all partitions or in one?

**Fix:** Scale consumers up to the number of partitions. More do not help. Speed up what each message waits for, often a database. For one hot partition, choose a better key.
