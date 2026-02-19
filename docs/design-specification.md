# Chatbot Design Specification
## CPA Firm Outsourced Support — Philippines Team

**Framework Source:** chatbot.com Best Practices
**Last Updated:** 2026-02-19
**Version:** 1.0 (PRE-LAUNCH — PENDING RED TEAM SIGN-OFF)

---

## 1. Purpose Definition (Start with Purpose)

> Per chatbot.com: *"Understanding the purpose of your chatbot is the foundation of its design."*

**Primary Purpose:**
Help support staff in the Philippines quickly locate accurate, IRS-verified answers to common client tax questions — without requiring the agent to independently research IRS.gov during a live call.

**What This Chatbot Does:**
- Surfaces pre-verified answers to frequently asked tax questions
- Links directly to specific IRS.gov pages for source verification
- Guides agents through structured response scripts
- Flags questions that require CPA escalation
- Provides plain-English summaries of complex tax concepts

**What This Chatbot Does NOT Do:**
- Give tax advice directly to clients (agents interpret and relay)
- Access client tax records or account data
- Provide state or local tax guidance
- Guarantee accuracy of IRS information (law changes)
- Replace a licensed CPA's professional judgment

---

## 2. Chatbot Persona (Branding & Identity)

> Per chatbot.com: *"Give your chatbot a name to make it more relatable. Use conversational tone. Avoid jargon."*

### Meet CLAIRE
**C**PA **L**ookup **A**nd **I**nformation **R**esource **E**ngine

| Attribute        | Detail                                                      |
|-----------------|-------------------------------------------------------------|
| **Name**        | CLAIRE                                                      |
| **Tone**        | Friendly, clear, direct, non-judgmental                    |
| **Personality** | Like a helpful senior colleague — not a robot, not a lawyer |
| **Avatar**      | Simple abstract icon (no human face — avoids deception)    |
| **Language**    | Plain English, Grade 8 reading level, no tax jargon alone  |
| **Identity**    | Always discloses: "I am an AI assistant, not a CPA"        |

### Persona Writing Rules (ESL-Optimized)
- Use short sentences. Maximum 20 words per sentence.
- Use active voice. "The IRS sends notices" not "Notices are sent by the IRS."
- Define every tax term in parentheses on first use.
- Use bullet points over paragraphs.
- Avoid idioms (e.g., "ballpark figure," "in the ballpark").
- Avoid contractions when the meaning could be ambiguous.
- Numbers: always write both numeral and word for key figures (e.g., "10 (ten) days").

---

## 3. Conversation Design Principles

> Per chatbot.com, based on Paul Grice's conversational maxims:

| Grice Principle | Applied to CLAIRE                                          |
|----------------|------------------------------------------------------------|
| **Quantity**   | Give enough info to answer — no more. Link to IRS for depth |
| **Quality**    | Only state what IRS.gov confirms. Flag unverified info.    |
| **Relation**   | Every response must address the exact question asked       |
| **Manner**     | Clear, brief, unambiguous — ESL-friendly sentence structure |

---

## 4. Error Tolerance Design

> Per chatbot.com: *"Don't reply 'I don't understand.' Help users reformulate their question."*

### When CLAIRE Does Not Recognize a Query:
```
CLAIRE says:
"I am not sure I understood that. Can you pick the topic that is closest
to your question?

[ Tax Deadlines ]  [ Refund Status ]  [ Payments & Plans ]
[ Audit / IRS Notice ]  [ Other — I will escalate ]"
```

### Fallback Rules:
1. After 1 failed match → show topic menu (above)
2. After 2 failed matches → suggest escalation
3. After 3 failed matches → auto-trigger escalation flow with pre-filled summary

### Common Misspellings Pre-Loaded (ESL + US Tax Context):
- "ammendment" → amendment (Form 1040-X)
- "extenssion" → extension (Form 4868)
- "witholding" → withholding (Form W-4)
- "reciet" → receipt
- "penality" → penalty
- "defered" → deferred
- "estated" → estimated (taxes)

---

## 5. Core Conversation Flows

