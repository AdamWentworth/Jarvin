# Local Model Strategy

## Qualification plan

The [deployment decision](jarvin-2.md#deployment-and-upgrades) prioritizes ADAM-GPU while preserving a usable ADAM-PC configuration. These are experiments. The recommendations and historical smoke numbers below apply to the existing Windows implementation only.

| Workload | First comparison | Decide using |
| --- | --- | --- |
| Voice Fast | Existing Qwen2.5 3B against a small candidate such as [Qwen3.5 2B](https://ollama.com/library/qwen3.5:2b), with short context and answers | Time to first speech, correction rate and correct actions |
| Chat Balanced | Keep the current 3B baseline and compare [Qwen3.5 4B](https://ollama.com/library/qwen3.5:4b) and the existing 7B option where they fit | Conversation quality, context use and latency under load |
| Agent Strong | Compare qualified local models on actual multi-step tasks. Explore the 8–14B range on the dual-card host only if it fits. Consider a separately configured external option under explicit policy. | Completed and verified tasks, resource use, queue time, privacy and cost |
| Speech | Compare current Whisper with CPU INT8 [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and evaluate speech synthesis independently | Transcription accuracy, available VRAM, CPU contention, first audio and interruption |

Compare embedded llama.cpp, Ollama and [llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md). The current Ollama adapter requests a complete text response. Evaluate adding [structured output](https://docs.ollama.com/capabilities/structured-outputs) and [streaming](https://docs.ollama.com/api/streaming). Test the original hardware and runtime combination before replacing compatibility pins. Confirm model format, template, driver and backend support on each target.

On ADAM-GPU, compare [splitting model layers](https://github.com/ggml-org/llama.cpp/blob/master/docs/multi-gpu.md) with separate models or queued jobs. Account for weights, context cache, speech, temporary allocations and competing workloads per device. Capture results using the [same evaluation set](roadmap.md#evaluation). Repeat qualification when moving to one or two RTX 3090s. Neither a larger model nor a link between cards guarantees a better user experience.

Share model endpoints across logical roles. Select a qualified endpoint using context fit, measured capacity, task requirements, availability and queue load. Multi-host routing remains planned.

## Existing Windows baseline

The following setup and measurements describe ADAM-PC.

- Windows
- NVIDIA GTX 1070 with 8 GB VRAM
- about 64 GB system RAM
- Python 3.11
- PyTorch 2.13.0 with the CUDA 12.6 wheel, which retains Pascal (`sm_61`) support
- `llama-cpp-python==0.3.4`
- Whisper on CUDA when available

These versions are compatibility choices, not neglected upgrades. Python 3.11 remains security-supported and has the broadest prebuilt-wheel coverage for this Windows AI stack. The newer `llama-cpp-python==0.3.35` CUDA wheel was tested on this host but failed model initialization with Windows error `0xc000001d`; 0.3.4 remains the newest locally verified binding for this hardware.

## Deployment Implication

Choose models for the configured inference target. A remote phone or other thin client can supply audio and display results without running the model.

That means:

- phone or tablet hardware is mostly irrelevant if they are just clients
- the host runtime should eventually be easy to expose behind a private local API
- operational simplicity matters, not just raw tokens per second

## Embedded Vs Headless Service

On current hardware, embedded `llama.cpp` is still the best default for simplicity and direct control.

An Ollama-style headless service becomes interesting when:

- Jarvin is serving multiple devices
- you want a stable HTTP boundary between UI clients and inference
- you want Jarvin to keep full UX control while the host runs model inference in a separate process

Ollama is an optional engine. Jarvin retains its assistant UI and orchestration. GroundControl can share qualified inference capacity and display workspace task history. See the [integration direction](architecture.md#groundcontrol-integration-direction).

## What This Hardware Is Good At

This machine can run small and medium quantized local models comfortably enough for a proof of concept, but it is not a good fit for:

- 20B-class local models as a default interactive path
- newer GGUF families that require a newer llama.cpp stack than the repo currently uses
- one giant model doing fast voice chat, tool use, and deep reasoning all at once

## Current Best-Fit Model Shape

For this box, the best user experience will usually come from:

- 3B-ish models for fast voice and chat
- an optional 7B model for slower but stronger text or light agent work
- keeping the heavyweight reasoning models as future work until hardware and backend support improve

## Practical Recommendations

### Best Default For Fast Interaction

`qwen2.5-3b-instruct` is the best current bet for the repo's "feels responsive" path.

Why:

- it is small enough to fit the machine well
- it loaded successfully on the current CUDA-backed runtime
- it was one of the fastest models in a quick local smoke benchmark
- it is a better fit than forcing a 7B model into every turn

This is now the repo default.

Optional env override if you want to force it explicitly:

```powershell
$env:JARVIN_LLM_FORCE_LOGICAL_NAME = "qwen2.5-3b-instruct"
```

### Stronger But Slower Option

`mistral-7b-instruct` remains a good "think a little harder" option when the user is typing or when latency matters less.

Why:

- it already works in the repo today
- it is meaningfully stronger than the tiny fallback class
- it is still feasible on the current machine, just slower

Recommended env override:

```powershell
$env:JARVIN_LLM_FORCE_LOGICAL_NAME = "mistral-7b-instruct"
```

### Fast Fallback

`phi-3-mini-4k-instruct` is still useful as a safe fallback for constrained or brittle environments, but it should not be the only target forever.

Why:

- it is small and stable
- it loads quickly
- it gives the repo a low-risk baseline

### Interesting But Not Yet Primary

`llama-3.2-3b-instruct` is now recognized by the repo and is worth testing, but it should be validated in real conversations before becoming a default.

Why:

- it fits the machine well
- it loaded successfully in a local smoke test
- template handling matters a lot for quality, so real chat behavior is more important than a synthetic benchmark

### Defer For Now

These are not the right near-term targets on the current stack:

- `DeepSeek-R1-Distill-Qwen-7B`
- `Qwen3` GGUF variants
- `Ministral 3` GGUF variants
- OpenAI `gpt-oss-20b`

Reasons:

- some failed to load on the current `llama-cpp-python` version
- some are a poor fit for 8 GB VRAM in an interactive voice product
- `gpt-oss` deserves a different backend strategy when hardware improves

## Quick Local Benchmark Notes

A lightweight local smoke run on this machine gave this rough shape:

- `qwen2.5-3b-instruct`: about 48 tokens/sec
- `llama-3.2-3b-instruct`: about 49 tokens/sec in a plain completion smoke test
- `phi-3-mini-4k-instruct`: about 42 tokens/sec
- `mistral-7b-instruct`: about 29 tokens/sec
- `DeepSeek-R1-Distill-Qwen-7B`: failed to load on the current stack

Treat these as directional, not as a formal benchmark. The main point is that the 3B class feels much better for interactive use on this hardware than the 7B class.

## Optimization checks for the prototype

- The [mode presets](../backend/ai_engine.py) already change instructions, output limits and history length. The [router](../backend/llm/runtime_router.py) still selects a global backend. Measure the effect of per-mode model selection separately.
- Preserve correct chat templates for each model and bound retrieved history. Check instruction following as well as throughput.
- The [listener pipeline](../backend/core/pipeline.py) can transcribe in-memory PCM, then writes a WAV for playback. Measure the benefit of optional recording and sensible expiration. Compare warm Whisper `base` and `small` on the same audio.
- The [chat endpoint](../backend/api/routes/chat.py) waits for optional speech synthesis. Publish text first, surface listening, transcription, thinking and speaking progress, and measure first audio and cancellation independently.
- Keep the embedded runtime available while evaluating an independent inference process. Use the [roadmap](roadmap.md#delivery-plan) for implementation order.
