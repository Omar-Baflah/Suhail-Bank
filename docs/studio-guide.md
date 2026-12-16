# Defending Ask Suhail Bank in Studio

## Why the workflow changed

The first version limited the length of a message and sent every turn to Qwen. A model request for clarification was converted into retrieval. The assigner also saved a proposal before a tool had checked it. A greeting could therefore cause two model calls, a knowledge lookup, an irrelevant refusal and lost context. Four copies of the same formatter made fixes harder to review. A number anywhere in the cited passages could pass even if it described a different event.

The revised draft keeps the original four tools and the seven-document KB. It adds a cheap first decision and moves conversation writes to the appropriate outcome. Three native Dify variable aggregators select the available output of mutually exclusive branches. They do no arithmetic. The generated graph contains 28 nodes and 33 connections. A single turn takes only one path.

```mermaid
flowchart LR
  U[User] --> S[Screen input] --> G{Interpretation needed?}
  G -->|Social, unsafe or unclear| R[Local response]
  G -->|Explicit rule or follow-up| J[Select input]
  G -->|Other| P[Qwen extracts JSON] --> J
  J --> V[Validate and resolve context] --> D{Required evidence}
  D -->|Clarify| C[Ask for clarification]
  D -->|Historical financing| H[Keep pending choice] --> C
  D -->|Analytics or risk comparison| T[One of four tools] --> F[Shared formatter] --> A[Save on success and reply]
  D -->|Policy| K[Expand and retrieve] --> E[Verify and select clauses]
  E -->|Exact rule or missing evidence| M[Select response]
  E -->|Explanation| L[Qwen explains] --> B[Validate draft] --> M
  M --> W[Remember cited topic and reply]
```

## How to read every connection

Read left to right. The upper exit handles ordinary conversation, the middle lanes contain tools, and the lower lanes contain policy retrieval and clarification. IDs correspond to the exported graph.

| Node | Responsibility and outgoing condition |
| --- | --- |
| 100 User message | Accept the current Dify message and send it to 105. File input is disabled. |
| 105 Screen input and social intent | Check length, injection indicators, introductions, greetings, thanks, farewells, help, ambiguous wording, frustration and obvious unrelated requests. Preserve banking questions with greeting prefixes. Pass the classification to 106. |
| 106 Does this need interpretation? | The route case needs the planner at 101. Rules go directly to 108. All other classes exit at 107. |
| 107 Reply without lookup | Return the localized message from 105. No retrieval, plugin, LLM or memory write. |
| 101 Extract intent · Qwen | Interpret free language into one proposed action and JSON arguments. Never grant the model execution privileges. Send the proposal to 108. |
| 108 Select intent input | Take the planner result if present, otherwise an empty object for deterministic parsing at 102. |
| 102 Resolve context and validate | Parse untrusted JSON, reject duplicate keys, normalize Arabic digits, check places and dates, apply narrow follow-up changes and prepare a candidate state. Send one action to 104. |
| 104 Choose evidence or clarification | Route each of the four named actions to its own tool. Policy goes to 300, snapshot choices to 401, and the default to 400. Clarification never implies retrieval. |
| 200 Aggregate records | Count, group or summarize allowed fields. Send the tool text to 240. |
| 210 Calculate KPI | Compute an approved metric. Policy-aware results use dated rules and unrounded comparisons. Send to 240. |
| 220 Compare two periods | Return both values and valid differences. Send to 240. |
| 230 Describe available data | Return allowed metadata and coverage. Send to 240. |
| 240 Select tool result | Forward the sole executed tool's text to 241. This replaces four formatter copies. |
| 241 Format figures and check success | Render in the user's language, attach sources, explain failures and pass either the approved candidate or the old state to 103. |
| 103 Keep successful analysis | Assign the selected state to the conversation, then go to 242. Failed calculations retain prior state. |
| 242 Return analysis | Display the formatted numerical result or recoverable error from 241. |
| 300 Expand bilingual keywords | Add relevant terms from both source languages before 301. |
| 301 Find policy sections | Use Dify full-text search over the existing KB. Send up to five passages to 302. |
| 302 Verify edition, clause and units | Check passage hashes and applicability. For indexed events, extract the value from the reviewed clause or table. Otherwise prepare bounded context or decline. Send to 310. |
| 310 Needs an explanation? | An empty direct response calls 303. A direct response or refusal skips generation and goes to 311. |
| 303 Explain passages · Qwen | Draft a localized explanation and passage indices only from the selected context. Send to 304. |
| 304 Check claims and citations | Check output structure, language, permitted numbers and source positions, plus specific event checks. Build citations from source headers and send to 311. |
| 311 Select verified response | Prefer the output of 304 when it ran. Otherwise select the direct response from 302. Send to 312. |
| 312 Confirm cited topic | Require a matching citation header before replacing the previous topic. Send that state to 313. |
| 313 Keep cited policy topic | Write the selected conversation state before returning through 305. |
| 305 Return policy | Display the text selected at 311. |
| 401 Retain pending snapshot choice | Store a requested but unavailable financing period separately from the last success, or clear the pending choice on cancellation. Continue to 400. |
| 400 Clarify scope or date | Display the explanation prepared by 102. This is also the default branch from 104. |

