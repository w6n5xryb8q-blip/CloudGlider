# Data Privacy Compliance Checklist
## Philippine Data Privacy Act (RA 10173) + U.S. Client Data Protection

**Addresses:** Red Team Flaw 3 — Philippine Data Privacy Act Non-Compliance
**Law:** Republic Act No. 10173, Data Privacy Act of 2012 (Philippines)
**Regulator:** National Privacy Commission (NPC) — https://www.privacy.gov.ph
**Status:** PENDING LEGAL REVIEW — Do not go live without attorney sign-off

---

## Why This Matters

CPA firm clients share sensitive personal financial data during support calls.
This includes:
- Social Security Numbers (SSNs)
- Individual Taxpayer Identification Numbers (ITINs)
- Bank account information
- Tax debt amounts and financial hardship details
- Employment and income information

When this data is processed by agents in the Philippines, it is
subject to the Philippine Data Privacy Act of 2012 (RA 10173).
Failure to comply exposes both the BPO and the CPA firm to:
- NPC enforcement action in the Philippines
- U.S. civil liability to clients (breach of fiduciary duty)
- Reputational damage and loss of client trust

---

## Key RA 10173 Definitions (Simplified)

| Term | Plain English Definition |
|------|--------------------------|
| Personal Information Controller (PIC) | The CPA firm — they decide WHY and HOW data is processed |
| Personal Information Processor (PIP) | The BPO in the Philippines — they process data on the CPA firm's behalf |
| Sensitive Personal Information | SSNs, financial data, tax records — highest protection required |
| Processing | Any operation on personal data: collection, recording, use, storage, transfer |
| Data Subject | The CPA firm's client whose data is being processed |

---

## Section 1: BPO Agreement Requirements

Before any client data flows to the Philippines, a formal data processing
agreement (DPA) must be signed between the CPA firm and the BPO.

### Required DPA Provisions:

```
[ ] Purpose limitation: BPO may only process data for CPA support purposes
    — no other use permitted

[ ] Data minimization: Agents access only the minimum data needed for
    the specific support interaction

[ ] Security measures: BPO must maintain organizational, physical, and
    technical security measures (defined in Section 3 below)

[ ] Sub-processing restriction: BPO cannot share client data with
    third parties without CPA firm written approval

[ ] Breach notification: BPO must notify CPA firm within 72 hours
    of any suspected or confirmed data breach

[ ] Audit rights: CPA firm has the right to audit BPO data handling
    practices at least annually

[ ] Data return/deletion: At end of contract, BPO must return or
    securely destroy all client data within 30 days

[ ] Applicable law: Agreement governed by both Philippine and U.S. law
```

### Status: [ ] DPA signed | [ ] DPA in review | [ ] DPA not yet started

---

## Section 2: NPC Registration

Under RA 10173, the BPO processing personal data on behalf of the CPA
firm may be required to register with the NPC as a Personal Information Processor.

### Steps Required:

```
[ ] Determine if BPO meets NPC registration thresholds
    (Entities processing sensitive personal information of 1,000+ individuals
    are generally required to register)

[ ] Appoint a Data Protection Officer (DPO) at the BPO
    (Required under RA 10173 for certain entities)

[ ] File registration with NPC if required:
    https://www.privacy.gov.ph

[ ] Document the registration status and renewal schedule
```

### Status: [ ] Registered | [ ] Filing in progress | [ ] Not yet assessed

---

## Section 3: Technical Security Measures

### What CLAIRE Must NOT Do:

```
[ ] CLAIRE does not store SSNs, ITINs, or account numbers
[ ] CLAIRE does not display full SSNs on screen at any time
[ ] CLAIRE does not log client financial data in conversation history
[ ] CLAIRE does not transmit client data to any system outside
    the agreed-upon CPA firm infrastructure
```

### What the Agent Workstation Must Have:

```
[ ] Screen privacy filter (prevents shoulder surfing in BPO)
[ ] Automatic screen lock after 5 minutes of inactivity
[ ] No unauthorized recording of screens (screen capture blocked)
[ ] No ability to print client data without supervisor approval
[ ] VPN connection required for all sessions
[ ] Multi-factor authentication (MFA) to access CLAIRE
[ ] Session logging: every CLAIRE interaction logged with agent ID
    and timestamp (but NOT with full client PII in the log)
```

