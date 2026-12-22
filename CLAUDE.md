# SRE toolkit

Prometheus rules, Grafana dashboards, SLOs, runbooks and agent skills. Generic by design: no company,
product or person may be named here.

## Commands

```shell
uv run python -m sretools build    # generate dist/ after every change
uv run python -m sretools check    # lint and rule tests; needs promtool and amtool for all checks
```

`check` prints SKIP when promtool or amtool is missing. Then the tests did not run, so say that.

## Sources and output

- Edit `rules/`, `slo/`, `dashboards/`, `toolkit.yaml`. Never edit `dist/`: it is generated and committed.
- An alert consists of a rule, a test in `rules/tests/` and a section in `runbooks/`. `check` enforces all three.
- `runbook_url` is added by the build. Do not write it into rules.
- Test scenarios list everything that may fire, including nothing for healthy targets.

## Conventions

- Verify metric names against the exporter's source or a live system. Never guess them.
- Keep `cluster` in every aggregation. Select on `job="..."` with exactly this spelling, because the build rewrites it.
- `critical` means that somebody gets up at night. Default to `warning`.
- Python: standard library plus PyYAML. `sretools/grafana.py`, `dashboards/` and `stack/demo/` need the standard library only.
- Plain, short English for readers who are not native speakers. Everything in the repository is in English.

## Skills

The skills in `skills/` describe how to do each task here. Read the matching `SKILL.md` before you
write alerts, dashboards or SLOs.
