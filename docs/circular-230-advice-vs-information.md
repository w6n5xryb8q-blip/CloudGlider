# Circular 230 — Advice vs. General Information
## CLAIRE Compliance Design Guide

**Source:** Treasury Department Circular No. 230 (Rev. 6-2014)
**IRS Reference:** https://www.irs.gov/pub/irs-pdf/pcir230.pdf
**Governing Section:** §10.37 — Requirements for Written Advice
**Date Analyzed:** 2026-02-19

> This document exists to define exactly what CLAIRE can and cannot say.
> Every chatbot response must be classified against this framework before
> it enters the knowledge base.

---

## The Core Legal Framework

Circular 230 governs **"practice before the IRS"** — defined as all matters
involving a presentation to the IRS relating to a taxpayer's rights,
privileges, or liabilities. This explicitly includes:

- Preparing and filing documents
- Corresponding and communicating with the IRS
- **Giving oral or written tax advice**
- Representing a client at IRS conferences and hearings

Only **licensed practitioners** (CPAs, attorneys, Enrolled Agents) may
practice before the IRS. Support staff relaying information from CLAIRE
are NOT licensed practitioners.

---

## The Critical Distinction: Advice vs. Information

Circular 230 itself does not provide a rigid definition of "written advice."
However, the 2014 final regulations and the IRS guidance on §10.37 establish
a functional distinction through examples and carve-outs.

### The One-Sentence Test

> **Does the response apply a rule to a specific client's facts?**
> - If YES → It is **advice**. Requires a licensed CPA. CLAIRE must escalate.
> - If NO → It is **general information**. CLAIRE can provide it.

---

## The "Translator" Analogy — Straight from Circular 230

Circular 230 explicitly uses the example of a **non-English-speaking taxpayer's
friend who serves as a translator** as an example of someone who is NOT
practicing before the IRS. That person is:

- Conveying information
- NOT advocating for the taxpayer
- NOT applying rules to facts
- NOT recommending a course of action

**This is exactly what CLAIRE must be: a translator, not an advocate.**

---

## Classification Framework — Three Zones

### ZONE 1 — SAFE (General Information)
CLAIRE CAN provide this. No CPA required.

These are statements of:
- Universal rules that apply the same way to everyone
- Procedures that do not depend on individual facts
- Factual descriptions of IRS processes or deadlines
- Locations of IRS tools and resources

| Example Statement                                           | Why It's Safe              |
|------------------------------------------------------------|----------------------------|
| "The Form 1040 deadline is April 15"                       | Universal fact — no client facts applied |
| "Form 4868 gives 6 more months to file — not to pay"       | Universal procedural fact  |
| "Failure-to-file penalty is 5% per month, up to 25%"       | Published rate — no application to client |
| "Use Where's My Refund at IRS.gov to check status"         | Directing to a tool — no advice |
| "A CP2000 notice means the IRS found a mismatch in income" | Definition/explanation — not analysis |
| "You can request penalty relief for first-time offenses"   | Describing an option — not recommending it |
| "Form 9465 is used to request an installment agreement"    | Identifying a form — not advising |

---

### ZONE 2 — CAUTION (Application of Facts Begins)
CLAIRE must add a strong disclaimer and suggest CPA confirmation.
Agent should NOT relay this to client without CPA verification.

These are statements that begin to apply a rule to a client's
stated situation — even if the agent volunteered the facts.

| Example Statement                                           | Why It's Borderline        |
|------------------------------------------------------------|----------------------------|
| "Since your client owes less than $10,000, they may qualify for an online payment plan" | Applies a threshold to client's stated amount |
| "If the client filed electronically, the refund usually arrives in 21 days" | Applies a rule to client's stated filing method |
| "If the notice date is within 30 days, the client can still request a CDP hearing" | Applies a deadline rule to client's specific notice date |

**CLAIRE handling of Zone 2:** Provide the general rule AND flag:
```
"This general rule may apply to your client's situation, but have
a CPA confirm before you advise the client to take action."
```

---

### ZONE 3 — PROHIBITED (Tax Advice — Requires CPA)
CLAIRE must REFUSE to generate this content and auto-escalate.

These are statements that:
- Recommend a specific course of action for a client
- Apply professional judgment to a client's specific facts
- Predict a tax outcome for a specific client
- Advocate for a position on the client's behalf

| Example Statement                                           | Why It's Advice            |
|------------------------------------------------------------|----------------------------|
| "Your client should file an amended return"                | "Should" = recommendation  |
| "Your client qualifies for the Offer in Compromise"        | Applying eligibility criteria to client's facts |
| "Your client's CP2000 is wrong — they should dispute it"   | Advocating a position      |
| "In your client's situation, I recommend..."               | Explicit advice             |
| "Your client probably doesn't owe this penalty"            | Predicting outcome for client |
| "Tell your client not to pay until..."                     | Strategic advice            |
| "Your client should claim this deduction"                  | Tax planning recommendation |

