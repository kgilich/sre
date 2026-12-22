# SLO alerts

Generated from `slo/*.yaml`. How the numbers work: [docs/slo.md](../docs/slo.md). Dashboards: *SLO / Error budgets*, *Service / RED*.

## SLOErrorBudgetBurnFast

**Impact:** Users see failures now. The error budget disappears at least six times faster than planned. Treat it as an incident.

**Check:** 1. *Service / RED*: is it all routes or one? All instances or one? When exactly did it start?
2. What changed just before that? Deployments, configuration, feature flags, migrations, certificates, traffic. Most incidents start with a change.
3. Dependencies: do databases, queues or other services alert at the same time?
4. Logs and traces of failed requests, from the row at the bottom of the dashboard.

**Fix:** Stop the damage before you look for the cause: roll back the last change, switch off the feature, fail over, shed load or scale out. If it is not under control in 15 minutes, get help and follow [docs/incident-response.md](../docs/incident-response.md). The alert resolves a few minutes after the errors stop, because it also looks at a short window.

## SLOErrorBudgetBurnSlow

**Impact:** Few users are affected at a time, but if it goes on, the SLO will be missed. Handle it within working days.

**Check:** Split the errors by route, version, instance and client on *Service / RED* over the last days. Look for a small constant source: one bad instance, one broken endpoint, one client with a retry loop, a timeout that is slightly too short.

**Fix:** Fix the source or schedule the work with a priority that matches the budget left. If these errors do not matter to users, the SLI is wrong: change it in `slo/`, not the alert.

## SLODataMissing

**Impact:** Nobody would be alerted if the service failed. The service may also be down.

**Check:** 1. Is the service up and scraped? Query `up{job="<service>"}`.
2. Run `python -m sretools audit`. It tells you whether the metric or only its labels are gone.
3. Did a release rename metrics or labels?

**Fix:** Restore the metric, or adapt the queries in `slo/*.yaml` and run `python -m sretools build`. For services that are idle for long periods, add a synthetic probe so that there is always some traffic.