## What happens inside Python

Dify Code nodes are isolated. The builder embeds local helpers, approved hashes and four indexed source passages so the sandbox needs no filesystem or network. The plugin is a separate Python process. Dify sends one JSON string called payload through the registered tool. The SDK adapter calls the same validated engine as the offline CLI. Pydantic rejects unsupported fields and the engine filters cached synthetic data. It returns structured JSON and a text copy to Dify. Qwen never runs SQL, chooses filesystem paths or calculates a balance.

For a mixed risk question the tool already has the handbook definition, dated threshold and source references. It can compute and cite both without another model call. Arbitrary combinations of unrelated policy and analytics requests still need separate turns. For dispute and fraud comparisons, a filtered or incomplete portfolio period cannot prove quarterly compliance. Ask for each complete quarter to inspect individual breaches.

## What the assistant remembers

The conversation-scoped last_request stores an action, language and parameters, or a normalized policy topic. It does not store previous financial answers. A bare quarter inherits the language and year. Explicit language, product or region changes replace the corresponding dimension. A new complete question starts fresh. Unrecognized combinations can require clarification. A policy year change reruns retrieval.

For financing there is one balance snapshot on 30 June 2026. When someone asks about Q2 2025, the correct response explains the missing historical data. A subsequent quarter or region change updates a pending choice. Accepting the snapshot drops the unavailable date but keeps filters. Cancelling restores the previous successful request. Session isolation depends on Dify assigning different conversations to different users. The only cross-user cache contains source tables.

## How to diagnose a bad answer during the interview

1. Inspect 105 and 106. A greeting should exit at 107. If it reached 101, check the normalized intent rules.
2. Compare 101 and 102. A correct proposal can still be rejected because it invented a filter or date. Inspect the prior state and the new payload separately.
3. For wrong figures inspect the plugin log and eligible row count. Check numerator, denominator, reporting cutoff and policy date before changing a prompt.
4. For a wrong policy inspect 300, 301 and 302 separately. The source index can supply a verified clause even if search missed it. A source citation alone cannot establish retrieval recall.
5. If the selected clause is correct, compare 303 and 304. A valid number may describe the wrong event. Add a source-based rule or ask for clarification where a mistake would matter.
6. Inspect 103 or 313 after failures. A previous successful request should remain intact. Start a fresh conversation to check isolation.

## Limits of this revision

The KB has a high-quality Nomic index but the active search is lexical. There is no live multilingual reranker. The four-clause index improves precision for high-risk lookups, with a maintenance cost when documents change. Other answers still depend on model interpretation. Search rules cannot cover all dialects, all dates or all prompt injections. Real banking deployment would also need authorization, small-cohort disclosure controls, log retention limits, per-user rate limits and independent validation. The historical evaluation files predate this revision. No revised conversational score or runtime latency has been measured.
