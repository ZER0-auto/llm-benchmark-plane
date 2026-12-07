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
| **M0** | Fable 5.2 | 1.441 | 1.516 | 1.385 | 1.571 | — |
| **M0** | Gemini 4 Neon | 1.410 | 1.464 | 1.369 | 1.504 | — |
| **M0** | Fable 5.2 [medium] | 1.392 | 1.400 | 1.385 | 1.407 | — |
| **M0** | GPT-6.2 Astra | 1.391 | 1.447 | 1.348 | 1.490 | — |
| **M0** | Gemini 4 Carbon | 1.361 | 1.393 | 1.337 | 1.417 | — |
| **M0** | GPT-6 Astra | 1.332 | 1.355 | 1.315 | 1.372 | — |
| **M0** | Gemini 4 Carbon [medium] | 1.307 | 1.275 | 1.332 | 1.251 | — |
| **M0** | Opus 5.5 | 1.304 | 1.351 | 1.270 | 1.386 | — |
| **M0** | GPT-6.2 Sol | 1.288 | 1.312 | 1.271 | 1.329 | — |
| **M0** | GPT-6 Astra [medium] | 1.279 | 1.262 | 1.292 | 1.249 | — |
| **M0** | GPT-6.1 Sol | 1.276 | 1.251 | 1.294 | 1.233 | — |
| **M1** | Fable 5.1 | 1.237 | 1.244 | 1.233 | 1.248 | — |
| **M1** | Sonnet 5.5 | 1.201 | 1.244 | 1.169 | 1.277 | — |
| **M1** | Gemini 4 Hydrogen | 1.236 | 1.238 | 1.235 | 1.239 | google-ai-studio(task) |
| **M1** | Gemini 4 Argon | 1.222 | 1.224 | 1.220 | 1.225 | — |
| **M1** | Gemini 4 Argon [medium] | 1.220 | 1.220 | 1.220 | 1.220 | — |
| **M1** | GPT-6.1 Terra | 1.160 | 1.151 | 1.167 | 1.144 | — |
| **M1** | Opus 5 | 1.160 | 1.143 | 1.174 | 1.129 | — |
| **M1** | Muse Wonder Full | 1.196 | 1.127 | 1.248 | 1.075 | — |
| **M1** | GPT-6 Sol | 1.138 | 1.121 | 1.151 | 1.108 | — |
| **M1** | MiniMax-M4 | 1.067 | 1.095 | 1.046 | 1.115 | — |
| **M1** | Qwen4-Max | 1.050 | 1.080 | 1.027 | 1.103 | chutes(task) |
| **M1** | GPT-6.1 Sol [medium] | 1.064 | 1.078 | 1.054 | 1.088 | — |
| **M1** | Fable 5 | 1.121 | 1.075 | 1.155 | 1.040 | — |
| **M1** | Mythos 5 | 1.038 | 1.058 | 1.022 | 1.074 | — |
| **M1** | GPT-6.1 Terra [medium] | — | 1.052 | — | 1.052 | — |
| **M1** | Kimi-K3.1-Pro | 1.052 | 1.040 | 1.061 | 1.031 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | Muse Wonder 1.0 | 1.072 | 1.030 | 1.103 | 0.999 | — |
| **M1** | GPT-5.6 Sol | 1.086 | 1.028 | 1.129 | 0.985 | — |
| **M1** | Sakana Fugu-Ultra | 1.006 | 1.022 | 0.994 | 1.034 | — |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), ovh(burst) |
| **M1** | SWE-2 | — | 0.995 | — | 0.995 | — |
| **M1** | ERNIE-5.5-Flash-Preview | 0.917 | 0.988 | 0.863 | 1.041 | aihubmix(burst), kilo(task), openrouter(burst) |
| **M1** | Hy4 | — | 0.986 | — | 0.986 | huggingface(burst) |
| **M1** | Copilot Fusion | — | 0.984 | — | 0.984 | — |
| **M1** | Amazon Ergo | 0.941 | 0.977 | 0.914 | 1.005 | chutes(task), huggingface(burst) |
| **M1** | GLM-5.4 | 0.958 | 0.961 | 0.957 | 0.963 | aihubmix(burst) |
| **M1** | Ling-3.1-flash | 0.919 | 0.956 | 0.891 | 0.984 | requesty(task) |

### M1 / M2 长任务免费渠道（共 46 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.239 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.103 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.031 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.031 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | ERNIE-5.5-Flash-Preview | `kilo` | `baidu/ernie-5.5-flash-preview:free` | 1.041 |
| **M1** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 1.005 |
| **M1** | Ling-3.1-flash | `requesty` | `novita/ling-3.1-flash` | 0.984 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.859 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.859 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.859 |
| **M2** | Kimi-K3 | `chutes` | `moonshotai/Kimi-K3-TEE` | 0.814 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.804 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.800 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-2.4t-a95b` | 0.800 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-2.4T-A95B` | 0.800 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-Max-0902` | 0.800 |
| **M2** | DeepSeek V4.1 Flash | `alibaba-model-studio` | `deepseek-v4.1-flash` | 0.798 |
| **M2** | DeepSeek V4.1 Flash | `amd-token-factory` | `DeepSeek-V4.1-Flash` | 0.798 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
