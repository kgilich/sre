# Incident response

Three goals, in this order: **stop the damage, inform people, find the cause.**

## When is it an incident?

If users are affected, or you are not sure that you can handle it alone. Declare it early. Calling it off
costs nothing.

| Level | Meaning | Response | Updates |
| --- | --- | --- | --- |
| SEV1 | Most users cannot work, or data is lost or exposed | At once, day and night, everybody needed | Every 30 minutes |
| SEV2 | An important function is broken or very slow for many | At once, on-call team | Every hour |
| SEV3 | Few users affected, or there is a workaround | Working hours | Daily |

Decide by the effect on users, not by the technical cause.

## Roles

In small incidents one person has several roles. In a SEV1 separate them.

- **Incident commander** leads, decides and delegates. Does not debug.
- **Operations** is the only role that changes production.
- **Communications** informs customers and management, and shields the others from questions.
- **Scribe** writes down times, findings and decisions.

Hand over explicitly: "You are now incident commander." "I am incident commander."

## The first 15 minutes

1. **Acknowledge** the alert, so that nobody else has to start.
2. **Look at the effect** on *Service / RED* or *SLO / Error budgets*. Who is affected, since when?
3. **Declare** the incident, with a level, a commander and a channel. Use [templates/incident.md](../templates/incident.md).
4. **Look for changes** in the last hour: deployments, configuration, flags, infrastructure, traffic.
5. **Mitigate**, even without knowing the cause:

| Situation | Mitigation |
| --- | --- |
| It started after a change | Roll back. Do not debug in production first |
| A new function misbehaves | Switch off the feature flag |
| One instance, zone or region | Take it out of the traffic |
| Overload | Scale out, rate-limit, shed unimportant load |
| A dependency is slow | Shorten timeouts, open the circuit breaker, serve a reduced version |
| Bad data | Stop the writer first, then think |

6. **Inform**, even if you only say when the next update comes.

## While you work

- Say what you will do before you do it, and what happened after it. One change at a time.
- Write down theories with the evidence for and against. Rule them out one by one.
- No progress for 30 minutes? Get somebody new. Tired after some hours? Hand over.
- Save evidence before you restart things: logs, heap dumps, screenshots.

## Afterwards

The incident is over when users are fine and it stays that way, not when the cause is known. Then:

1. Tell everybody that it is over. Remove silences and temporary changes.
2. Write a blameless [postmortem](../templates/postmortem.md) within five working days, for every SEV1 and
   SEV2, and whenever you were lucky.
3. Update the runbook. Ask: could an alert have fired earlier?

## Sources

- [Managing Incidents](https://sre.google/sre-book/managing-incidents/), Site Reliability Engineering
- [Incident Response](https://sre.google/workbook/incident-response/), The Site Reliability Workbook
