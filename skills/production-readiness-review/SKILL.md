---
name: production-readiness-review
description: Review whether a service is ready for production, covering SLOs, monitoring, failure modes, capacity, rollback, backups and on-call. Use before a launch, before taking over a service, or when somebody asks what is missing for production.
---

# Production readiness review

Checklist: [production-readiness.md](../../templates/production-readiness.md).

## Method

1. **Look before you ask.** Search repository, manifests, pipelines, dashboards and alerts for evidence. Only ask what you cannot find.
2. **Evidence counts.** "Yes" needs a link, file with line, or measured value. A configured backup is not a tested restore. If you found nothing, write "no evidence found", not "no".
3. **Go through failures** of the most important dependencies: slow, down, wrong answers. What do users see in each case? Read the code for timeouts, retries and connection pools.
4. **Weigh by risk.** An internal tool does not need the same as a payment service. Ask about the criticality if it is unclear.

## Look for these in the code

- Remote calls without a timeout. Defaults are often infinite.
- Retries without a limit, backoff or jitter, or on several levels: 3 × 3 × 3 = 27 calls.
- Liveness probes that check dependencies.
- One replica, no PodDisruptionBudget, all replicas in one zone.
- No handling of SIGTERM.
- Connection pool × maximum replicas greater than the limit of the database.
- Migrations that lock tables or do not work with the previous version.
- Secrets in code, configuration or logs.
- Labels with unlimited values in metrics.

## Result

1. **Recommendation:** go, go with conditions, or no go, with the reason in two sentences. The decision is made by people.
2. **Blockers**, the largest risk first: what can happen, how likely it is, the smallest sufficient solution.
3. **Later:** what can wait, with a proposed date.
4. The completed checklist.

Offer to do the missing parts with the skills `slo-design`, `prometheus-alerts` and `grafana-dashboards`.
