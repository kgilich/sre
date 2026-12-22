# Error budget policy: <service or area>

Agreed between <product owner> and <engineering lead> on <date>. Applies to all SLOs of <services>.

## Purpose

To decide in advance, and not in the middle of an argument, when reliability goes before new features.

## Rules

| Budget left | What we do |
| --- | --- |
| More than 50% | Release normally. Experiments are welcome |
| 25% to 50% | Release normally. Discuss the largest causes in the weekly review |
| 0% to 25% | Riskier changes need a second reviewer. At least one reliability task per sprint |
| Used up | Only fixes, security updates and reliability work, until there is budget again |

One incident that uses more than 20% of the budget needs a postmortem with at least one preventive action of
the highest priority.

## Exceptions

- <Role> may allow a release in spite of the rule, in writing and with a reason.
- Failures outside our control (<cloud provider, company-wide network>) count for users, but do not trigger
  a release stop.

## Disagreement

<Role> decides within one working day.

## Review

Every quarter: were the rules followed? Did they help? Are the SLOs still right?
