# IRS Cross-Verification Strategy
## How to Keep CLAIRE's Knowledge Base Current

**Date:** 2026-02-19
**Context:** IRS.gov has no API. This document defines the layered,
human-led system that replaces what a live API would provide.

---

## The Fundamental Problem (Restated Clearly)

IRS.gov does not offer:
- A public API or data feed
- Webhooks for content changes
- An RSS feed for page-level updates
- A structured changelog for publication revisions

This means **there is no automated way to know when IRS content changes.**
Every cross-verification method below is either manual, semi-automated,
or subscription-based with human review required.

---

## The Layered Verification System

CLAIRE's knowledge base stays current through **4 layers working together.**
No single layer is sufficient alone.

```
Layer 1: IRS Email Subscriptions (passive monitoring — daily/weekly)
    ↓
Layer 2: Targeted Page-Change Monitoring (semi-automated)
    ↓
Layer 3: Quarterly Human Review (comprehensive audit)
    ↓
Layer 4: Triggered Reviews (event-driven — fastest response)
```

---

## Layer 1 — IRS E-News Subscriptions (Free, Passive)

The IRS offers official email subscriptions that alert subscribers to
tax changes. These are the closest thing to an "IRS update feed."

**Subscribe at:** https://www.irs.gov/newsroom/e-news-subscriptions

### Recommended Subscriptions for CLAIRE

| Subscription               | Frequency        | What It Covers                                          | Priority |
|---------------------------|------------------|---------------------------------------------------------|----------|
| **e-News for Tax Professionals** | Weekly (Fridays) | Key IRS updates for the tax professional community | REQUIRED |
| **IRS Newswire**           | 2–3x per week    | News releases, deadline changes, filing season updates  | REQUIRED |
| **IRS Guidewire**          | As issued        | Technical guidance — advance notice of Internal Revenue Bulletin changes | REQUIRED |
| **Quick Alerts**           | As needed (urgent) | Immediate alerts for e-file disruptions and urgent law changes | REQUIRED |
| **e-News for Small Businesses** | Periodic       | Business tax updates relevant to CPA firm clients       | RECOMMENDED |
| **OPR Alerts**             | As issued        | Circular 230 / professional responsibility changes     | RECOMMENDED |

### How to Use Layer 1 in Practice:
1. All subscriptions funnel to a dedicated email inbox (e.g., claire-irs-updates@firmname.com)
2. A designated Knowledge Manager reviews this inbox every Monday morning
3. Any item that affects a CLAIRE topic triggers a Layer 4 review
4. A weekly summary is logged in the update tracker

### Trade-Offs of Layer 1:

| Pro                                                      | Con                                                       |
|---------------------------------------------------------|-----------------------------------------------------------|
| Free — zero cost                                        | Requires a human to read and triage every email           |
| Direct from the IRS — authoritative                     | Not granular — may not flag updates to specific IRS pages |
| Covers most major law and procedure changes             | IRS may not issue a news release for minor content edits  |
| No technical setup required                             | Subscription volume can be high — risk of inbox fatigue   |
| Available to anyone — no approval needed                | Guidewire can be technical and hard to parse without CPA expertise |

---

## Layer 2 — Targeted Page-Change Monitoring (Low Cost, Semi-Automated)

Several tools allow you to monitor specific IRS.gov URLs for content
changes and receive an alert when the page changes.

### Recommended Tools

| Tool            | Cost           | How It Works                                              |
|----------------|----------------|-----------------------------------------------------------|
| **Visualping** | Free (limited) / ~$10/mo | Takes periodic screenshots of a page; alerts on visual changes |
| **Distill.io** | Free (limited) / ~$14/mo | Monitors specific page elements (text, tables) for changes |
| **Wachete**    | Free (limited) / ~$10/mo | Page content monitoring with keyword alerts               |
| **ChangeTower**| Free (limited) / ~$19/mo | Visual + text change detection                           |

### Which IRS Pages to Monitor (Priority List)

These are the pages most likely to change and most likely to affect CLAIRE:

