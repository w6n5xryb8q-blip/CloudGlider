# Architecture Decision: Rules-Based vs. AI/LLM
## CLAIRE — Technical Design Choice

**Addresses:** Red Team Flaw 9 — LLM Hallucination Risk
**Decision Required By:** CPA firm leadership + Technical lead
**Recommendation:** Rules-based system for v1.0
**Status:** OPEN — Decision required before development begins

---

## The Decision

Should CLAIRE be built as:

**Option A — Rules-Based (Decision Tree / Scripted)**
A structured system where every possible response is pre-written,
reviewed, and approved by a CPA before deployment.

**Option B — AI/LLM-Powered (Generative AI)**
A system using a large language model (GPT, Claude, Gemini, etc.)
that generates responses dynamically based on the agent's question.

**Option C — Hybrid**
Rules-based for all tax content delivery. AI only for question
understanding (intent classification) — not for generating answers.

---

## What Is at Stake

This is not a standard software architecture choice. In this context,
the architecture choice is a **compliance and liability decision**
as much as a technical one.

| What Goes Wrong | Rules-Based Risk | LLM Risk |
|----------------|-----------------|----------|
| Wrong tax information given to client | Low — human CPA reviewed every response | High — LLM generates confidently wrong answers |
| Information goes stale | Medium — requires quarterly human review | Medium — same issue; LLM also has a training cutoff |
| Hallucinated IRS citations | None — all sources are hard-coded | HIGH — LLMs invent plausible-sounding but fake citations |
| Scope drift (giving advice vs. information) | Low — responses are scripted | HIGH — LLMs naturally drift into advisory language |
| Regulatory audit risk | Low — responses can be fully audited | High — dynamic responses are hard to audit retroactively |

---

## Option A — Rules-Based (Recommended for v1.0)

### How It Works:
- Every question flows through a decision tree (the JSON flow files in `/src/flows/`)
- Every response is a pre-written, CPA-approved script
- Agents navigate via button menus — minimal free-text input
- When no scripted answer exists, the system escalates — it does not guess

### Strengths:

| Strength | Why It Matters |
|----------|---------------|
| Every response was reviewed by a CPA | No surprise answers — full accountability |
| No hallucination possible | Cannot invent tax law that does not exist |
| Fully auditable | Any response can be traced to its source document |
| Consistent | Every agent gets the same answer to the same question |
| Circular 230 compliant by design | Responses are pre-classified into Zones 1/2/3 |
| Cheap to operate | No per-query API costs |

### Weaknesses:

| Weakness | Mitigation |
|----------|-----------|
| Cannot handle questions outside the pre-built flows | Strong escalation path covers this |
| Takes longer to build — every response must be written | This is also a strength — forces thoroughness |
| Rigid — cannot adapt to unusual phrasing | Button-based navigation reduces this risk |
| Knowledge base grows manually | Structured process (Knowledge Manager) manages this |

### Build Requirements:
- All flows defined in JSON (already started in `/src/flows/`)
- CPA review and sign-off on each flow before deployment
- A UI layer (web app or existing chatbot platform) to render the flows
- Chatbot platforms that support this model: Intercom, Zendesk, Freshdesk,
  or a custom-built internal tool

---

## Option B — AI/LLM-Powered (NOT Recommended for v1.0)

### How It Works:
- Agent types a free-text question in natural language
- LLM generates a response based on its training + optional retrieval
- Response is shown to the agent to relay to the client

### Why This Is Risky in a Tax Context:

**Problem 1: Hallucination**
LLMs generate text that sounds authoritative even when wrong.
In testing, leading LLMs have:
- Cited IRS publications that do not exist
- Stated incorrect penalty rates with confidence
- Given wrong filing deadlines for specific entity types
- Made up fictional IRS programs

In tax, a confident wrong answer is worse than no answer.

**Problem 2: Advice Drift**
LLMs naturally produce helpful, advisory language — which is
exactly what Circular 230 prohibits for unlicensed staff.
Even with careful prompting, LLMs drift toward "you should..."
and "in your situation..." language over time.

**Problem 3: Audit Trail**
If a client receives wrong information from a dynamically
generated LLM response, it may be impossible to reproduce
exactly what the agent saw. This destroys the audit trail.

**Problem 4: Retrieval-Augmented Generation (RAG) Does Not Eliminate Risk**
Even with an IRS.gov-only knowledge base and RAG architecture:
- LLMs can still hallucinate "between" retrieved chunks
- LLMs can misinterpret retrieved content and summarize it wrongly
- Outdated chunks in the knowledge base will be presented confidently
- The system cannot know what it does not know

**Problem 5: Cost and Complexity**
LLM API costs add up at scale. A high-volume support center using
a per-query LLM API faces unpredictable operating costs plus
the infrastructure cost of the RAG pipeline.

### When Option B Might Be Appropriate (Future v2.0+):
- After v1.0 establishes a validated, human-reviewed knowledge base
- After a dedicated knowledge management process is proven reliable
- After a licensed tax professional reviews and red-teams LLM outputs
- After legal counsel confirms the AI approach is Circular 230 compliant
- With mandatory human CPA review of all AI-generated responses before
  they are added to the approved response library

---

## Option C — Hybrid (Recommended for v1.5+)

### How It Works:
- Intent classification (AI): LLM reads the agent's free-text question
  and maps it to a topic category (e.g., "filing deadline" → Flow 01)
- Response delivery (rules-based): Once the topic is identified, the
  system pulls the pre-written, CPA-approved script for that topic
- The LLM never generates the actual response — only classifies the intent

### Why This Is Better Than Pure LLM:
- Hallucination is limited to the classification step (lower stakes)
- All actual tax content is still human-reviewed
- Free-text input becomes possible — agents can type naturally
- Unknown topics still route to escalation (not hallucination)

### When to Build Option C:
After v1.0 has been in production for 6 months with:
- Validated escalation data showing what questions the rules-based
  system cannot answer
- A stable, reviewed knowledge base
- A defined intent taxonomy based on real agent queries

---

## Recommendation Summary

| Version | Architecture | Rationale |
|---------|-------------|-----------|
| **v1.0 (Launch)** | **Rules-based only** | Lowest risk; full CPA review of all responses; audit-ready |
| **v1.5 (6 months post-launch)** | **Hybrid — AI intent + rules-based responses** | Better natural language input without response hallucination risk |
| **v2.0 (12+ months post-launch)** | **Evaluate LLM with retrieval** | Only after v1.0 establishes knowledge base and compliance processes |

---

## Decision Log

| Date | Decision Maker | Decision | Notes |
|------|---------------|----------|-------|
| TBD  | CPA Firm Leadership + Tech Lead | OPEN | Complete before dev starts |

---

## Action Required

A decision must be made and documented here before any technical
development begins. The architecture choice determines:
- Platform selection (chatbot tool or custom build)
- Development timeline and cost
- Ongoing operational cost
- Compliance posture
- Staffing for knowledge management

**Who needs to decide:** CPA firm leadership, technical lead, legal counsel
**Deadline for decision:** Before sprint 1 of development
