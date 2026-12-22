---
name: prometheus-alerts
description: Write, review or fix Prometheus alerting and recording rules, with unit tests and runbook entries. Use when somebody asks for an alert, wants to monitor something, reviews a PrometheusRule or rules file, or asks why an alert did not fire or fires too often.
---

# Prometheus alerts

Read [alerting.md](../../docs/alerting.md) first. It defines severities and the checklist.

## Before you write

1. **Should it be an alert?** Ask what the person who receives it will do. No action means no alert: suggest a dashboard panel. If it is about users of a service, suggest an SLO (`slo-design` skill) instead.
2. **Is it there already?** Search `rules/`. Changing a threshold belongs into `toolkit.yaml` under `overrides`, not into the rule.
3. **Do metric and labels exist?** Never invent metric names. Check them in the live Prometheus, on the exporter's `/metrics` page or in its source. If you cannot, say so clearly in your answer.

## Write

- Put it into the matching file in `rules/`. Name: component plus problem, for example `RedisMemoryNearLimit`.
- Select on `job`. Keep `cluster` in every `by (...)`.
- Prefer ratios, guard denominators with `> 0`, and use `predict_linear` for things that fill up.
- Choose `for` longer than a restart. Use `max_over_time(...[5m])` for gauges that disappear with their target.
- `critical` only if somebody has to get up at night. When in doubt, `warning`.
- `summary` in one line: what, where, how much. `description`: what it means. No runbook URL, because the build adds it.

## Test

Add a scenario to `rules/tests/<file>.yaml` in the style that is there: one broken and one healthy target, and a list of everything that may fire. Cover the edge that is most likely to go wrong: no traffic, missing series, counter reset, planned maintenance. Use a sample interval of 1m or 2m, because `rate(...[5m])` needs at least two samples.

## Runbook

Add `## <AlertName>` to `runbooks/<file>.md` with **Impact:**, **Check:** and **Fix:**. Commands must be ready to copy.

## Finish

```shell
uv run python -m sretools build
uv run python -m sretools check
```

If promtool is missing, `check` says SKIP. Then tell the user that the tests did not run.

## When reviewing

Look for these, the worst first:

1. Cannot fire: wrong metric or label, label mismatch between both sides, `absent` not considered, window shorter than two scrapes.
2. Fires wrongly: no `for`, division by a small number, counter used as a gauge, planned work not excluded.
3. Nobody can act on it: no runbook, no location in the summary, one alert per pod.
4. Wrong severity.

## Did not fire, or too often?

Evaluate the expression at the time in question, then each side on its own. Compare `ALERTS_FOR_STATE` and `ALERTS`: did it stay pending because `for` was never reached? If it fired, check routing, inhibition and silences in Alertmanager: `amtool config routes test --config.file=<file> <labels>`.
