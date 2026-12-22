# Postmortem: <short title>

<!-- Blameless: people acted sensibly with what they knew. Ask what made the mistake possible. Use roles, not names. -->

| | |
| --- | --- |
| Date | <YYYY-MM-DD> |
| Level | SEV<1-3> |
| Authors | <names> |
| Status | Draft / Reviewed / Actions done |

## Summary

<Three sentences for somebody who was not there: what happened, for whom, why, and how it was solved.>

## Impact

- Users: <how many, what they could not do>
- Duration: <start to end, in UTC>
- Error budget: <share of the monthly budget used>
- Data, money, contracts: <if affected>

## Timeline

All times in UTC.

| Time | Event |
| --- | --- |
| <hh:mm> | <The cause enters production> |
| <hh:mm> | <First users affected> |
| <hh:mm> | <Detected, by an alert or by a customer?> |
| <hh:mm> | <Mitigated> |
| <hh:mm> | <Resolved> |

Time to detect: <min>. Time to mitigate: <min>.

## Causes

**Trigger:** <what set it off at this moment>

**Underlying causes:** <why was that possible? There is usually more than one. Keep asking until the answer is something you can change. "Human error" is never the last answer.>

## What went well

- <what limited the damage>

## What went badly

- <what cost time>

## Where we were lucky

- <what could have made it worse>

## Actions

<!-- Few and real. Each one has an owner, a date and a ticket. Prefer changes that make the mistake impossible to "be more careful". -->

| Action | Kind (prevent, detect, mitigate) | Owner | Due | Ticket |
| --- | --- | --- | --- | --- |
| <action> | | | | |
