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
| **M0** | Gemini 4 Neon | 1.479 | 1.463 | 1.491 | 1.451 | — |
| **M0** | Fable 5.2 | 1.476 | 1.459 | 1.489 | 1.447 | — |
| **M0** | Fable 5.2 [medium] | 1.476 | 1.459 | 1.489 | 1.447 | — |
| **M0** | GPT-6.2 Astra | 1.435 | 1.426 | 1.441 | 1.420 | — |
| **M0** | Gemini 4 Carbon | 1.408 | 1.386 | 1.424 | 1.370 | — |
| **M0** | GPT-6 Astra | 1.374 | 1.334 | 1.404 | 1.304 | — |
| **M0** | Opus 5.5 | 1.337 | 1.323 | 1.347 | 1.313 | — |
| **M0** | GPT-6 Astra [medium] | 1.336 | 1.309 | 1.356 | 1.289 | — |
| **M0** | GPT-6.2 Sol | 1.332 | 1.304 | 1.353 | 1.283 | — |
| **M0** | Gemini 4 Carbon [medium] | 1.326 | 1.227 | 1.400 | 1.153 | — |
| **M0** | GPT-6.1 Sol | 1.314 | 1.246 | 1.366 | 1.195 | — |
| **M0** | Gemini 4 Hydrogen | 1.268 | 1.243 | 1.287 | 1.224 | google-ai-studio(task) |
| **M0** | Fable 5.1 | 1.263 | 1.226 | 1.291 | 1.197 | — |
| **M0** | Gemini 4 Argon | 1.250 | 1.210 | 1.280 | 1.180 | — |
| **M0** | Gemini 4 Argon [medium] | 1.248 | 1.207 | 1.280 | 1.175 | — |
| **M0** | Sonnet 5.5 | 1.221 | 1.222 | 1.220 | 1.222 | — |
| **M0** | Opus 5 | 1.188 | 1.138 | 1.225 | 1.101 | — |
| **M0** | GPT-6.1 Terra | 1.185 | 1.143 | 1.216 | 1.111 | — |
| **M0** | GPT-6 Sol | 1.181 | 1.135 | 1.216 | 1.100 | — |
| **M0** | Fable 5 | 1.159 | 1.080 | 1.219 | 1.020 | — |
| **M0** | Muse Wonder Full | 1.139 | 1.089 | 1.177 | 1.051 | — |
| **M0** | GPT-5.6 Sol | 1.126 | 1.044 | 1.187 | 0.983 | — |
| **M1** | Copilot Fusion | — | 1.535 | — | 1.535 | — |
| **M1** | SWE-2.1 | — | 1.498 | — | 1.498 | — |
| **M1** | Qwen4-Max | 1.048 | 1.084 | 1.022 | 1.110 | chutes(task) |
| **M1** | MiniMax-M4 | 1.052 | 1.073 | 1.037 | 1.088 | — |
| **M1** | SWE-2 | — | 1.037 | — | 1.037 | — |
| **M1** | Muse Wonder 1.0 | 1.088 | 1.032 | 1.129 | 0.991 | — |
| **M1** | Kimi-K3.1-Pro | 1.053 | 1.024 | 1.074 | 1.003 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | GPT-6.1 Terra [medium] | — | 1.011 | — | 1.011 | — |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), ovh(burst) |
| **M1** | Hy4 | — | 1.000 | — | 1.000 | huggingface(burst) |
| **M1** | GPT-6.1 Sol [medium] | 0.991 | 1.000 | 0.985 | 1.006 | — |
| **M1** | Amazon Ergo | 0.968 | 0.996 | 0.947 | 1.017 | chutes(task), huggingface(burst) |
| **M1** | Mythos 5 | 1.003 | 0.995 | 1.010 | 0.989 | — |
| **M1** | ERNIE-5.5-Flash-Preview | 0.896 | 0.986 | 0.828 | 1.054 | aihubmix(burst), kilo(task), openrouter(burst) |
| **M1** | SWE-2 Flash | — | 0.971 | — | 0.971 | — |
| **M1** | GLM-5.4 | 0.939 | 0.949 | 0.931 | 0.957 | aihubmix(burst) |
| **M1** | Muse Ember | 0.939 | 0.948 | 0.933 | 0.955 | — |
| **M1** | Step 5 | 0.925 | 0.929 | 0.922 | 0.932 | — |
| **M1** | Haiku 5.5 | 0.928 | 0.926 | 0.929 | 0.924 | — |
| **M1** | GPT-5.6 Cyber | — | 0.919 | — | 0.919 | — |
| **M1** | Grok 4.7 | 0.874 | 0.907 | 0.850 | 0.931 | — |
| **M1** | Ember-1 | — | 0.901 | — | 0.901 | — |

### M1 / M2 长任务免费渠道（共 50 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.110 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.003 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.003 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 1.017 |
| **M1** | ERNIE-5.5-Flash-Preview | `kilo` | `baidu/ernie-5.5-flash-preview:free` | 1.054 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.867 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.867 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.867 |
| **M2** | Kimi-K3 | `chutes` | `moonshotai/Kimi-K3-TEE` | 0.828 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.810 |
| **M2** | DeepSeek V4 Pro 0813 | `chutes` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.805 |
| **M2** | DeepSeek V4 Pro 0813 | `modelscope` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.805 |
| **M2** | Ling-3.1-flash | `requesty` | `novita/ling-3.1-flash` | 0.843 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.791 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-2.4t-a95b` | 0.791 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-2.4T-A95B` | 0.791 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-Max-0902` | 0.791 |
| **M2** | DeepSeek V4.1 Flash | `alibaba-model-studio` | `deepseek-v4.1-flash` | 0.791 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
