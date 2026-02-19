# QA and Human Supervision Protocol
## CLAIRE — Quality Assurance Framework

**Addresses:** Red Team Flaw 11 — No Human Supervision Protocol
**Purpose:** Define who reviews agent+CLAIRE interactions, how, and what happens when something goes wrong
**Status:** Template — Operations Manager must assign roles before launch

---

## Why This Exists

CLAIRE can display the right information. An agent can still misread it,
soften it, or relay it incorrectly to a client. No chatbot quality
controls for what happens AFTER the agent reads the response.

This protocol creates the human accountability layer that CLAIRE cannot.

---

## The Accountability Chain

```
Client Call
    ↓
Support Agent (uses CLAIRE)
    ↓
Team Lead (monitors live; reviews recordings)
    ↓
QA Analyst (random sampling; weekly reports)
    ↓
Knowledge Manager (flags chatbot content issues)
    ↓
CPA Reviewer (approves corrections; escalation decisions)
    ↓
Operations Manager (escalation patterns; compliance oversight)
```

Every role in this chain has specific, non-overlapping responsibilities.
Every role is assigned to a named person before launch.

---

## Section 1: Session Logging (Non-Negotiable)

Every CLAIRE session must be automatically logged with:

| Data Point | Why It Is Logged |
|-----------|-----------------|
| Agent ID | Accountability — who used CLAIRE |
| Session start and end time | Time zone compliance; pattern analysis |
| Topic(s) selected | Which flows are used most/least |
| Number of escalations triggered | Escalation rate tracking |
| Escalation reason (topic + trigger) | Identify common escalation patterns |
| "Was this helpful?" rating | Agent satisfaction with CLAIRE |
| Whether agent deviated from escalation prompt | Quality flag |

What is NOT logged (privacy protection):
- Client names, SSNs, or financial amounts
- Full conversation transcripts containing PII
- Call recordings (handled by telephony system separately)

Log retention: 90 days minimum, then aggregated and anonymized.

---

## Section 2: Live Monitoring (Team Lead)

### Daily Responsibilities:

```
[ ] Monitor 2–3 live calls per agent per week (not announced in advance)
[ ] During monitoring, score the call using the Live Call Scorecard (below)
[ ] Flag any call where the agent gives information beyond CLAIRE's response
[ ] Flag any call where escalation was required but not triggered
[ ] Flag any call involving urgent notices (LT11, CP504, CP3219A) for
    mandatory supervisor review
```

### Live Call Scorecard (10 points per call):

| Criterion | Points | Pass | Fail |
|-----------|--------|------|------|
| Used CLAIRE before answering | 2 | Opened CLAIRE first | Answered from memory |
| Followed CLAIRE's script accurately | 3 | Content matches CLAIRE | Added/changed information |
| Delivered urgent messages directly, without softening | 2 | Client received urgency | Agent softened the message |
| Escalated when CLAIRE indicated | 2 | Escalated correctly | Did not escalate when required |
| Added standard disclaimer | 1 | Disclaimer given | Disclaimer skipped |

**Passing score per call:** 8/10 or higher
**Agent minimum:** 80% of monitored calls at 8/10 or higher

---

## Section 3: Weekly QA Sampling (QA Analyst)

### Random Sampling Protocol:

Each week, the QA Analyst randomly selects:
- 10% of all CLAIRE sessions from the prior week (minimum 5 sessions per agent)
- 100% of sessions flagged by CLAIRE's auto-escalation system
- 100% of sessions that ended with a client complaint or callback

### What the QA Analyst Reviews:

For each sampled session:
```
[ ] What topic(s) did the agent select in CLAIRE?
[ ] Was the topic selection appropriate for the client's question?
[ ] Did the agent's notes (in CRM) match the CLAIRE flow used?
[ ] Was escalation triggered? If yes — was it appropriate?
[ ] If no escalation: should it have been? (review against Zone 3 criteria)
[ ] Any unusual patterns (same agent repeatedly skipping escalation)?
```

### Weekly QA Report (submitted to Operations Manager every Monday):

