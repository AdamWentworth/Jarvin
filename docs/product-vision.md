# Jarvin Product Vision

## What Jarvin Is

Jarvin is meant to become a local-first personal AI assistant that can be used in more than one mode:

- voice conversation
- typed chat
- agent / task-execution mode
- mixed mode where replies can be shown as text, spoken aloud, or both
- remote client usage where a phone can act as the microphone, speaker, and UI for the host machine

The long-term goal is closer to "my own Codex that can speak" than to "a single chatbot with a microphone attached."

## Current Positioning

Jarvin is a research prototype. On the current 8 GB GPU, its small local models are suitable for conversation, intent proposals, and experimentation—not unsupervised control of personal state.

For managed domains such as calendar, reminders, weather, and host actions, a response only counts as successful when deterministic code performs or verifies the operation. If no constrained planner accepts the request, Jarvin must fail closed and say that nothing happened instead of allowing the language model to narrate success.

## Product Principles

- Local-first by default: regular inference should stay on-device.
- Mode-aware, not one-size-fits-all: fast voice turns and deep agent work have different latency and model needs.
- Safe execution boundaries: agent abilities should be explicit and toggleable, not always-on.
- Verifiable outcomes over confident prose: model claims never substitute for tool results.
- Text remains first-class: every voice interaction should still have a text representation for review, editing, and debugging.
- Spoken output is optional: TTS should be a presentation layer, not a requirement for every reply.
- The main host matters more than the clients: Jarvin should eventually be able to run on one trusted machine while lighter devices connect to it privately.

## Target Interaction Modes

### Voice Fast

Use when the user wants natural back-and-forth speech.

Success looks like:

- low latency after the user stops speaking
- short spoken answers by default
- graceful interruption and restart behavior
- minimal tool use unless explicitly requested
- works both locally and from a remote phone client over VPN

### Chat Balanced

Use when the user is typing or when voice latency matters less.

Success looks like:

- better reasoning than the fastest voice mode
- richer context from recent conversation and user profile
- text-first UX with optional TTS playback

### Agent Strong

Use when the user wants Jarvin to plan, edit files, run commands, browse, or complete tasks.

Success looks like:

- stronger reasoning and instruction following
- longer responses when needed
- explicit tool gating, logs, and confirmation points
- less emphasis on immediate spoken latency

## Design Consequences

- The repo should support multiple LLM backends and multiple local models.
- Model choice should be configurable per mode instead of being treated as a single global default forever.
- ASR, LLM, and TTS settings should be profile-driven so the app can trade quality for latency deliberately.
- The UI should eventually expose mode toggles instead of hiding everything behind one pipeline.
- The app should be able to act as a private home-hosted service, with phones and other devices behaving as thin clients.

## Deployment Direction

The [Jarvin 2.0 design](jarvin-2.md) targets ADAM-GPU as the primary private host. ADAM-PC remains the development workstation and an independent lower-capacity option. The [roadmap](roadmap.md) tracks verification of the new deployment.

The intended long-term deployment shape is:

- one private coordination host runs the Jarvin backend and assistant data, planned to move to Ubuntu with two RTX 2060 Supers (8 GB each)
- configured inference targets can include that host, the main Windows machine's GTX 1070, and external providers; allocation follows measured capability and availability
- GroundControl can provide the visual project workspace and its view of task history, while Jarvin owns its conversations, accepted runs and assistant behavior
- other personal devices access Jarvin remotely over a private VPN
- a phone should be able to serve as a full remote voice client with mic input and spoken output
- client hardware should matter very little because inference stays on the host
- the service should be private-first and should not require exposing the app directly to the public internet

These integration and allocation changes were agreed on 2026-10-18 and are planned. The existing implementation is still Windows-first. The first shared workflow is repository dependency maintenance through patches, tests, a pushed branch, and CI, surfacing items that need Adam's eyes. See [the architecture boundary](architecture.md#groundcontrol-integration-direction).

This means future architecture decisions should favor:

- stable local inference backends that can be hosted behind an HTTP API
- clear authentication and trust boundaries
- support for multiple clients and sessions
- keeping heavy model/runtime dependencies on the host, not on every device
- mobile-friendly UI flows and eventually mobile-safe streaming audio transport

## Near-Term Decision Rule

On current hardware, do not optimize for a single "best overall" model. Optimize for:

1. a fast small-model path that makes voice mode feel responsive
2. a somewhat stronger local model path for typing and light agent work
3. a backend abstraction that will let the repo adopt larger models later without rewriting the whole app
