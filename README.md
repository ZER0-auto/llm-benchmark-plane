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
| **M0** | Fable 5.2 | 1.572 | 1.512 | 1.616 | 1.468 | — |
| **M0** | Gemini 4 Neon | 1.559 | 1.493 | 1.609 | 1.444 | — |
| **M0** | GPT-6.2 Astra | 1.551 | 1.492 | 1.596 | 1.447 | — |
| **M0** | GPT-6 Astra | 1.486 | 1.414 | 1.541 | 1.360 | — |
| **M0** | GPT-6 Astra [medium] | 1.486 | 1.414 | 1.541 | 1.360 | — |
| **M0** | Gemini 4 Carbon | 1.485 | 1.407 | 1.544 | 1.348 | — |
| **M0** | GPT-6.2 Sol | 1.421 | 1.344 | 1.479 | 1.285 | — |
| **M0** | Opus 5.5 | 1.412 | 1.342 | 1.464 | 1.289 | — |
| **M0** | GPT-6.1 Sol | 1.411 | 1.309 | 1.488 | 1.233 | — |
| **M1** | Fable 5.1 | 1.301 | 1.226 | 1.358 | 1.169 | — |
| **M1** | Gemini 4 Argon | 1.305 | 1.226 | 1.365 | 1.167 | — |
| **M1** | Sonnet 5.5 | 1.270 | 1.222 | 1.306 | 1.186 | — |
| **M1** | Gemini 4 Hydrogen | 1.299 | 1.210 | 1.365 | 1.144 | google-ai-studio(task) |
| **M1** | Fable 5.2 [medium] | — | 1.167 | — | 1.167 | — |
| **M1** | GPT-6.1 Terra | 1.242 | 1.156 | 1.306 | 1.092 | — |
| **M1** | Muse Wonder Full | — | 1.147 | — | 1.147 | — |
| **M1** | GPT-6 Sol | 1.222 | 1.134 | 1.289 | 1.067 | — |
| **M1** | Opus 5 | 1.208 | 1.090 | 1.296 | 1.001 | — |
| **M1** | MiniMax-M4 | 1.047 | 1.066 | 1.033 | 1.081 | — |
| **M1** | GPT-5.6 Sol | 1.171 | 1.058 | 1.255 | 0.974 | — |
| **M1** | Gemini 4 Carbon [medium] | 1.209 | 1.058 | 1.322 | 0.944 | — |
| **M1** | Fable 5 | 1.191 | 1.056 | 1.293 | 0.955 | — |
| **M1** | Muse Wonder 1.0 | 1.096 | 1.028 | 1.147 | 0.977 | — |
| **M1** | Kimi-K3.1-Pro | 1.058 | 1.008 | 1.094 | 0.971 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), ovh(burst) |
| **M1** | GPT-6.1 Sol [medium] | — | 0.981 | — | 0.981 | — |
| **M1** | GPT-6.1 Terra [medium] | — | 0.978 | — | 0.978 | — |
| **M1** | Qwen4-Max | 1.004 | 0.975 | 1.026 | 0.954 | chutes(task) |
| **M1** | Muse Ember | 0.930 | 0.949 | 0.916 | 0.964 | — |
| **M1** | Amazon Ergo | 0.921 | 0.946 | 0.903 | 0.964 | — |
| **M1** | Hy4 | — | 0.935 | — | 0.935 | huggingface(burst) |

### M1 / M2 长任务免费渠道（共 55 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.144 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 0.971 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 0.971 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017-TEE` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 0.954 |
| **M2** | Qwen3.8-2.4T-A95B | `alibaba-model-studio` | `qwen3.8-2.4t-a95b` | 0.850 |
| **M2** | Qwen3.8-2.4T-A95B | `chutes` | `Qwen/Qwen3.8-2.4T-A95B` | 0.850 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.772 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-Max-0902` | 0.772 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.798 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.798 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.737 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.798 |
| **M2** | DeepSeek V4 Pro 0813 | `chutes` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.755 |
| **M2** | DeepSeek V4 Pro 0813 | `modelscope` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.755 |
| **M2** | MiniMax-M3.1-Flash | `nvidia` | `minimaxai/minimax-m3.1-flash` | 0.774 |
| **M2** | MiniMax-M3.1-Flash | `routeway` | `minimax-m3.1-flash:free` | 0.774 |
| **M2** | MiniMax-M3.1-Flash | `sambanova` | `MiniMax-M3.1-Flash` | 0.774 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
