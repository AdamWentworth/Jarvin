# Jarvin 2.0 design decisions

**Direction agreed with Adam on 2026-12-13.** Rebuild the assistant core in stages. Keep Jarvin usable throughout the migration. Aim for responsive voice, capable long-running work and useful private operation on the hardware available today. A complete desktop or mobile redesign is out of scope unless a specific interaction needs it.

Use this document for design decisions, the [roadmap](roadmap.md) for the next change and its acceptance checks, and the [architecture guide](architecture.md) for existing behavior. “2.0” names the redevelopment effort. The current product is still a research prototype.

## What should a good day with Jarvin look like?

Ask by phone to be reminded to call Sam tomorrow at five. Clarify the time once. See the same reminder from the desktop. Interrupt the spoken confirmation halfway through and continue by typing. The reminder still exists exactly once.

Ask Jarvin to investigate a failed build in the background. Discuss something unrelated while it works. Close the client. Reconnect later to see the evidence, what changed and which decision needs you. With internet access unavailable, local reminders and saved history still work. Jarvin says when it cannot check the build.

These scenarios are design targets. Include them in end-to-end evaluation as each capability becomes available.

## Why rebuild in stages?

Maintenance and a better model can improve the prototype, but the host microphone and chat currently take different paths to an action. More VRAM alone cannot fix that split. A clean rewrite would also put working clients, local data and approvals at risk. Start with one complete capability, compare it against the prototype, and retire the old path only after parity and recovery checks. Revisit a wider rewrite if a specific boundary prevents that migration. There is no deadline driving the cutover.

## Decisions to carry forward

| Decision | Consequence for implementation |
| --- | --- |
| One private host owns assistant state | **ADAM-GPU is the primary deployment target.** Keep one authoritative history of conversations, memory, approvals and accepted runs. Desktop, browser and phone remain thin clients over a private network or VPN. |
| Build for the current machines | Keep ADAM-PC usable independently with a smaller model. Permit a deliberately configured second inference target. Normal operation must work with the other machine offline. |
| Migrate capability by capability | Retain FastAPI, SQLite, React, Tauri, existing domain tools and useful tests by default. Preserve conversations, reminders, calendar entries, approvals and audit history. Replace a component when measurements or a concrete limitation justify it. |
| Keep a local path | Everyday use should work without a cloud account. External inference requires explicit configuration, permitted data and cost limits. Never silently move a request or private context to another provider. Network-dependent tools report unavailability. |
| Treat generated text as a proposal | Deterministic code validates intent, arguments, permissions and results. A model cannot authorize an action or serve as evidence that it happened. Greater model capacity never increases authority. |
| Keep Jarvin independent | Jarvin owns its clients, settings, lifecycle and execution records. GroundControl may supply scoped project context and display work. Haven may supply permitted observations. Neither is a prerequisite for startup, history, approvals or native tasks. |

## Deployment and upgrades

The [runbook](runbook.md) describes today's Windows-first setup. The earlier Ubuntu plan remains a target to qualify on ADAM-GPU. Confirm the actual operating system, drivers, audio support and service lifecycle before choosing deployment instructions. The host decision describes where Jarvin should run. Development host selection and permission to run inference remain separate.

Adam develops on **ADAM-PC** and manages **ADAM-GPU** remotely over SSH. A normal deployment should be maintainable from ADAM-PC without an interactive desktop on the service host. ADAM-GPU also runs unrelated jobs. Treat low or zero available VRAM as routine. Defer large loads, offer a qualified lighter option or report that the host is busy. Never evict another workload to make room for Jarvin.

| Profile | What to evaluate |
| --- | --- |
| ADAM-GPU today, two RTX 2060 Super cards, 8 GB each | Compare one model split across both cards with separate interactive and background workloads. Measure each card independently. The 16 GB total spans two allocations, with runtime and context overhead on each. |
| ADAM-PC today, GTX 1070 with 8 GB, about 64 GB system RAM | Keep the Windows baseline reproducible. Test a single small resident model, bounded context and CPU speech recognition. A standalone deployment has its own state unless deliberately migrated. |
| Future single RTX 3090 | Reuse the same host and provider interfaces. Requalify model size, context and concurrent work on the actual card. |
| Future dual RTX 3090 with planned NVLink | Compare split and independent workloads again. Check runtime support and measured transfer costs with the link enabled. Assume separate memory budgets until demonstrated otherwise. |