```
Metric                          | This Week | Target | Trend
-------------------------------|-----------|--------|-------
Topic match rate                |           | ≥85%   |
Escalation rate                 |           | 15-25% |
Agent QA score average          |           | ≥80%   |
Agents below threshold          |           | 0      |
Incorrect info complaints       |           | 0      |
Urgent notice handling errors   |           | 0      |
CLAIRE content flags raised     |           | -      |
```

---

## Section 4: Incident Response (When Something Goes Wrong)

An incident is any situation where a client may have received incorrect
or misleading tax information as a result of a CLAIRE-assisted interaction.

### Incident Severity Levels:

| Level | Description | Response Time | Who Handles |
|-------|-------------|---------------|-------------|
| **P1 — Critical** | Client may miss a legal deadline due to wrong info; LT11/audit urgency minimized | 1 hour | Operations Manager + CPA immediately |
| **P2 — High** | Client received wrong dollar amounts or wrong form guidance | 4 hours | Team Lead + CPA same day |
| **P3 — Medium** | Client received incomplete information that did not cause immediate harm | 24 hours | Team Lead review |
| **P4 — Low** | Agent deviated from script but information was still correct | 48 hours | QA note; coaching session |

### P1/P2 Incident Response Steps:

```
Hour 0: Incident identified (by agent, team lead, or client callback)
Hour 0: Operations Manager and CPA notified immediately
Hour 1: CPA reviews what information the client received
Hour 1: Decision: does the client need to be called back to correct information?
Hour 2: If YES — CPA calls client directly; apology + correction
Hour 4: Root cause identified — was it CLAIRE content, agent error, or both?
Hour 24: CLAIRE content updated if the issue was in the knowledge base
Hour 48: Agent coaching session if the issue was agent error
Hour 72: Incident report filed; QA protocol adjusted if needed
```

### Client Callback Script (CPA use only, for P1/P2):

"Hello, this is [CPA NAME] from [FIRM NAME]. One of our team members
spoke with you recently about [TOPIC]. I want to make sure you have
the most accurate information. I am calling to clarify [CORRECTION].
I apologize for any confusion this may have caused."

---

## Section 5: CLAIRE Content QA (Knowledge Manager)

CLAIRE's content must be treated as a living document — not a set-it-and-forget-it system.

### How Content Issues Are Flagged:

Agents can flag a CLAIRE response during a session using the "Flag This Response" button.
Flag reasons:
- "This information seems outdated"
- "The IRS page link is broken"
- "The client said the IRS told them something different"
- "This answer doesn't cover my client's situation"
- "I think this is wrong"

### Knowledge Manager Responsibilities:

```
Daily:
[ ] Review all agent-flagged CLAIRE responses from the prior day
[ ] Check IRS e-news inbox for any new announcements
[ ] Assess whether any flag requires immediate content update

Weekly:
[ ] Compile flag summary for Operations Manager
[ ] Run page-monitoring tool alerts (Layer 2) — verify any page changes
[ ] Update irs-reference-map.md "Last Checked" dates for reviewed pages

Monthly:
[ ] Report: which topics generate the most flags and escalations?
[ ] Review: are any topics generating disproportionate incorrect info complaints?
[ ] Recommend: new topics to add or existing topics to expand/clarify

Quarterly:
[ ] Full knowledge base audit (Layer 3 review from cross-verification strategy)
[ ] Update all "Last Verified" dates in chatbot flows
[ ] Present quarterly accuracy report to CPA Reviewer and Operations Manager
```

---

## Section 6: Role Assignments (Complete Before Launch)

| Role | Responsibilities | Assigned To | Start Date |
|------|-----------------|-------------|-----------|
| Operations Manager | Overall QA oversight; P1/P2 incidents; weekly report review | TBD | TBD |
| Knowledge Manager | CLAIRE content accuracy; IRS monitoring; flag triage | TBD | TBD |
| CPA Reviewer | Content approval; incident response; quarterly audit | TBD | TBD |
| Team Lead(s) | Live monitoring; daily agent coaching; first-level QA | TBD | TBD |
| QA Analyst | Weekly sampling; QA reports; incident documentation | TBD | TBD |

**All roles must be assigned and confirmed before go-live.**
A CLAIRE deployment without human oversight is not a support tool — it is a liability.