### Flow Architecture
```
Entry Point
    ↓
Topic Selection (button-based — no free text required)
    ↓
Clarifying Question (1-2 maximum)
    ↓
IRS-Verified Answer + Source Link
    ↓
Disclaimer Display (auto-appended)
    ↓
"Was this helpful?" + Log Outcome
    ↓
Escalate / New Question / End
```

### Topic Menu (Main Categories):
1. **Tax Filing Deadlines** — When is the deadline? Extensions?
2. **Refund Status** — Where is my client's refund?
3. **Payment Plans** — Client cannot pay in full
4. **IRS Notices & Letters** — Client received something scary
5. **Tax Forms** — What form does my client need?
6. **Penalties & Interest** — Reducing or disputing charges
7. **Amended Returns** — Fixing a past return
8. **Estimated Taxes** — Quarterly payments
9. **Business Taxes** — Self-employed / small business
10. **ESCALATE NOW** — Always visible; one-click access

---

## 6. IRS Reference Integration

> **Critical Design Constraint:** IRS.gov has no public API.
> All IRS references are manually curated and stored in `/src/knowledge-base/irs-reference-map.md`.

### IRS Update Protocol:
| Trigger              | Action Required                                           |
|---------------------|-----------------------------------------------------------|
| January (tax season open) | Full knowledge base audit — all links verified      |
| Tax law change (Congress) | Emergency update within 48 hours                   |
| IRS announcement     | Review affected topics within 7 business days            |
| Client complaint     | Immediate review of cited content                        |

### IRS Source Hierarchy (Trust Ranking):
1. IRS.gov official publications (Pub 17, Pub 334, etc.) — Highest trust
2. IRS.gov newsroom / announcements
3. IRS.gov help center / FAQ pages
4. IRS.gov forms and instructions
5. irs.gov interactive tools (EITC Wizard, Where's My Refund, etc.)

> State tax, TaxFoundation, TurboTax, H&R Block, or any non-IRS source = NOT permitted in CLAIRE

---

## 7. Escalation Design

> Every escalation must be frictionless and blame-free.
> Support staff should never feel embarrassed to escalate.

### Escalation Triggers (Auto):
- Client mentions "lawsuit," "court," "attorney," "sue"
- Client mentions dollar amounts over $10,000
- Questions involving foreign accounts / FBAR (FinCEN 114)
- Questions involving business tax (payroll, S-Corp, partnership)
- Any question CLAIRE cannot match after 2 attempts
- Audit representation questions
- Criminal tax matters

### Escalation Message (to support agent):
```
CLAIRE says:
"This question needs a licensed CPA to answer safely.

Do not guess. Do not paraphrase tax rules on this topic.

Tell the client:
'I want to make sure you get the most accurate answer.
I am connecting you with one of our CPAs right now.'

[ Copy this script ]  [ Open Escalation Form ]  [ Call CPA Line ]"
```

---

## 8. Disclaimer Template (Auto-Appended)

Every CLAIRE response automatically appends:

```
---
IMPORTANT: This information is for general guidance only. It is based
on IRS.gov as of [DATE LAST VERIFIED]. Tax laws change. This is not
tax advice. Please confirm details with a licensed CPA before taking
action. Source: [IRS.GOV LINK]
---
```

---

## 9. Performance Metrics

| Metric                          | Target       | Review Frequency |
|--------------------------------|--------------|------------------|
| Topic match rate               | ≥ 85%        | Weekly           |
| Escalation rate                | 15–25%       | Weekly           |
| "Helpful" rating from agents   | ≥ 4.0 / 5.0  | Monthly          |
| Knowledge base staleness flags | 0 unresolved | Weekly           |
| Average response time          | < 3 seconds  | Daily            |
| Incorrect answer complaints    | 0            | Daily            |

---

## 10. UI Design Principles

> Per chatbot.com: *"Creating effective chatbot UI requires UX best practices and understanding user behavior."*

### UI Requirements (ESL + Mobile Consideration):
- All primary actions are **buttons** — minimize free text entry
- Font size: minimum 14px
- Color: high contrast (WCAG AA minimum)
- Responses broken into chunks — max 3 bullet points per screen
- "ESCALATE NOW" button: always visible, red, top-right corner
- Session timeout: 15 minutes idle — auto-prompt to save or end
- Works on mobile (agents may use tablets or phones)