| IRS.gov Page                                                     | Change Risk |
|-----------------------------------------------------------------|-------------|
| https://www.irs.gov/filing/individuals/when-to-file             | HIGH (annual deadline updates) |
| https://www.irs.gov/refunds                                     | HIGH (seasonal updates) |
| https://www.irs.gov/payments/payment-plans-installment-agreements | MEDIUM |
| https://www.irs.gov/payments/failure-to-file-penalty            | MEDIUM (rate changes) |
| https://www.irs.gov/payments/penalty-relief                     | MEDIUM |
| https://www.irs.gov/taxpayer-bill-of-rights                     | LOW |
| https://www.irs.gov/newsroom/whats-new                          | HIGH (index of all changes) |

### How to Use Layer 2 in Practice:
1. Set up monitoring for all pages listed in `/src/knowledge-base/irs-reference-map.md`
2. Set monitoring frequency: daily for high-risk pages, weekly for medium/low
3. Alerts go to the same dedicated inbox as Layer 1
4. Page change alert → Knowledge Manager reviews the change within 48 hours
5. If content changed: update CLAIRE response + re-verify source link

### Trade-Offs of Layer 2:

| Pro                                                      | Con                                                       |
|---------------------------------------------------------|-----------------------------------------------------------|
| Granular — monitors specific pages CLAIRE cites         | False positives: IRS pages change formatting/navigation without changing content |
| Can be automated — alerts come to you                   | Still requires human to review every alert               |
| Low cost (~$10–20/month)                                | IRS occasionally restructures URLs — broken monitoring without you knowing |
| Faster than quarterly review                            | Does not catch entirely new IRS content you haven't linked yet |
| Catches minor content edits that don't make the news    | Requires initial setup and ongoing maintenance            |

---

## Layer 3 — Quarterly Human Review (Comprehensive, Mandatory)

This is the most thorough and most important layer. No tool replaces
a human tax professional reviewing each CLAIRE response against the
current IRS.gov content.

### Quarterly Review Process

**Timing:**
- **January** — Before tax season opens (highest priority)
- **April** — After April 15 deadline passes (catch seasonal updates)
- **July** — Mid-year check (IRS frequently issues summer guidance)
- **October** — Before fourth-quarter estimated tax deadlines

**Who Conducts the Review:**
- Minimum requirement: A U.S.-based CPA or Enrolled Agent
- NOT a support agent in the Philippines
- NOT an AI tool
- Ideally: The Knowledge Manager role designated in the org chart

**Review Checklist (per topic):**
```
For each CLAIRE response:
[ ] Visit the cited IRS.gov URL
[ ] Confirm the URL still resolves (no redirect/404)
[ ] Read the IRS content and compare to CLAIRE's response
[ ] Verify any dollar figures against current tax year
[ ] Verify any deadlines against current calendar
[ ] Check for new IRS notices, publications, or guidance on this topic
[ ] Update "Last Verified" date in irs-reference-map.md
[ ] Flag any discrepancies as ⚠️ for immediate content update
```

**Estimated Time:** 4–6 hours per quarterly review for the current
knowledge base scope. Grows as the knowledge base expands.

### Trade-Offs of Layer 3:

| Pro                                                      | Con                                                       |
|---------------------------------------------------------|-----------------------------------------------------------|
| Most thorough — catches what automation misses          | Most expensive — requires licensed CPA time               |
| Human judgment can catch nuance (e.g., rule applies differently for certain clients) | Only happens 4x/year — 90-day gap between reviews |
| Builds team confidence in the knowledge base            | CPA must be familiar with CLAIRE's scope and format       |
| Can proactively catch upcoming changes (new legislation) | Risk of reviewer fatigue / inconsistency across quarters  |

---

## Layer 4 — Event-Triggered Reviews (Fastest Response)

These reviews are triggered by a specific event — not a schedule.
They override the quarterly cycle when urgency requires it.

### Trigger Events and Response Times