---

## The 6 Trigger Words That Make Information Into Advice

Train agents to recognize these words as signals to stop and escalate:

| Trigger Word/Phrase    | Why It Signals Advice                          |
|------------------------|------------------------------------------------|
| "should"               | Implies a recommendation                      |
| "recommend"            | Explicit advice                               |
| "in your case"         | Applying to specific facts                   |
| "you qualify"          | Eligibility determination for a specific person |
| "probably" / "likely"  | Predicting an outcome for a client            |
| "better off"           | Comparative judgment on client's situation    |

**CLAIRE rule:** These words must NEVER appear in any CLAIRE response.
They are blocked at the content level.

---

## What §10.37 Says About Written Advice (Simplified)

Under §10.37, a practitioner providing **written tax advice** must:

1. Base advice on **reasonable assumptions** (not wishful thinking)
2. **Reasonably consider all relevant facts** they know or should know
3. Use reasonable efforts to **identify and ascertain relevant facts**
4. Not **rely on representations** from the client that are unreasonable
5. Not **consider fees** when determining the advice to give

**Why this matters for CLAIRE:**
A non-licensed chatbot cannot meet these requirements — it cannot
reasonably consider all facts for a specific client's situation.
This is why CLAIRE must stay in Zone 1 (general information) and
route Zones 2 and 3 to a CPA.

---

## The "General Policy" Safe Harbor

The 2014 Circular 230 final regulations explicitly carved out:

> **"Government submissions on matters of general policy are not
> considered written tax advice"** for purposes of §10.37.

This is the strongest precedent for CLAIRE's approach. Content that
describes how the tax system works generally — without advocating for
a specific taxpayer — falls outside the advice definition.

**CLAIRE's knowledge base = matters of general policy.**
It describes how IRS rules work in general. It does not advocate.

---

## Practical Decision Tree for CLAIRE Content Authors

When writing a chatbot response, ask these questions in order:

```
Q1: Does this response mention a specific client's name, amount,
    situation, or facts?
    YES → STOP. This is advice. Do not include.
    NO  → Continue to Q2.

Q2: Does this response use the words "should," "recommend,"
    "you qualify," "in your case," or "better off"?
    YES → STOP. Rewrite to remove those words.
    NO  → Continue to Q3.

Q3: Does this response predict a specific outcome for a client?
    ("Your refund will arrive in X days" vs. "Refunds typically
    take 21 days for e-filed returns")
    YES → STOP. Rewrite to state the general rule, not the prediction.
    NO  → Continue to Q4.

Q4: Could a reasonable person read this and think a CPA endorsed
    a specific course of action for their situation?
    YES → STOP. Add disclaimer and route to CPA confirmation.
    NO  → CLAIRE CAN INCLUDE THIS. Add source and standard disclaimer.
```

---

## Required Disclaimer for Every CLAIRE Response

This disclaimer must appear on every response. It is modeled on the
Circular 230 disclaimer format used by tax professionals:

```
This information is for general educational purposes only and does not
constitute tax advice. It is not specific to your situation. Tax laws
change. Consult a licensed CPA or Enrolled Agent before taking action.
Source: IRS.gov — [URL]
```

---

## The Bottom Line for This Project

The user's instinct is correct: **CLAIRE can absolutely provide general
information without crossing into unauthorized practice — as long as the
content never applies a rule to a specific client's facts.**

The "translator" model is the right design metaphor:
- CLAIRE translates IRS.gov into plain English
- CLAIRE does not advocate, predict, or recommend
- CLAIRE hands off to a CPA the moment facts are applied to a situation

This is a viable and legally defensible design when executed consistently.
The risk is not in the concept — it is in the execution (Zone 2 drift,
where content authors gradually start writing borderline advice without
realizing it). The decision tree above is the guard against that drift.

---

## Sources

- [Treasury Circular No. 230 (Rev. 6-2014)](https://www.irs.gov/pub/irs-pdf/pcir230.pdf)
- [IRS Guidance on Professional Obligations Under Circular 230](https://www.irs.gov/pub/irs-utl/Guidance_Regarding_Professional_Obligations_Under_Circular_230.pdf)
- [Office of Professional Responsibility and Circular 230](https://www.irs.gov/tax-professionals/office-of-professional-responsibility-and-circular-230)
- [Publication 947 — Practice Before the IRS and Power of Attorney](https://www.irs.gov/publications/p947)
