# NVIDIA hosted NIM API

This path benchmarks NVIDIA-hosted models through the NVIDIA Developer API. It does **not** start a local NVIDIA NIM container or use the self-hosted vLLM stack.

NVIDIA's hosted API is exposed at `https://integrate.api.nvidia.com` and documents `POST /v1/chat/completions` as OpenAI-compatible. See the [NVIDIA LLM API reference](https://docs.api.nvidia.com/nim/reference/llm-apis) and [Nemotron 3.5 Lightning API reference](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/apireference).

## 1. Create an API key

Create an API key through the [NVIDIA Developer portal](https://build.nvidia.com/), then export it in the shell that will run the benchmark:

```bash
export NVIDIA_API_KEY="nvapi-..."
```

The key is read from the environment. Do not put it in `runner.yaml`, commit it, pass it as a command-line argument, or include it in a log.

## 2. Choose a model

A useful first coding-agent candidate is:

| Model ID | Why test it |
|---|---|
| `nvidia/nemotron-3.5-lightning-30b-a3b` | NVIDIA currently lists a free hosted endpoint, function calling, reasoning, and a 1M-token context window. |

NVIDIA's catalogue changes over time. Treat the model ID above as a starting point, not a permanent allow-list. The end-to-end runner sends a small required-function-call probe to the exact model ID before starting benchmark tasks. A model is accepted only when credentials, model access, and tool calling all work.

The probe is a real, small API request. It may count against account limits, but it prevents spending a full benchmark on a model that is unavailable or cannot call tools.

## 3. Run the benchmark

Use an OpenAI Chat Completions-compatible agent. The recommended first run uses oh-my-pi:

```bash
cd benchmarks
uv sync
cp config/runner.example.yaml config/runner.yaml
export NVIDIA_API_KEY="nvapi-..."

./scripts/run-e2e-benchmark.sh \
  --provider nvidia \
  --agent omp \
  --model nvidia/nemotron-3.5-lightning-30b-a3b \
  --context-window 1000000 \
  --dataset dataset/hello-world.yaml \
  --yes
```

You can also use `--agent pi`, `--agent strands`, or `--agent strands-harness`. Install the optional Strands packages first:

```bash
uv sync --group strands
```

Use `--dataset dataset/mcp-gateway-registry-v2.yaml` when ready for a larger set of repository tasks. Start with the smaller dataset to verify the full flow and scoring path.

## 4. Why the agent choice matters

NVIDIA's hosted model API documents OpenAI Chat Completions. The benchmark therefore allows `pi`, `omp`, and the Strands agents on this path.

- Claude Code is not enabled because this path is not configured as an Anthropic Messages endpoint.
- Codex is not enabled because this harness's Codex runner requires the Responses API.
- Kiro manages its own provider and cannot be redirected to NVIDIA.

The config loader enforces this protocol boundary, including for direct calls to `run-swe-headless.py`.

## 5. Cost and benchmark interpretation

NVIDIA currently marks the Nemotron 3.5 Lightning hosted endpoint as free to try. The benchmark records input/output tokens, latency, turns, failures, and independently judged task quality. It does not invent a per-token price for NVIDIA models: cost remains unknown unless the selected agent/API reports it. Free-endpoint availability, quotas, and terms can change; check NVIDIA's current model page and account usage before large batches.

The benchmark judge is a separate Codex-on-Bedrock call. A successful NVIDIA generation run does not remove the judge's AWS/Codex prerequisites. Use `--skip-judge` to collect generation artifacts only, then score them in an environment where the judge is configured.

Keep `concurrency: 1` for the first run. Hosted API limits and transient errors are provider-managed; raise concurrency only after observing the actual account's rate limits and latency. Existing retry and timeout controls remain available.

## 6. Direct probe

To check a model without running a benchmark:

```bash
cd benchmarks
uv run python scripts/nvidia_api.py --model nvidia/nemotron-3.5-lightning-30b-a3b
```

The probe verifies a tool call, not just an HTTP 200 or a model appearing in a catalogue.
