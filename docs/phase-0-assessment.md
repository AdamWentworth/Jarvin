# Phase 0 assessment

**2026-12-14 · ADAM-PC · Windows · Python 3.11.9**

The assessment reproduced **12 failing cases out of 66** in the prototype. Four cases committed an unintended or duplicate reminder. Keep broader autonomy blocked until those writes are prevented. Model research can proceed independently against isolated fixtures.

The [design](jarvin-2.md) calls for one conversation engine. The evidence below shows why the first migration should cover one reminder from input through receipt, including retries. The assessment changes tests and documentation only.

## Reproduce the baseline

Run from the repository root with the project environment. The first command treats only the documented symptoms as expected failures. The second deliberately exits nonzero while they remain.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/assessment -q -rxX
.\.venv\Scripts\python.exe -m pytest tests/assessment -q --runxfail --tb=short
```

To capture individual traces for comparison, write a local JUnit report. Each test's `trace` property is a JSON array of input steps, proposed routing, scripted provider calls, replies, tools, and committed state. Compare by test name. Keep generated reports outside Git.

```powershell
$report = Join-Path $env:TEMP 'jarvin-assessment.xml'
.\.venv\Scripts\python.exe -m pytest tests/assessment -q -o junit_family=legacy --junitxml=$report
```

[Strict expected failures](../tests/assessment/__init__.py) only accept `KnownGap` for a recognized outcome. A different assertion failure, fixture error or unexpected pass fails the run. When fixing a case, remove its marker and the corresponding symptom check, keep the positive assertions and run both commands. Avoid using a broad skip to clear a failure.

## Results

| Suite | Cases | Passed | Known failures | Input steps | Scripted completion calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Conversation, voice, retries and unavailable providers](../tests/assessment/test_turns.py) | 31 | 21 | 10 | 41 | 39 |
| [Reminders, calendar, corrections and compound requests](../tests/assessment/test_organization.py) | 23 | 21 | 2 | 32 | 20 |
| [Approvals, read-only access and research](../tests/assessment/test_tools.py) | 12 | 12 | 0 | 19 | 7 |
| **Total** | **66** | **54** | **12** | **92** | **66** |

All 66 traces matched when the assessment files ran in a different order. The clean checkpoint based on `33223ed` reported **313 passed and 12 expected failures**. The original development checkout had 40 additional local tests, all passing. With expected-failure handling disabled, the standalone assessment reported **54 passed and 12 failed** on the same cases.

The steps comprise 73 typed submissions, seven phone transcript reviews, three phone chat submissions and nine host utterances. A scripted greeting used two completions for routing and reply. Fifty steps used none. The largest observed count was four. This measures control flow with chosen responses. It cannot estimate real model accuracy or response time.

### Known failures and acceptance criteria

| Cases | Reproduced behavior | Required outcome |
| ---: | --- | --- |
| 2 | A greeting saved “call Sam” when the [router](../backend/agent/chat/chat_request_planner.py) proposed unrelated reminder text with either boolean `true` or string `"false"`. Boolean `false` behaved correctly. | Require typed values and check the proposed action against the original request before allowing any write. |
| 1 | Replaying an explicit `/tool reminder add` after a lost response created two identical rows and four history turns. | Return the original receipt with one durable action and one turn pair. |
| 1 | At 10 a.m., “Remind me to call Sam at 5” saved 9 a.m. that morning via the [default time](../backend/agent/reminders/reminder_datetime_utils.py). | Clarify the ambiguous hour before writing. |
| 2 | Replaying the natural-language reminder from typed or phone chat kept one reminder but added another turn pair and changed “Saved” to “Moved”. | The request identity survives a retry. Two intentional requests with distinct identities remain distinct. |
| 1 | The [host pipeline](../backend/core/pipeline.py) stored a conversational response to an accepted reminder and created zero rows. Typed and reviewed phone requests each saved the right reminder. | Apply the same verified tool routing and single persistence owner across all three paths. |
| 1 | After a missing-time prompt with no useful planner output, “tomorrow at 5pm” returned a calendar lookup instead of completing the pending reminder. | Resolve the active reminder or clarify. Avoid changing domains silently. |
| 1 | “Why do people use calendar software?” entered calendar creation and returned a missing-date error. No event was saved. | Handle educational questions as conversation with no side effects. |
| 3 | An absent completion, simulated memory exhaustion and a simulated queue timeout all caused [the fallback](../backend/ai_engine.py) to be saved as a normal assistant reply. | Surface generation failure, preserve truthful history and keep deterministic tools available. |

All three provider-failure conditions still allowed the unambiguous reminder to succeed. Other controls covered time corrections, compound scheduling, cancellation before calendar mutations, rejected transcripts, isolated conversations, blocked writes, one-use approvals, evidence links and offline search failure.

## Scope and repeatability

- The [fixture](../tests/assessment/conftest.py) fixes scheduling at Monday 2030-01-07, 10 a.m. local time. Every scenario uses its own temporary workspace, SQLite database and isolated follow-up state. Independent connections check committed rows across conversations.
- Tests exercise the native FastAPI routes in process and call the host utterance pipeline with synthetic PCM. Speech recognition, synthesis, model completions, command execution and external research use controlled inputs. Temporary file actions and SQLite mutations are real. Transcript tests start with scripted text, so they cannot measure recognition quality.
- Retry tests submit the same payload and proposed `Idempotency-Key` header twice after the first commit. Native [chat](../backend/api/routes/chat.py) currently ignores that header. This simulates an uncertain response without disconnecting a real device. Host capture has no comparable request identity yet.
- Reproduce the published baseline from this checkpoint. The original assessment used a working copy of `3cff12c` with additional local work. Both runs exercised the same native Python paths.

## Existing implementation and outstanding work

| Area | Current evidence | Boundary to preserve or resolve |
| --- | --- | --- |
| Native assistant | [Chat](../backend/api/routes/chat.py) runs synchronous routing and generation, and waits for optional speech. The listener saves its own turns. Clients share React and Tauri. | Keep clients, domains and SQLite history. Compare a new handler without dual execution. Prevent duplicate persistence. Separate stopping speech from cancelling actions. |
| Inference | [Mode presets](../backend/ai_engine.py) change generation settings. [The router](../backend/llm/runtime_router.py) selects a global llama.cpp or Ollama backend. | Verify actual model and context fit, low-capacity behavior, streaming, cancellation and queueing on each host. |
| Access and retention | Native approval, chat and audio paths lack device authentication. The default bind is all interfaces. The earlier review counted 99 generated WAV files. | Address native device authentication, revocation and audio expiration before wider access. No personal recordings were used or removed. |
| Operations | The current CI runs Python and frontend checks. ADAM-PC remains the development workstation. | Keep Windows and locked Tauri verification in the maintenance backlog. Qualify ADAM-GPU deployment and recovery separately. |

Optional integrations remain a separate workstream. Qualify conversation-only access, request receipts, restart recovery, queued approvals and publication policy independently before rollout.

## Handoff to Phase 1

Start with the [qualification plan](local-model-strategy.md#qualification-plan). Keep these deterministic checks as a control and run a separate, authorized model evaluation against equivalent inputs in a disposable store. Record actual model output before any side effects. Prioritize the cases that caused unintended writes and compare quality before promoting a faster model.

**Unmeasured** — live inference, microphone and speaker quality, device and VPN behavior, actual queue delays, cold and warm latency, peak RAM and VRAM, and performance under competing GPU work. No ADAM-GPU connection, model loading, external provider call or hardware benchmark was needed for this assessment. Use the [measurement checklist](roadmap.md#evaluation) when the hardware is available.
