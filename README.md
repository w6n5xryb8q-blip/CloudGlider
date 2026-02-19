# CPA Support Chatbot — Design & Implementation

**Project:** Outsourced Customer Support Chatbot for CPA Firm
**Target Users:** Millennial/Gen Z support staff (Philippines, ESL)
**Design Framework:** [chatbot.com Best Practices](https://www.chatbot.com/chatbot-best-practices/)
**IRS Reference:** [IRS.gov](https://www.irs.gov) (federal sources only)

---

## Project Purpose

This chatbot is a **decision-support tool** — not an autonomous advice engine. It helps outsourced support representatives in the Philippines answer client questions accurately, consistently, and confidently, while routing complex issues to licensed CPAs.

> **Critical Distinction:** This chatbot assists support *staff*, not clients directly. The human agent remains accountable for every client interaction.

---

## Repository Structure

```
/
├── README.md                          # This file
├── docs/
│   ├── design-specification.md        # Full chatbot design spec
│   ├── conversation-flows.md          # Step-by-step flow diagrams (text)
│   ├── esl-language-guide.md          # Plain English writing standards
│   └── red-team-review.md             # Critical flaw analysis
├── src/
│   ├── chatbot-config.json            # Bot persona, escalation rules, settings
│   ├── flows/
│   │   ├── 00-welcome.json            # Entry and greeting flow
│   │   ├── 01-tax-deadlines.json      # Filing deadlines flow
│   │   ├── 02-refund-status.json      # Refund questions flow
│   │   ├── 03-payment-options.json    # IRS payment plans flow
│   │   ├── 04-audit-notices.json      # Audit/notice response flow
│   │   └── 99-escalation.json        # Human CPA escalation flow
│   └── knowledge-base/
│       ├── irs-reference-map.md       # IRS.gov page index by topic
│       ├── faq-master.md              # Verified FAQ answers
│       └── disclaimer-templates.md   # Required legal disclaimers
```

---

## Quick Start — For Support Staff

1. Type the client's question into the chatbot search bar
2. Select the best matching topic from the suggested options
3. Read the chatbot response — **do not copy/paste directly to client**
4. Adapt the language for the specific client's situation
5. If unsure: use the **Escalate to CPA** button — always
6. Log the interaction in the CRM system after every call

---

## Red Team Status

A full red team review is documented in [`docs/red-team-review.md`](docs/red-team-review.md).
**12 critical vulnerabilities** have been identified and must be resolved before go-live.

---

## Compliance Notes

- Federal tax only — does not cover state or local tax
- No legal advice — all responses are informational only
- Requires legal disclaimer on every chatbot response
- Philippine Data Privacy Act (RA 10173) applies to all client data processed offshore
- IRS references must be manually reviewed quarterly for accuracy
