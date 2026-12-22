# Alerting

An alert interrupts a person. It has to be worth that.

## Rules we follow

1. **Page on symptoms, not on causes.** Users notice errors and latency. They do not notice CPU usage.
   Page through SLOs ([slo.md](slo.md)), and use cause alerts as tickets that help to diagnose.
2. **Page on causes only if they are certain to hurt soon** and somebody can prevent it, such as a
   disk that is full in four hours.
3. **Every alert has an action.** If the answer is "wait and see", it is a dashboard panel.
4. **Every alert has a runbook.** Here the build fails without one.
5. **Every alert has a test**, including healthy targets that must stay silent.

## Severity

| Severity | Meaning | Goes to |
| --- | --- | --- |
| `critical` | Users suffer now or will within hours. Act at once, day or night | Pager |
| `warning` | Needs a person within working days | Ticket or team channel |
| `info` | Context while investigating | Nowhere |
| `none` | The Watchdog heartbeat | Dead man's switch |

If you hesitate between critical and warning, choose warning. False pages cost trust, and trust is
what makes people get up.

## Checklist for a new alert

- **`for`** outlasts normal blips, for example a restart or one failed scrape. For gauges that vanish
  with their target, wrap them in `max_over_time(...[5m])`.
- **Ratio instead of a count**, so that the threshold still holds when traffic doubles. Guard the
  denominator with `> 0`.
- **Prediction instead of a fixed threshold** for things that fill up: `predict_linear` plus a minimum
  fill level. 90% of 10 TB is not urgent.
- **Aggregated**, with only the labels that people need. One alert per service, not one per pod.
- **Missing data considered.** A comparison with nothing returns nothing, so the alert stays silent.
  `TargetDown` and `SLODataMissing` cover that here.
- **`summary`** says what is wrong and where, in one line with the value. `description` says what it means.

Example, in `rules/`:

```yaml
- alert: QueueBacklogTooOld
  expr: max by (cluster, queue) (queue_oldest_message_age_seconds{job="queue"}) > 600
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: 'The oldest message in {{ $labels.queue }} is {{ $value | humanizeDuration }} old'
    description: Consumers do not keep up. Customers receive their confirmation late.
```

Then add a test to `rules/tests/`, a section to `runbooks/`, and run `python -m sretools build` and `check`.

## The dead man's switch

If Prometheus is down, it cannot tell you. The `Watchdog` alert always fires and goes to an external
service, which raises the alarm when the signal stops. That service must not depend on the
infrastructure it watches.

## Weekly review

```shell
uv run python -m sretools noise --days 7
```

Ask for every alert at the top: did anybody act on it?

| Answer | Do |
| --- | --- |
| Yes, and it mattered | Keep it. Can the action be automated? |
| Yes, but it could have waited | Lower the severity |
| No, it resolved by itself | Longer `for`, or a better expression |
| No, it is always there | Fix the cause this week, or delete the alert |

A good target is no more than two pages per on-call shift.

## Sources

- [My Philosophy on Alerting](https://docs.google.com/document/d/199PqyG3UsyXlwieHaqbGiWVa8eMWi8zzAn0YfcApr8Q/edit), Rob Ewaschuk
- [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), The Site Reliability Workbook
