"""Apache Kafka via kafka_exporter."""

from sretools.grafana import ORANGE, RED, Dashboard, Q, steps

SEL = 'job="kafka", cluster=~"$cluster"'
TOPIC = f'{SEL}, topic=~"$topic"'
GROUP = f'{TOPIC}, consumergroup=~"$group"'
R = "[$__rate_interval]"
LAG = f"sum by (consumergroup, topic) (kafka_consumergroup_lag{{{GROUP}}})"
# Offsets are gauges in the exporter. clamp_min hides resets after a topic is recreated.
CONSUMED = f"sum by (consumergroup, topic) (clamp_min(deriv(kafka_consumergroup_current_offset{{{GROUP}}}[5m]), 0))"
PRODUCED = f"sum by (topic) (clamp_min(deriv(kafka_topic_partition_current_offset{{{TOPIC}}}[5m]), 0))"

dashboard = Dashboard("kafka", "Kafka", "Is data safe, and do consumers keep up?", tags=["messaging"])
dashboard.variable("cluster", 'label_values(kafka_brokers{job="kafka"}, cluster)')
dashboard.variable("topic", 'label_values(kafka_topic_partitions{job="kafka", cluster=~"$cluster"}, topic)', regex="/^(?!__).*/")
dashboard.variable("group", 'label_values(kafka_consumergroup_members{job="kafka", cluster=~"$cluster"}, consumergroup)', label="Consumer group")

dashboard.row("Overview")
dashboard.stat("Brokers", f"max(kafka_brokers{{{SEL}}})", unit="none", w=6, description="Brokers known to the cluster.")
dashboard.stat("Partitions without leader", f"sum(max by (topic) (kafka_topic_partitions{{{SEL}}})) - count(max by (topic, partition) (kafka_topic_partition_leader{{{SEL}}} >= 0))",
               unit="none", w=6, thresholds=steps((1, RED)), description="These partitions accept no reads or writes.")
dashboard.stat("Under-replicated partitions", f"sum(max by (topic, partition) (kafka_topic_partition_under_replicated_partition{{{SEL}}}))", unit="none", w=6,
               thresholds=steps((1, ORANGE)), description="Partitions with fewer in-sync replicas than configured.")
dashboard.stat("Total lag", f"sum(kafka_consumergroup_lag{{{GROUP}}})", w=6, description="Messages waiting in the selected topics and groups.")

dashboard.row("Consumers")
dashboard.table("Consumer groups", [
    ("Lag", LAG, "short", None),
    ("Consumed/s", CONSUMED, "ops", None),
    ("Time to catch up", f"{LAG} / ({CONSUMED} - on (topic) group_left {PRODUCED} > 0)", "s", None),
], by={"consumergroup": "Group", "topic": "Topic"}, sort="Lag",
    description="Time to catch up at the current speed. Empty when the backlog is not shrinking.")
dashboard.timeseries("Lag", Q(LAG, "{{consumergroup}} {{topic}}"), description="The trend matters more than the value.")
dashboard.timeseries("Lag by partition", Q(f"topk(10, kafka_consumergroup_lag{{{GROUP}}})", "{{consumergroup}} {{topic}}/{{partition}}"),
                     description="Lag in one partition only means a poison message or a hot key. More consumers will not help.")

dashboard.row("Topics")
dashboard.timeseries("Produced", Q(PRODUCED, "{{topic}}"), unit="ops", description="Messages per second.")
dashboard.timeseries("Consumed", Q(CONSUMED, "{{consumergroup}} {{topic}}"), unit="ops", description="Messages per second.")
