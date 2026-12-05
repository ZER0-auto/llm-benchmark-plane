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
| **M0** | Fable 5.2 | 1.532 | 1.425 | 1.612 | 1.345 | — |
| **M0** | GPT-6.2 Astra | 1.515 | 1.489 | 1.535 | 1.469 | — |
| **M0** | GPT-6 Astra | 1.403 | 1.348 | 1.444 | 1.307 | — |
| **M0** | Opus 5.5 | 1.384 | 1.330 | 1.424 | 1.289 | — |
| **M0** | GPT-6.2 Sol | 1.341 | 1.343 | 1.340 | 1.344 | — |
| **M0** | GPT-6.1 Sol | 1.331 | 1.276 | 1.372 | 1.234 | — |
| **M0** | Fable 5.1 | 1.301 | 1.184 | 1.388 | 1.097 | — |
| **M0** | Sonnet 5.5 | 1.291 | 1.210 | 1.351 | 1.149 | — |
| **M0** | Gemini 4 Carbon | 1.277 | 1.256 | 1.293 | 1.240 | — |
| **M0** | Gemini 4 Argon | 1.270 | 1.187 | 1.332 | 1.124 | — |
| **M1** | Gemini 4 Hydrogen | 1.137 | 1.131 | 1.142 | 1.126 | google-ai-studio(task) |
| **M1** | GPT-6.1 Terra | 1.078 | 1.064 | 1.088 | 1.053 | — |
| **M1** | Qwen4-Max | 1.058 | 1.064 | 1.054 | 1.069 | chutes(task) |
| **M1** | GPT-6 Sol | 1.123 | 1.056 | 1.174 | 1.005 | — |
| **M1** | Kimi-K3.1-Pro | 1.105 | 1.045 | 1.150 | 1.000 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | GPT-5.6 Sol | 1.125 | 1.034 | 1.193 | 0.966 | — |
| **M1** | Opus 5 | 1.173 | 1.013 | 1.293 | 0.893 | — |
| **M1** | Fable 5 | 1.182 | 1.005 | 1.316 | 0.871 | — |
| **M1** | MiniMax-M4 | 1.006 | 1.002 | 1.009 | 0.999 | — |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), ovh(burst) |
| **M1** | Muse Wonder 1.0 | 1.011 | 0.962 | 1.047 | 0.925 | — |

### M1 / M2 长任务免费渠道（共 35 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.126 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.069 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.000 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017-TEE` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M2** | MiniMax-M3.1-Flash | `nvidia` | `minimaxai/minimax-m3.1-flash` | 0.672 |
| **M2** | MiniMax-M3.1-Flash | `routeway` | `minimax-m3.1-flash:free` | 0.672 |
| **M2** | MiniMax-M3.1-Flash | `sambanova` | `MiniMax-M3.1-Flash` | 0.672 |
| **M2** | Kimi-K3 | `chutes` | `moonshotai/Kimi-K3-TEE` | 0.588 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.703 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.699 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.699 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.699 |
| **M2** | Gemini 3.8 Flash | `google-ai-studio` | `gemini-3.8-flash` | 0.646 |
| **M2** | MiMo-V2.6-Flash | `amd-token-factory` | `MiMo-V2.6-Flash` | 0.604 |
| **M2** | MiMo-V2.6-Flash | `opencode` | `mimo-v2.6-flash-free` | 0.604 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.587 |
| **M2** | DeepSeek V4 Pro 0813 | `chutes` | `deepseek-ai/DeepSeek-V4-Pro-0813` | 0.627 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