| Trigger Event                                     | Response Time | Who Acts              |
|--------------------------------------------------|---------------|-----------------------|
| Congress passes new tax legislation               | 48 hours      | Knowledge Manager + CPA |
| IRS issues an emergency notice or announcement   | 48 hours      | Knowledge Manager     |
| IRS.gov page change alert (Layer 2)              | 48 hours      | Knowledge Manager     |
| Client complaint about wrong information         | Same day      | CPA + Supervisor      |
| Support agent flags a CLAIRE answer as suspicious | 24 hours     | Knowledge Manager     |
| Tax season opens (January)                       | Before launch | Full quarterly review |
| Natural disaster / IRS deadline extension        | Same day      | Emergency update protocol |

### Emergency Update Protocol:
1. Knowledge Manager flags the affected CLAIRE response
2. Response is temporarily marked: "VERIFY WITH CPA BEFORE USING"
3. CPA reviews and approves updated language within 48 hours
4. Updated response is deployed; change is logged
5. Escalation rate for the affected topic is monitored for 2 weeks post-update

### Trade-Offs of Layer 4:

| Pro                                                      | Con                                                       |
|---------------------------------------------------------|-----------------------------------------------------------|
| Fastest response to critical changes                    | Reactive — something must trigger it                      |
| Directly tied to real-world events (not arbitrary schedule) | Requires clear escalation paths and on-call availability |
| Client complaint feedback loop improves accuracy        | Emergency updates can introduce errors if rushed          |

---

## Summary: Full System Trade-Off Analysis

| Method               | Cost      | Speed of Detection | Reliability | Requires CPA? | Covers Minor Edits? |
|---------------------|-----------|-------------------|-------------|---------------|---------------------|
| IRS e-mail subscriptions | Free | 1–7 days       | High for major changes | No (reading) | Rarely |
| Page-change monitoring | ~$20/mo | Hours–1 day    | Medium       | No (triage)   | Yes                 |
| Quarterly human review | CPA time | Up to 90 days | Very high    | Yes           | Yes                 |
| Event-triggered review | CPA time | Same day–48 hrs | High       | Yes           | Specific only       |

### Recommended Minimum Stack (Budget-Conscious):
1. All 4 free IRS e-news subscriptions (Layer 1) — **Required**
2. One page-change monitoring tool on top 10 IRS pages — ~$10–20/month (Layer 2)
3. One full quarterly review by a CPA — January minimum, ideally all 4 (Layer 3)
4. Event-triggered protocol defined in writing — no ongoing cost (Layer 4)

### Recommended Full Stack (Risk-Conscious, CPA Firm Standard):
All of the above, plus:
- A professional tax research subscription (Thomson Reuters Checkpoint or Bloomberg Tax)
  that monitors IRS changes and provides daily digests — cost: $1,500–$5,000/year
- Dedicated Knowledge Manager role (part-time, U.S.-based tax professional)
- Formal SLA: all CLAIRE content verified within 48 hours of any IRS change

---

## What to Tell Your Client (and What CLAIRE Should Always Display)

Because no verification system is instantaneous, CLAIRE must always display
the verification date on every response:

```
Source: IRS.gov — [URL]
Last verified: [DATE]
Tax laws change. Confirm current information at IRS.gov before advising your client.
```

This transparency protects the CPA firm, sets correct expectations for
agents, and gives clients a way to self-verify if needed.

---

## IRS Subscription Setup Instructions

1. Go to: https://www.irs.gov/newsroom/e-news-subscriptions
2. Subscribe to: e-News for Tax Professionals, IRS Newswire, IRS Guidewire, Quick Alerts
3. Use a dedicated team inbox — not a personal email
4. Set a calendar reminder every Monday to review the inbox
5. Log any actionable update in the CLAIRE Update Tracker

---

## Sources

- [IRS e-News Subscriptions](https://www.irs.gov/newsroom/e-news-subscriptions)
- [Subscribe to IRS Newswire](https://www.irs.gov/newsroom/subscribe-to-irs-newswire)
- [IRS Newsroom](https://www.irs.gov/newsroom)
- [IRS What's New](https://www.irs.gov/whats-new)