Prefer assigning whole jobs to configured machines. Splitting a single model across all three current GPUs over the network is an optional experiment. No cluster, shared writable database, automatic failover or future GPU purchase is required. Moving the primary host needs a tested backup, restore and cutover with only one writer.

## Proposed assistant core

```text
Typed request or reviewed speech from host or phone
  -> shared conversation handler with user, session and request identity
  -> relevant history and permitted memory
  -> direct answer, clarification, verified tool or durable background job
  -> recorded result and client events
  -> optional interruptible speech
```

### Conversation and actions

Use the same routing and persistence rules after transcript review on all native clients. Keep conversation-only integrations scoped to conversation. An accepted turn has one persistence owner. Retrying a request after disconnect must retrieve the existing result without creating another action.

Use ordinary code for unambiguous operations. Where a model helps, request a constrained, typed proposal. Check it against the original words, references, dates and current permissions before execution. A schema can validate the shape of a wrong proposal. Clarify ambiguity, decline unsupported actions and distinguish a failed provider from a successful answer. Show an action receipt only after verifying the result.

### Providers, tools and executors

A **provider** supplies a model response. A **tool** performs a bounded operation such as saving a reminder. An **executor** can carry out several steps, for example running an authorized coding task in an isolated checkout. Jarvin owns the request, allowed scope, progress, approvals, cancellation and evidence across all three.

For repository maintenance, a model might propose a patch, a coding executor might prepare it, and ordinary code can verify the diff, tests and CI commit. Changing the model should preserve the job and permissions. If a replacement lacks a required capability, queue the job or ask how to proceed. Reconcile uncertain outcomes before retrying. A review result alone cannot grant publication rights.

Share loaded models across roles. Select a qualified endpoint using task requirements, privacy, context fit, measured free capacity, availability and queue load. Allow manual selection. Keep the scheduling policy adjustable and measure contention before assigning permanent GPU roles. See the [model experiments](local-model-strategy.md#qualification-plan).

### Voice and interruption

Publish text and progress promptly. Overlap transcription, generation and speech where safe. Speak complete phrases and allow natural interruption, correction and continuation across devices. Wait for a verified result before announcing success. Stopping audio, cancelling unfinished generation and stopping an accepted job are separate operations. Report any effects already committed.

### Personal memory and retrieval

Keep recent turns, durable personal preferences, project knowledge, past events, learned procedures and indexed documents distinguishable. Retrieve a small relevant selection with its source, date and access scope. Let the user inspect, correct and forget it, including derived search entries. Surface stale or conflicting memories. A remembered preference cannot grant permission. Repository instructions remain authoritative for project work.

### Background work and proactive assistance

Start with read-only checks, scheduled briefs and useful notifications. Progress per capability from answering, observing and investigating to preparing changes for approval, then explicitly authorized recurring work and narrowly delegated responsibilities. A weather check, a reminder and a repository push have different consequences.

Persist job state across client disconnects. Support cancellation, audit, bounded retries, recovery after restart and visible decisions awaiting the user. Deduplicate notifications, respect quiet hours and make schedules easy to pause. A disconnected client grants no new authority.

### Installation and ownership

Prioritize Adam's ability to reproduce a working host, detect hardware, configure providers, verify the microphone and speakers, pair or revoke clients, and back up and restore personal state. Test upgrades and rollback before changing working runtime pins. Public packaging can follow if there is demand.

## Decisions still open

- Which operating system and runtime build pass the host, audio and recovery checks on ADAM-GPU?
- Which model, quantization, context and speech engines meet the [evaluation criteria](roadmap.md#evaluation) on each machine? When does splitting a model beat separate workloads?
- What should be remembered automatically, how long should audio and derived data live, and which sources may leave the host?
- Which actions need confirmation, which may run on a schedule, and when should Jarvin interrupt the user?

Record changes to the direction here with the date, reason and evidence. Put implementation progress and the next unresolved decision in the [roadmap](roadmap.md). Update the runbook only after a setup has been verified.
