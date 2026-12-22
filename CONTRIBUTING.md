# Contributing

1. Make the change in `rules/`, `slo/`, `dashboards/`, `runbooks/`, `docs/` or `skills/`.
2. Run `uv run python -m sretools build` and commit `dist/` together with the source.
3. Run `uv run python -m sretools check`. Put `promtool` and `amtool` on your `PATH`, or set `PROMTOOL` and `AMTOOL`.
4. For dashboards, look at the result in the [local stack](stack/README.md) and add a screenshot to the pull request.

A new alert needs a rule, a test with a healthy counterpart, and a runbook section. The bar is described in
[docs/alerting.md](docs/alerting.md). A new exporter should also get data in `stack/demo/simulator.py`, so that
`python -m sretools audit` covers it.

Keep everything generic: no names of companies, products, internal hosts or people.
