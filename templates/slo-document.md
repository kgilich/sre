# SLO: <service>

| | |
| --- | --- |
| Owner | <team> |
| Approved by | <product, engineering> |
| Valid from | <YYYY-MM-DD> |
| Next review | <in 3 months> |
| Definition | <link to slo/service.yaml> |

## Service and users

<What does it do, for whom? Which user journey matters most?>

## Objectives

| Name | Indicator (what counts as good) | Objective | Window |
| --- | --- | --- | --- |
| Availability | <Requests without a 5xx, measured at the load balancer> | 99.9% | 30 days |
| Latency | <Successful requests answered within 500 ms> | 99% | 30 days |

**Does not count:** <4xx, health checks, announced maintenance>

## Why these numbers

<What do users need? What did we achieve in the last 3 months? What do our dependencies promise?>

## Known gaps

<What does the indicator not see? For example failures before the load balancer, or wrong answers with status 200.>

## Consequences

See the [error budget policy](error-budget-policy.md).
