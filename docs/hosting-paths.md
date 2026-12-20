# Model hosting paths

Where the model runs and how the request reaches it. The same benchmark tasks and scoring can run against four provider routes; the first three below are the existing Claude Code-oriented paths.

## The three existing Claude Code-oriented paths

Whichever path you choose, the agent (Claude Code), the tasks, the `/swe` skill, and the scoring are identical -- only *where the model runs and how the request reaches it* changes.

```mermaid
flowchart TD
    subgraph Harness["Benchmark harness (benchmarks/)"]
        CC["Claude Code CLI<br/>(the coding agent)<br/>speaks Anthropic Messages API"]
    end

    BedrockA["Path 1<br/>Amazon Bedrock<br/>Anthropic route<br/>───────────────<br/>Claude Opus · Sonnet · Haiku"]
    Proxy["LiteLLM proxy (we run it)<br/>Anthropic ↔ OpenAI translation"]
    BedrockM["Path 2<br/>Amazon Bedrock (mantle endpoint)<br/>───────────────<br/>Kimi · Qwen · DeepSeek · Mistral …<br/>(any open-weight model on Bedrock)"]
    VLLM["Path 3<br/>EC2 GPU node · vLLM<br/>───────────────<br/>your self-hosted open-weight model"]

    CC -- "Anthropic Messages<br/>(provider: bedrock)" --> BedrockA
    CC -- "Anthropic Messages<br/>(provider: endpoint)" --> Proxy
    Proxy -- "/v1/chat/completions" --> BedrockM
    CC -- "Anthropic Messages<br/>(provider: endpoint, SSH tunnel)" --> VLLM

    classDef agent fill:#E5E7EB,stroke:#6B7280,color:#111827
    classDef proxy fill:#EDE9FE,stroke:#7C3AED,color:#3B0764
    classDef bedrock fill:#FFF3E0,stroke:#FF9900,color:#1F2937
    classDef ec2 fill:#E0F2FE,stroke:#0284C7,color:#0C4A6E
    class CC agent
    class Proxy proxy
    class BedrockA,BedrockM bedrock
    class VLLM ec2
```

| | Path 1 - Anthropic on Bedrock | Path 2 - open-weight on Bedrock (LiteLLM) | Path 3 - self-hosted on EC2 (vLLM) |
| --- | --- | --- | --- |
| **Which models** | Anthropic family (Claude Opus, Sonnet, Haiku) | Any open-weight model on Bedrock (Kimi, Qwen, DeepSeek, Mistral, GLM, …) | Any open-weight model you can serve (Qwen3-Coder, GLM, Kimi, …) |
| **Where the model runs** | Amazon Bedrock | Amazon Bedrock | Your EC2 GPU instance |
| **How Claude Code reaches it** | Directly, native Anthropic route | Through a [LiteLLM](https://github.com/BerriAI/litellm) proxy we run that translates Anthropic ↔ OpenAI | Directly to your vLLM server (over an SSH tunnel) |
| **Cost model** | Pay-per-token | Pay-per-token | Fixed hourly GPU cost |
| **Extra infrastructure** | None | The LiteLLM proxy ([one script](../benchmarks/scripts/bedrock-mantle-proxy.sh)) | An EC2 GPU node running vLLM |
| **Best for** | Benchmarking the Anthropic family | Model variety with zero infrastructure to manage | Data sovereignty, air-gapped, and high-volume workloads where fixed GPU cost beats per-token pricing |
| **Operational guide** | [Path 1](../benchmarks/docs/path-anthropic-on-bedrock.md) | [Path 2](../benchmarks/docs/path-open-weight-on-bedrock-litellm.md) | [Path 3](../benchmarks/docs/path-self-hosted-vllm.md) |

## Path 4 - NVIDIA hosted NIM API

The NVIDIA route sends requests directly to NVIDIA's hosted API at `https://integrate.api.nvidia.com/v1/chat/completions`. Unlike the three paths above, it uses OpenAI Chat Completions-compatible coding agents: **pi**, **oh-my-pi**, or the **Strands** agents. It does not require an EC2 GPU node, a LiteLLM proxy, or a local NIM container.

```mermaid
flowchart LR
    Agent["pi / oh-my-pi / Strands"] -->|"OpenAI Chat Completions"| Nvidia["NVIDIA hosted NIM API"]
    Nvidia --> Model["NVIDIA model endpoint"]
```

| | Path 4 - NVIDIA hosted NIM API |
| --- | --- |
| **Which models** | Models listed in NVIDIA's [LLM API catalogue](https://docs.api.nvidia.com/nim/reference/llm-apis); start with `nvidia/nemotron-3.5-lightning-30b-a3b`. |
| **Where the model runs** | NVIDIA-hosted API service |
| **How the agent reaches it** | OpenAI-compatible `/v1/chat/completions` API |
| **Credential** | `NVIDIA_API_KEY` environment variable |
| **Cost model** | NVIDIA currently lists a free hosted endpoint for Nemotron 3.5 Lightning; verify account limits and current terms before large runs. |
| **Extra infrastructure** | None; the harness performs an authenticated API and function-call preflight. |
| **Best for** | Testing NVIDIA-hosted reasoning and tool-calling models without managing local GPU infrastructure. |
| **Operational guide** | [NVIDIA hosted API](../benchmarks/docs/path-nvidia-api.md) |

The hosted API is not the same as self-hosting NVIDIA NIM or running vLLM on an NVIDIA GPU. The benchmark deliberately rejects Claude Code and Codex on this path because the configured endpoint is Chat Completions, not Anthropic Messages or OpenAI Responses.


The key enabler for Path 2 is the LiteLLM proxy. Claude Code speaks the [Anthropic Messages API](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-messages-api.html), which on Bedrock reaches **only** Claude/Anthropic models; the open-weight models are reachable only through Bedrock's OpenAI-compatible [`bedrock-mantle` endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/inference.html) (Chat Completions). The proxy sits between the two and translates in both directions, so **any open-weight model on Bedrock can be wired into Claude Code** without changing the agent. All 38 third-party models on `bedrock-mantle` support tool calling and streaming.


---

[< Back to the README](../README.md)
