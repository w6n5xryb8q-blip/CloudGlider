# Conversation Flow Definitions
## CLAIRE — CPA Support Chatbot

**Audience:** Support agents in the Philippines (Millennial/Gen Z, ESL)
**Writing Standard:** Plain English, Grade 8 level, active voice, short sentences

---

## Flow 00 — Welcome & Topic Selection

```
[AGENT OPENS CHATBOT]

CLAIRE:
"Hi! I am CLAIRE, your CPA support assistant.
I can help you find answers to common tax questions.

I am NOT a CPA. Always add the disclaimer when giving clients information.

What does your client need help with today?

[ Tax Deadlines ]      [ Refund Status ]       [ Payment Plans ]
[ IRS Notice/Letter ]  [ Tax Forms ]           [ Penalties ]
[ Amended Returns ]    [ Estimated Taxes ]      [ Business Taxes ]
[ ESCALATE NOW — Red Button ]"
```

---

## Flow 01 — Tax Filing Deadlines

### Step 1: Initial Selection
```
CLAIRE:
"Tax filing deadlines. Good choice.
Let me ask one question first.

What type of return is your client filing?

[ Individual (Form 1040) ]
[ Business — S-Corp or Partnership (Forms 1120-S / 1065) ]
[ Business — C-Corp (Form 1120) ]
[ Other / Not sure ]"
```

### Step 2A: Individual 1040 Answer
```
CLAIRE:
"Individual (Form 1040) Filing Deadlines:

  • Deadline: April 15 of each year
  • If April 15 falls on a weekend or holiday, the deadline
    moves to the next business day.
  • Extension available: Form 4868 — gives 6 more months
  • Extended deadline: October 15 of the same year

IMPORTANT: An extension gives more TIME to file, not more
time to PAY. If the client owes money, they still must pay
by April 15 to avoid penalties.

Source: IRS.gov — https://www.irs.gov/filing/individuals/when-to-file

[Was this helpful?]  [I need more detail]  [Escalate]"
```

### Step 2B: Extension Sub-Flow
```
AGENT SELECTS: "I need more detail"

CLAIRE:
"More about Form 4868 (Extension):

  • File Form 4868 by April 15
  • No reason or explanation is required
  • Extension is automatic — IRS does not need to approve it
  • Does NOT extend the payment deadline

How to file:
  Option 1: File Form 4868 online at IRS Free File
  Option 2: Mail paper Form 4868 to the correct IRS address
  Option 3: Your CPA firm can file this for the client

Source: https://www.irs.gov/forms-pubs/about-form-4868

[Copy response for client]  [Escalate to CPA]"
```

---

## Flow 02 — Refund Status

### Step 1: Clarify Return Type
```
CLAIRE:
"Refund questions. Let me help.

Was the return filed electronically (e-file) or by mail (paper)?

[ E-filed (online) ]
[ Paper (mailed) ]
[ Not sure how it was filed ]"
```

### Step 2A: E-filed Answer
```
CLAIRE:
"For an e-filed return, refunds usually take:

  • Direct deposit: 21 days or less after the IRS accepts the return
  • Paper check: a few weeks longer than direct deposit

How to check refund status RIGHT NOW:
  Go to: https://www.irs.gov/refunds
  Or use the IRS2Go mobile app

The client will need:
  1. Social Security Number (SSN) or ITIN
  2. Filing status (Single, Married, etc.)
  3. Exact refund amount from the return

PRIVACY WARNING: Do NOT ask the client for their full SSN
over the phone if you cannot verify their identity first.

Source: https://www.irs.gov/refunds

[Check refund tool now]  [Refund is delayed — what to do?]  [Escalate]"
```

### Step 2B: Refund Delay Sub-Flow
```
AGENT SELECTS: "Refund is delayed — what to do?"

CLAIRE:
"Refund delays can happen for several reasons.

Common reasons the IRS delays a refund:
  • Return needs extra review (common with credits like EITC)
  • The client made a math error on their return
  • The return was flagged for identity verification
  • The client owes past taxes and the refund was applied
  • The return included Form 8379 (Injured Spouse)

If it has been more than 21 days (e-file) or 6 weeks (paper):
  → Tell the client to check Where's My Refund at IRS.gov
  → If the tool says 'we cannot provide information,' a CPA may
    need to call the IRS Practitioner Priority Service (PPS)

THIS REQUIRES CPA ESCALATION if the tool shows no update
after 6 weeks.

Source: https://www.irs.gov/newsroom/irs-operations-processing-times-and-refund-status

[Escalate to CPA]  [Back to main menu]"
```

---

## Flow 03 — Payment Plans (IRS Installment Agreements)

### Step 1: Amount Check
```
CLAIRE:
"Payment plan questions.

Does the client know approximately how much they owe?

[ Less than $10,000 ]
[ $10,000 to $50,000 ]
[ More than $50,000 ]
[ Not sure ]"
```

