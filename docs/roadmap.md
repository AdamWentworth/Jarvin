# Jarvin roadmap

## Start here

**2026-12-14 · Phase 0 complete. Phase 1 research is next.** The [2.0 design decisions](jarvin-2.md) set the direction. The [Phase 0 assessment](phase-0-assessment.md) records 66 repeatable scenarios, 12 known failures and the limits of the measurements. The Windows prototype remains the working baseline.

**Next task — plan the first controlled model comparison.** Use the [qualification plan](local-model-strategy.md#qualification-plan) and [evaluation criteria](#evaluation). Select representative prompts from the assessment, define acceptable latency and quality, and keep generated proposals isolated from personal data and live actions. Record host availability and obtain explicit inference authorization before running models. A busy ADAM-GPU can defer a run.

**Reliability blockers.** Two incorrect route proposals, an ambiguous time and a replayed command committed unintended or duplicate reminders. Fix these before expanding autonomy. Keep the [shared reminder checks](../tests/assessment/test_turns.py) and [single persistence owner](../.agents/README.md#repo-specific-invariants) through the migration. Use the [failure inventory](phase-0-assessment.md#known-failures-and-acceptance-criteria) to verify each fix.

## Delivery plan

Complete a phase when its checks have evidence. Keep each change reversible and preserve the existing client and data contracts during migration. For side effects, compare proposed actions without executing both paths. Prioritize fixes for unsafe behavior whenever discovered.

| Phase | Work | Evidence to advance |
| --- | --- | --- |
| 0 · Assessment | Inventory existing behavior and unfinished integration work. Expand the first regression cases into the evaluation set below. | [Complete](phase-0-assessment.md). The baseline distinguishes known failures, simulated checks and unmeasured hardware. |
| 1 · Research | Compare [models, runtimes, speech and placement](local-model-strategy.md#qualification-plan) on available hardware. Evaluate whether an agent framework solves an observed problem. | Record comparable results and limits for each chosen profile. Explain exclusions and retain the known working fallback. |
| 2 · Architecture | Specify request identity, permission checks, provider and executor interfaces, cancellation, events, migrations and rollback. | Trace a reminder and a background job through success, failure, retry and recovery. Identify the owner of each write. |
| 3 · Foundation | Add shared conversation handling and resource selection behind existing interfaces. Start with typed chat, then reviewed voice. | One trace follows a turn across clients. An unavailable or busy provider yields a visible outcome. The old path can be restored safely. |
| 4 · Reliability | Validate structured proposals, approvals and receipts. Start with calendar and reminders. Protect sessions and devices before expanding remote access. | The first regression cases pass. Invalid proposals, retries and revoked sessions produce zero unauthorized or duplicate writes. |
| 5 · Voice | Stream progress, text and speech. Support interruption, corrections and switching client or modality. | Measure end-of-speech to first audible reply and time to stop playback. Interrupting speech preserves already accepted work. |
| 6 · Memory | Add source-aware retrieval, preferences and correction controls. | Retrieve a relevant fact within a context budget. Correct or delete it and verify that derived indexes and later answers reflect the change. |
| 7 · Agency | Introduce durable jobs, scheduled briefs, useful notifications and scoped recurring permissions. | Chat stays usable during a job. Reconnect, restart, cancellation and lost approvals cannot replay side effects. Quiet hours and deduplication work. |
| 8 · Integrations | Qualify optional GroundControl and Haven adapters independently. Start with repository maintenance for GroundControl. | Standalone startup and operation pass with both peers absent. A lost response or reconnect cannot dispatch a second job. |
| 9 · Operations | Reproduce setup, configuration, diagnostics, backups and upgrades. Refine specific client interactions where needed. | Restore representative data to a clean host, pair and revoke a client, verify voice and perform an upgrade and rollback. |

## Evaluation

Build toward **50–100 representative interactions** using synthetic or approved fixtures. Include casual conversation, corrections, noisy speech, calendar changes, reminder follow-ups, refusals, approvals, research, multi-step tasks and offline operation. Repeat critical cases with low VRAM, queued work and interrupted connections.

- **Correctness** — record intended and actual tool, arguments, committed state, receipt, clarifications, missed requests and unsupported success claims. Treat unintended or duplicate writes as blockers.
- **Responsiveness** — measure routing calls, transcription, time to first text and audio, completion, interruption and background queue delay. Report median and tail latency with sample counts, separating cold and warm runs.
- **Capacity** — capture host, OS, driver, runtime, model, quantization, context, concurrent work, per-device peak VRAM, RAM and failures. Track any external cost and data sent.
- **Comparison** — use the same cases, revision and workload when comparing candidates. Record a baseline and agree on acceptable latency and quality before promoting a default. Mock tests validate control flow. Hardware results require actual measurements.

## Maintenance alongside redevelopment

- Prioritize authentication on native chat, approvals, control and audio routes. Review the all-interface bind, restrict audio access, make recording retention intentional and expire temporary files. Do not delete existing personal audio as part of a migration without consent.
- Keep conversation-only access separate from repository execution. Resolve the intended default branch and publication policy per repository.
- Add Windows and locked Tauri checks alongside Python and frontend CI. Keep setup instructions, dependency pins and runtime checks consistent.
- For the first shared repository workflow, inspect alerts and update requests, prepare a supported fix in isolation, verify the diff and tests, publish only as authorized, then verify CI for the exact commit and recheck the alert. Surface unresolved failures or decisions to Adam. Merge, release and deployment follow each repository's policy.

## Progress record

Update this table when evidence changes the current step. Keep **Start here** current. Record design changes in the [decision document](jarvin-2.md) and link to reproducible checks or sanitized measurements.

| Date | Evidence | Next step |
| --- | --- | --- |
| 2026-12-13 | Manual maintenance example — [Dependabot #71](https://github.com/AdamWentworth/Jarvin/security/dependabot/71) closed after [the cookie 0.18.3 patch](https://github.com/AdamWentworth/Jarvin/commit/33223ed64b0da46bc45db6afe0d34df3e880eb79) and [CI](https://github.com/AdamWentworth/Jarvin/actions/runs/49226499556) passed. | Use the evidence sequence as a future workflow example. Publication permission was specific to that fix. |
| 2026-12-13 | Initial simulations showed different reminder outcomes for host speech and chat. [Deployment direction](jarvin-2.md#deployment-and-upgrades) recorded. | Build repeatable regression cases and expand the baseline. |
| 2026-12-14 | [Phase 0](phase-0-assessment.md) completed locally. All 66 scenario traces matched across two runs in different file orders. The clean checkpoint yielded 313 passes and 12 known failures. | Begin Phase 1 with a controlled comparison plan. Keep the write failures visible until fixed. |

## What Exists Today

- FastAPI host serving the shared `/app/` shell and APIs
- shared React frontend served at `/app/`
- Tauri desktop client
- Tauri Android shell for phone testing
- typed chat with multi-conversation history
- mobile/VPN voice path:
  - phone microphone upload
  - host-side transcription
  - transcript confidence review before acting on shaky ASR
  - spoken reply playback on the phone
- local host listener transcript review and clarification
- local `llama.cpp` runtime with optional Ollama backend support
- SQLite-backed profile and conversation persistence
- reminder and routine storage with CRUD APIs
- morning briefs that combine weather, calendar, and reminders
- weather lookup with visual weather cards in the client
- built-in local calendar with event CRUD and simple recurring events
- web research via DuckDuckGo-backed search, page fetch, and summarization
- safe host-side tools for:
  - repo search
  - file reads
  - directory listing
  - limited command execution
- approval cards, action audit logs, and scoped trust for risky host actions
- task-scoped host plans with task cards and live progress updates
- mobile system notifications for synced reminders
- server-sent events for realtime listener/task/conversation updates
- natural-language planners for:
  - weather
  - calendar
  - reminders
  - workspace actions
  - research
  - briefs
- shared follow-up routing so ambiguous short replies stay in the right domain

## What Is Still Missing Or Thin

- authentication, revocation and session guardrails for native remote clients
- proactive scheduled notification delivery beyond local synced reminders
- stronger long-term memory and preference storage
- richer background jobs and watch-style agents
- deeper action tracing, diff review and rollback support
- more polished streaming and interruption behavior
- stronger TTS quality and voice options

## Later possibilities

Broader integrations such as email, messaging, downloads and smart-home control remain candidates after reliability and permissions are established.
