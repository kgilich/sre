---
name: postmortem
description: Write or review a blameless postmortem from chat logs, timelines, alerts and commits, with causes and concrete follow-up actions. Use after an incident or outage, or when somebody mentions a postmortem, incident review, root cause analysis or RCA.
---

# Postmortem

Template: [postmortem.md](../../templates/postmortem.md).

## 1. Collect

Chat, incident document, alerts (`ALERTS` in Prometheus), deployments, commits, tickets. Convert all times to UTC. Note the source of each fact.

**Never fill gaps with assumptions.** Mark them with `TODO: <question> (ask <role>)`. A wrong timeline is worse than an incomplete one.

## 2. Timeline first

From the moment the cause entered production, not from the alert. Mark: cause, first effect, detection, mitigation, resolution. Calculate the time to detect and to mitigate. How did we find out? If a customer told us, that is a finding of its own.

## 3. Causes

- Separate the **trigger** (why now?) from the **underlying causes** (why was it possible?).
- Several causes are normal. Look at: change process, tests, detection, architecture, documentation, workload.
- Ask "what made this mistake easy?" and not "who made it?". If the result is "human error" or "was not careful", go one level deeper.
- Be careful with hindsight. Describe what people knew at that time.

## 4. Actions

- Three to five, each with an owner, a date and a ticket. Leave owner and date open if you do not know them.
- At least one that prevents, and one that detects earlier or limits the damage.
- "Be more careful", "train the team" and "improve monitoring" are not actions. Better: "Reject migrations that lock a table for more than 5 seconds in CI".
- Which ones would have shortened **this** incident? Those come first.

## 5. Check

- No names in connection with mistakes. Use roles.
- Can somebody from another team follow the summary?
- Numbers for the impact: users, duration, share of the error budget.
- No secrets, customer names or personal data.
- Was the runbook used? What was missing in it? Offer to update it.

A draft is for discussion. Say which parts need confirmation from people who were there.
