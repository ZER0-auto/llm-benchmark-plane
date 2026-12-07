# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

**[打开在线交互版（悬停三轴连线 · 搜索 · 排序 · 免费筛选）](https://zer0-auto.github.io/llm-benchmark-plane/)**

[![LLM 能力分档（点击打开在线交互版）](out/benchmark_re.svg)](https://zer0-auto.github.io/llm-benchmark-plane/)

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1017 = 1.000` 为基准，在 R（8 源）与 E（12 源）池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.226`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 0.925`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.554`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.429 ≤ E < 0.554`）：简单格式化、摘要与兜底
- **M4**（`E < 0.429`）：非必要不考虑

<!-- AUTO-TABLE-START -->

### M0 / M1 速查表

| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **M0** | Fable 5.2 | 1.555 | 1.482 | 1.610 | 1.428 | — |
| **M0** | Gemini 4 Neon | 1.547 | 1.466 | 1.608 | 1.405 | — |
| **M0** | GPT-6.2 Astra | 1.533 | 1.462 | 1.586 | 1.409 | — |
| **M0** | GPT-6 Astra | 1.474 | 1.388 | 1.538 | 1.324 | — |
| **M0** | GPT-6 Astra [medium] | 1.474 | 1.388 | 1.538 | 1.324 | — |
| **M0** | Gemini 4 Carbon | 1.471 | 1.382 | 1.538 | 1.316 | — |
| **M0** | GPT-6.2 Sol | 1.411 | 1.323 | 1.476 | 1.258 | — |
| **M0** | Opus 5.5 | 1.398 | 1.320 | 1.456 | 1.262 | — |
| **M0** | GPT-6.1 Sol | 1.396 | 1.289 | 1.477 | 1.208 | — |
| **M1** | Fable 5.1 | 1.295 | 1.213 | 1.357 | 1.151 | — |
| **M1** | Gemini 4 Argon | 1.297 | 1.212 | 1.361 | 1.148 | — |
| **M1** | Sonnet 5.5 | 1.262 | 1.209 | 1.302 | 1.170 | — |
| **M1** | Gemini 4 Hydrogen | 1.290 | 1.197 | 1.360 | 1.127 | google-ai-studio(task) |
| **M1** | GPT-6.1 Terra | 1.231 | 1.145 | 1.296 | 1.081 | — |
| **M1** | Fable 5.2 [medium] | — | 1.143 | — | 1.143 | — |
| **M1** | Muse Wonder Full | — | 1.126 | — | 1.126 | — |
| **M1** | GPT-6 Sol | 1.214 | 1.124 | 1.282 | 1.056 | — |
| **M1** | Opus 5 | 1.201 | 1.081 | 1.290 | 0.992 | — |
| **M1** | MiniMax-M4 | 1.045 | 1.060 | 1.034 | 1.071 | — |
| **M1** | Gemini 4 Carbon [medium] | 1.201 | 1.056 | 1.310 | 0.946 | — |
| **M1** | GPT-5.6 Sol | 1.167 | 1.053 | 1.253 | 0.968 | — |
| **M1** | Fable 5 | 1.180 | 1.048 | 1.279 | 0.948 | — |
| **M1** | Muse Wonder 1.0 | 1.096 | 1.026 | 1.149 | 0.973 | — |
| **M1** | Kimi-K3.1-Pro | 1.059 | 1.011 | 1.096 | 0.975 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), ovh(burst) |
| **M1** | Qwen4-Max | 0.994 | 0.972 | 1.010 | 0.955 | chutes(task) |
| **M1** | GPT-6.1 Terra [medium] | — | 0.972 | — | 0.972 | — |
| **M1** | GPT-6.1 Sol [medium] | — | 0.971 | — | 0.971 | — |
| **M1** | Muse Ember | 0.935 | 0.951 | 0.922 | 0.964 | — |
| **M1** | Amazon Ergo | 0.926 | 0.950 | 0.907 | 0.968 | chutes(task), huggingface(burst) |
| **M1** | Hy4 | — | 0.942 | — | 0.942 | huggingface(burst) |

### M1 / M2 长任务免费渠道（共 58 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.127 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 0.975 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 0.975 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 0.955 |
| **M1** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 0.968 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.776 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.799 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-2.4t-a95b` | 0.799 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-2.4T-A95B` | 0.799 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-Max-0902` | 0.799 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.809 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.809 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.809 |
| **M2** | DeepSeek V4 Pro 0813 | `chutes` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.776 |
| **M2** | DeepSeek V4 Pro 0813 | `modelscope` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.776 |
| **M2** | MiniMax-M3.1-Flash | `nvidia` | `minimaxai/minimax-m3.1-flash` | 0.789 |
| **M2** | MiniMax-M3.1-Flash | `routeway` | `minimax-m3.1-flash:free` | 0.789 |
| **M2** | MiniMax-M3.1-Flash | `sambanova` | `MiniMax-M3.1-Flash` | 0.789 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