### Physical Security at BPO:

```
[ ] No mobile phones permitted in the agent work area
[ ] No personal USB drives or external storage
[ ] Clean desk policy: no paper notes with client data after call ends
[ ] All paper notes with sensitive data must be shredded — not binned
[ ] Physical access to agent work area controlled and logged
```

---

## Section 4: What Agents Can and Cannot Do With Client Data

### PERMITTED:

```
[ ] Verbally confirm the client's name and general issue for verification
[ ] Look up the client's account in the authorized CRM system
[ ] Reference the tax year and general issue type (e.g., "2024 return")
[ ] Ask the client to confirm their last 4 SSN digits for identity verification
    (NOT the full SSN — last 4 only)
```

### NOT PERMITTED:

```
[ ] Writing down client SSNs or full account numbers anywhere
[ ] Repeating a client's SSN aloud in full
[ ] Accessing client data in systems not authorized for this engagement
[ ] Saving client information in personal files, notes apps, or chat tools
[ ] Discussing client cases outside of the authorized work environment
[ ] Sharing client information with other agents not assigned to the case
[ ] Taking screenshots of screens containing client data
```

---

## Section 5: Data Breach Response Protocol

A data breach means: unauthorized access to, or disclosure of, client data.
This includes a lost paper note, a shared screen, or a system compromise.

### Immediate Steps (Agent Level):

```
1. Stop the activity immediately
2. Do NOT try to fix it yourself
3. Report to your supervisor WITHIN 15 MINUTES of discovery
4. Document exactly what happened: what data, when, how, who was involved
5. Do not discuss the incident with anyone except your supervisor
```

### Supervisor Steps:

```
1. Assess the scope: what data was affected, how many clients
2. Notify BPO Data Protection Officer (DPO) immediately
3. DPO notifies CPA firm within 72 hours (per DPA requirement)
4. CPA firm's U.S. legal counsel assesses U.S. notification obligations
5. NPC notification filed within 72 hours if required under RA 10173
6. Affected clients notified per applicable U.S. state breach notification laws
```

---

## Section 6: Agent Training Requirements

Before handling any client call, every agent must complete:

```
[ ] Data Privacy 101 training (RA 10173 overview — 1 hour)
[ ] Client data handling rules for this engagement (30 minutes)
[ ] Signed acknowledgment: "I have read and understood the data handling rules"
[ ] Annual refresher training (every 12 months)
[ ] Immediate re-training after any data handling incident
```

---

## Section 7: Minimum Data Handling Rules Card
(Post this at every agent workstation)

```
┌─────────────────────────────────────────────────────────┐
│           CLIENT DATA — HANDLE WITH CARE                │
│                                                         │
│  ✅ DO:                                                 │
│     • Ask for last 4 SSN digits only                    │
│     • Keep screens private                              │
│     • Log out when you leave your desk                  │
│     • Shred any paper notes after the call              │
│     • Report any mistake to your supervisor immediately │
│                                                         │
│  ❌ DO NOT:                                             │
│     • Write down full SSNs                              │
│     • Say a client's full SSN out loud                  │
│     • Take screenshots of client data                   │
│     • Use your personal phone near client data          │
│     • Share client info with anyone outside the team    │
│                                                         │
│  If you are unsure: STOP and ask your supervisor.       │
│  It is always better to ask than to make a mistake.     │
└─────────────────────────────────────────────────────────┘
```

---

## Open Items — Pre-Launch Blockers

| Item | Owner | Status |
|------|-------|--------|
| Data Processing Agreement (DPA) between CPA firm and BPO | Legal Counsel | NOT STARTED |
| NPC registration assessment | BPO DPO | NOT STARTED |
| BPO Data Protection Officer (DPO) appointment | BPO Management | NOT STARTED |
| Technical security audit of agent workstations | IT / BPO Management | NOT STARTED |
| Agent data privacy training materials | HR / Training Lead | NOT STARTED |
| U.S. breach notification compliance review | U.S. Legal Counsel | NOT STARTED |

All items above must be completed and signed off before go-live.
