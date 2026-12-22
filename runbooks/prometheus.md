# Prometheus and Alertmanager

While these fire, do not trust green dashboards. Dashboard: *Prometheus / Health*.

## Watchdog

**Impact:** None. This alert must always fire. Your external dead man's switch tells you when it stops.

**Check:** If the switch raised the alarm: is Prometheus running? Does its `/alerts` page show Watchdog? Does Alertmanager show it? Do notifications leave Alertmanager? The first "no" is the broken part.

**Fix:** Repair that part. Until then nobody receives alerts, so watch the critical dashboards by hand and tell the on-call person.

## TargetDown

**Impact:** Alerts and dashboards for this job are partly blind. The service itself may be down.

**Check:** Open `/targets` in Prometheus and read the error. *Connection refused*: process down or wrong port. *Deadline exceeded*: network policy, firewall or a slow exporter. *401/403*: credentials. *404*: wrong path.

**Fix:** Restore the target or correct the scrape configuration. If it was removed on purpose, remove it from service discovery too.

## PrometheusConfigReloadFailed

**Impact:** Changes are not active. The next restart will fail completely.

**Check:** `promtool check config <file>` and the Prometheus log.

**Fix:** Correct or revert the file and reload: `curl -X POST http://<prometheus>/-/reload` or send SIGHUP. Run `promtool check config` in CI.

## PrometheusRuleFailures

**Impact:** The alerts in this group cannot fire.

**Check:** The `/rules` page shows the error. The most common one is *many-to-many matching* or *duplicate series*, after a target started to be scraped twice.

**Fix:** Aggregate away the duplicate label in the rule, or remove the duplicate scrape. Add a case to `rules/tests/` that would have caught it.

## PrometheusRuleGroupLagging

**Impact:** Alerts are late and recording rules have gaps.

**Check:** *Rule group duration* on the dashboard. The `/rules` page shows the time of each rule.

**Fix:** Precompute expensive parts with recording rules, narrow the selectors, split the group, or lengthen its interval.

## PrometheusNotificationsDropped

**Impact:** Some alerts never arrive.

**Check:** Is Alertmanager reachable from Prometheus? See `/status` for discovered Alertmanagers and `prometheus_notifications_errors_total`.

**Fix:** Restore Alertmanager or the network. Run at least two Alertmanagers.

## PrometheusSeriesGrowth

**Impact:** Memory grows with the number of series, until Prometheus is killed.

**Check:** `python -m sretools cardinality`, or `/tsdb-status` in Prometheus. Look for a label with unbounded values: user ID, request ID, full URL, timestamp.

**Fix:** Drop the label or metric with `metric_relabel_configs` now, then remove it in the application. Memory is released after the next head compaction, within about 3 hours. See [docs/cardinality.md](../docs/cardinality.md).

## PrometheusSampleLimitHit

**Impact:** The affected targets are not monitored at all.

**Check:** `/targets` shows *sample limit exceeded*. Compare `scrape_samples_scraped` with the limit.

**Fix:** Find out why the target grew and remove the excess metrics. Raise `sample_limit` only if the growth is intended.

## PrometheusRemoteWriteBehind

**Impact:** Long-term storage and everything built on it miss recent data. Local alerts still work.

**Check:** `rate(prometheus_remote_storage_samples_failed_total[5m])`, `prometheus_remote_storage_shards` compared with `prometheus_remote_storage_shards_max`, and the log for 429 or 5xx.

**Fix:** Receiver down: restore it, Prometheus catches up from its WAL for about 2 hours. Shards at the maximum: raise `max_shards`. 429: raise the limits of the receiver or send less with `write_relabel_configs`.

## AlertmanagerConfigReloadFailed

**Impact:** Routing changes are not active. The next restart will fail.

**Check:** `amtool check-config <file>` and the Alertmanager log.

**Fix:** Correct or revert the file and reload.

## AlertmanagerNotificationsFailing

**Impact:** People do not learn about alerts. This alert may have reached you by another channel.

**Check:** The Alertmanager log contains the response of the receiver. Expired token, deleted channel, rate limit, or blocked egress?

**Fix:** Rotate the credential or repair the receiver, then send a test: `amtool alert add test severity=warning --alertmanager.url=<url>`. Meanwhile watch the Alertmanager UI.
