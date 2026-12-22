# Production readiness review: <service>

| | |
| --- | --- |
| Owner | <team, on-call contact> |
| Reviewer | <somebody from outside the team> |
| Date | <YYYY-MM-DD> |
| Decision | Go / Go with conditions / No go |

Mark each point as **yes**, **no** or **n/a**, with a link as evidence. A "no" needs a ticket or a reason.
Points marked with ● must be "yes" before launch.

## Ownership

- [ ] ● A team owns the service and is on call for it
- [ ] ● There is an architecture diagram with all dependencies
- [ ] Every hard dependency has an SLO at least as high as ours

## Reliability

- [ ] ● SLOs are defined and measured ([guide](../docs/slo.md))
- [ ] ● It survives the loss of one instance, node and zone. This was tested
- [ ] All remote calls have timeouts, retries with backoff and jitter, and a retry limit
- [ ] It degrades gracefully when a dependency fails
- [ ] It shuts down cleanly: requests finish, nothing is lost

## Observability

- [ ] ● Rate, errors and duration are on a dashboard
- [ ] ● Alerts page on symptoms, reach the right people, and were triggered once as a test
- [ ] ● Every alert has a runbook
- [ ] Logs are structured, contain trace IDs, and contain no secrets or personal data
- [ ] Traces cover all remote calls

## Capacity

- [ ] ● A load test at twice the expected peak passed. The first bottleneck is known
- [ ] Requests, limits and autoscaling are based on measurements
- [ ] Quotas and limits of the cloud provider were checked

## Changes

- [ ] ● A rollback takes less than 10 minutes. This was tested
- [ ] Releases go out in steps and stop automatically when errors rise
- [ ] Database migrations are compatible with the previous version

## Data

- [ ] ● Backups exist, and a restore was tested. It took <time>
- [ ] Recovery time (RTO) and maximum data loss (RPO) are agreed on
- [ ] Retention and deletion follow the rules that apply to us

## Security

- [ ] ● Secrets are in a secret store, not in code, images or logs
- [ ] ● Access follows least privilege. All traffic is encrypted
- [ ] Dependencies and images are scanned and updated regularly

## Open points

| Point | Risk | Owner | Due |
| --- | --- | --- | --- |
| | | | |
