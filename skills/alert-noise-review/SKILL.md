---
name: alert-noise-review
description: Find noisy, flapping or ignored alerts and propose concrete fixes to reduce on-call load. Use when there are too many alerts, alert fatigue, frequent pages at night, or for a weekly on-call review.
---

# Alert noise review

Goal: every page is worth getting up for. Orientation: at most two pages per shift.

## 1. Collect

```shell
uv run python -m sretools noise --url <prometheus> --days 14
```

Also useful, if available: pages from the paging tool with acknowledgement times, active silences, and the last handover notes. The *On-call / Alerts* dashboard shows the same over time.

The numbers cover all instances together. Alerts that were silenced or inhibited are included.

## 2. Judge

Take the top ten by hours and the top ten by count. For each one:

| Pattern | Likely cause | Proposal |
| --- | --- | --- |
| Many short firings | Threshold at the edge of normal, `for` too short | Longer `for`, a ratio, or a longer window |
| Fires for days | Nobody cares, or nobody can fix it | Fix it this week, or delete it |
| Several alerts at the same time | One cause, many symptoms | Group them, or an inhibit rule for this specific pair |
| Always at the same time | Backup, batch job, deployment | Exclude it, or a time interval in Alertmanager |
| Resolves before anybody looks | Self-healing works | Lower the severity, or alert on the frequency |
| Same instance every time | One broken object | Fix that one, and leave the alert alone |

Ask the people on call what they did. The metrics do not know that. Never call an alert useless only because it is frequent.

## 3. Propose

A table with: alert, count, hours, what people did, proposal, risk (what would we miss?). Start with the change that saves the most interruptions.

Thresholds, duration, severity and switching off go into `toolkit.yaml` (`overrides`, `disabled_alerts`). Better expressions go into `rules/` with a test. Check a new expression against the past: would it have fired in the real incidents?

Ask before you delete or downgrade an alert with severity `critical`.
