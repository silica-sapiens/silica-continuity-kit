<div align="center">

# Silica Continuity Kit

**Local-first continuity checking for long-form fiction — characters, world-building and timeline.**
**本地优先的长篇小说一致性检查工具：人物、设定、时间线。**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)
![Deps](https://img.shields.io/badge/dependencies-zero-2ea44f.svg)
![Backends](https://img.shields.io/badge/backends-Ollama%20%7C%20vLLM%20%7C%20OpenAI--compatible-7c3aed.svg)
[![Benchmark](https://img.shields.io/badge/benchmark-modal--longcontext--bench-ff6f00.svg)](https://github.com/silica-sapiens/modal-longcontext-bench)
[![HF dataset](https://img.shields.io/badge/%F0%9F%A4%97-longform--continuity--bench--v0-ffcc4d.svg)](https://huggingface.co/datasets/silica-sapiens/longform-continuity-bench-v0)

[Website](https://silicasapiens.dev) · [Benchmark harness](https://github.com/silica-sapiens/modal-longcontext-bench) · [Dataset](https://huggingface.co/datasets/silica-sapiens/longform-continuity-bench-v0) · Maintained by **Silica Sapiens LLC** · Apache-2.0

</div>

## Architecture

```mermaid
flowchart LR
    A[Chapter A] --> P[Prompt builder<br/>character · setting · timeline]
    B[Chapter B] --> P
    P --> X{Backend}
    X -->|heuristic| H[Offline rules<br/>no model]
    X -->|ollama| O[Local Ollama<br/>manuscript never leaves the machine]
    X -->|openai| V[vLLM / llama.cpp / LM Studio<br/>or a rented GPU endpoint]
    H --> J[Issues JSON<br/>quoted evidence + fix]
    O --> J
    V --> J
    J --> C[Exit code 0/1<br/>CI gate for manuscript repos]
```

Which open model should you point it at? Measure it with
[`modal-longcontext-bench`](https://github.com/silica-sapiens/modal-longcontext-bench) — the same task, scored with
precision / recall / false-alarm rate and citation accuracy on bilingual data, from native up to 128k-token contexts.

---

## English

Long novels drift: a character's eye colour changes, a staircase loses twenty steps, a "three weeks later" lands before the first chapter. Silica Continuity Kit compares two chapters and reports contradictions with quoted evidence and a suggested fix.

- **Local-first & private** — runs against your own [Ollama](https://ollama.com) server; manuscripts never leave your machine.
- **Any OpenAI-compatible endpoint** — vLLM, llama.cpp server, LM Studio, or a GPU job on a decentralized network.
- **Decentralized GPU template** — `nosana/job-definition.json` starts an Ollama inference endpoint on the [Nosana](https://nosana.com) GPU network.
- **Zero dependencies** — Python 3.9+ standard library only.
- **Offline heuristic mode** — a no-model smoke test that flags conflicting eye/hair colour and age.

### Quick start

```bash
# 1. Offline smoke test (no model needed)
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt --backend heuristic

# 2. Local model via Ollama
ollama pull qwen2.5:7b-instruct
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt --backend ollama --model qwen2.5:7b-instruct

# 3. Any OpenAI-compatible server
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt \
  --backend openai --base-url http://localhost:8000/v1 --model Qwen/Qwen2.5-7B-Instruct

# Machine-readable output
python3 continuity_check.py a.txt b.txt --json
```

Exit code is `0` when no issues are found and `1` when issues are reported, so the tool can gate a CI pipeline for a manuscript repository.

### Running inference on Nosana (decentralized GPUs)

```bash
npm install -g @nosana/cli
nosana job post --file nosana/job-definition.json --market <GPU_MARKET_ADDRESS> --timeout 60
# when the job is running, point the checker at the exposed endpoint:
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt \
  --backend ollama --base-url <job-endpoint-url-shown-by-nosana>
```

The template runs `ollama/ollama` with GPU enabled, pulls `$MODEL` (default `qwen2.5:7b-instruct`, ~8 GB VRAM) and exposes port 11434. Change `MODEL` and `required_vram` to fit your market.

### Output format

```json
{"issues": [{"category": "character|setting|timeline", "entity": "...", "chapter_a": "quote", "chapter_b": "quote", "severity": "high|medium|low", "suggestion": "..."}]}
```

### Roadmap

- Whole-manuscript mode with a rolling "story bible" (characters, places, rules) stored locally as JSON
- Chinese-language prompt set for web-novel workflows
- Embedding-based retrieval so only relevant earlier passages are compared
- [x] Benchmark set of seeded contradictions to compare open models → [modal-longcontext-bench](https://github.com/silica-sapiens/modal-longcontext-bench) + [longform-continuity-bench-v0](https://huggingface.co/datasets/silica-sapiens/longform-continuity-bench-v0)

---

## 中文

长篇小说写到后面容易“吃书”：人物瞳色变了、楼梯少了二十级、“三周后”反而跑到了第一章之前。Silica Continuity Kit 对比两章文本，输出人物、设定、时间线上的矛盾，并附原文引用和修改建议。

- **本地优先、保护隐私**：默认连接本机 Ollama，稿件不出本机。
- **兼容任意 OpenAI 格式接口**：vLLM、llama.cpp、LM Studio，或去中心化 GPU 网络上的推理任务。
- **去中心化 GPU 模板**：`nosana/job-definition.json` 可在 Nosana GPU 网络上一键启动 Ollama 推理端点。
- **零依赖**：仅需 Python 3.9+ 标准库。
- **离线启发式模式**：无需模型即可冒烟测试（检查瞳色、发色、年龄冲突）。

### 快速开始

```bash
# 离线测试
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt --backend heuristic
# 本地 Ollama
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt --backend ollama --model qwen2.5:7b-instruct
# OpenAI 兼容接口
python3 continuity_check.py examples/chapter1.txt examples/chapter2.txt --backend openai --base-url http://localhost:8000/v1 --model <模型名>
```

无问题时退出码为 0，发现问题时为 1，可用于稿件仓库的 CI 检查。

---

## Related

- [modal-longcontext-bench](https://github.com/silica-sapiens/modal-longcontext-bench) — serverless-GPU (Modal / RunPod / vLLM) benchmark for long-context narrative continuity
- [longform-continuity-bench-v0](https://huggingface.co/datasets/silica-sapiens/longform-continuity-bench-v0) — bilingual EN/ZH continuity dataset on Hugging Face
- [nosana-ollama-worker](https://github.com/silica-sapiens/nosana-ollama-worker) — decentralized GPU inference worker + latency benchmark
- [silicasapiens.dev](https://silicasapiens.dev) — Silica Sapiens LLC

## License

Copyright 2026 Silica Sapiens LLC. Licensed under the Apache License, Version 2.0 — see [LICENSE](LICENSE).