### Step 2A: Under $10,000 (Simple)
```
CLAIRE:
"Good news — this may qualify for a simple payment plan.

If the client owes $10,000 (ten thousand dollars) or less:
  • The IRS usually approves payment plans automatically
  • The client can set this up online — no CPA needed for this step
  • The client must agree to pay within 3 years
  • Interest and penalties continue during the payment plan

How to apply:
  Go to: https://www.irs.gov/payments/online-payment-agreement-application

What the client needs:
  1. Their SSN or ITIN
  2. The tax year(s) they owe for
  3. A bank account or debit card for payments

TELL THE CLIENT: Setting up a payment plan stops collection
letters and levy notices — but only if payments are made on time.

Source: https://www.irs.gov/payments/payment-plans-installment-agreements

[Copy script for client]  [Client owes more — escalate]  [New question]"
```

### Step 2B: Over $50,000 — Auto Escalate
```
CLAIRE:
"STOP. This needs a CPA.

When a client owes more than $50,000 (fifty thousand dollars):
  • Standard online payment plans do NOT apply
  • The client may need an Offer in Compromise or PPIA
    (Partial Pay Installment Agreement)
  • IRS may require financial disclosure (Form 433)
  • A licensed CPA or Enrolled Agent should handle this

DO NOT give the client specific advice on this amount.
Tell the client:
  'I am connecting you with one of our CPAs who can
   give you the best options for your situation.'

[ Open Escalation Form ]  [ Copy client script ]  [ Call CPA Line ]"
```

---

## Flow 04 — IRS Notices and Letters

### Step 1: Notice Number Check
```
CLAIRE:
"IRS notice. This is important — let's be careful.

Can the client read the notice number to you?
It is usually in the top right corner of the letter.
It looks like: CP2000, LT11, CP501, Notice 1444, etc.

[ Enter notice number ]  [ Client does not have the letter ]
[ I know the type — show me the list ]"
```

### Step 2: Notice Type Display
```
CLAIRE shows a searchable list of common notices:

  CP2000  — IRS proposes changes to your return (income mismatch)
  CP501   — Balance due reminder (first notice)
  CP503   — Balance due reminder (second notice — more urgent)
  CP504   — URGENT: Final notice before levy on state refund
  LT11    — Final notice of intent to levy (VERY URGENT)
  CP2501  — IRS needs more information about your return
  CP3219A — Statutory Notice of Deficiency (court deadline involved)
  Notice 1444 — Economic Impact Payment notice (informational)

[Search for different notice]
```

### Step 3: LT11 Critical Flow (Example)
```
CLAIRE:
"LT11 — Final Notice of Intent to Levy

THIS IS URGENT. Please do not delay.

What this notice means:
  • The IRS plans to take (levy) the client's wages,
    bank account, or other assets
  • The client has 30 (thirty) days from the notice date
    to respond before the levy can happen
  • The client has the right to request a Collection Due
    Process (CDP) hearing

WHAT TO DO RIGHT NOW:
  1. Do NOT tell the client to ignore this notice
  2. Do NOT tell the client this will 'go away'
  3. DO tell the client: 'This requires immediate attention
     from a licensed CPA or tax professional'

THIS REQUIRES IMMEDIATE CPA ESCALATION.
[ ESCALATE NOW — URGENT ]

Source: https://www.irs.gov/individuals/understanding-your-lt11-notice"
```

---

## Flow 99 — Escalation

```
[TRIGGERED: manually or automatically]

CLAIRE:
"Escalating to a CPA.

Before you transfer, here is a script for your client:

---
'Thank you for your patience. I want to make sure you get
the most accurate answer for your situation. I am going to
connect you with one of our licensed CPAs right now.
Your question is [TOPIC]. Please hold for just a moment.'
---

[ Copy this script ]

Summary for the CPA (auto-filled):
  • Agent name: [YOUR NAME]
  • Client question topic: [TOPIC]
  • Conversation summary: [AUTO-GENERATED]
  • Urgency level: [NORMAL / URGENT / CRITICAL]

[ Submit and Transfer ]  [ I will handle it — go back ]"
```

---

## Writing Guidelines for All Flows (ESL Reference)

| Do This                              | Not This                            |
|--------------------------------------|-------------------------------------|
| "The IRS will send a letter"         | "The IRS will reach out"            |
| "You owe money to the IRS"           | "You have a balance outstanding"    |
| "File the form by April 15"          | "Submit the documentation by..."    |
| "This means your return has a mistake"| "There is a discrepancy"           |
| "The IRS can take your money"        | "The IRS may levy your assets"      |
| "Call the IRS at 1-800-829-1040"     | "Contact the IRS via their hotline" |
| "You have 30 days"                   | "Within the statutory period"       |
