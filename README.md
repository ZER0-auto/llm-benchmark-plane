# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

**[打开在线交互版（悬停三轴连线 · 搜索 · 排序 · 免费筛选）](https://zer0-auto.github.io/llm-benchmark-plane/)**

[![LLM 能力分档（点击打开在线交互版）](out/benchmark_re.svg)](https://zer0-auto.github.io/llm-benchmark-plane/)

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1017 = 1.000` 为基准，在 R 与 E 两个源池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.256`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 0.935`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.703`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.510 ≤ E < 0.703`）：简单格式化、摘要与兜底
- **M4**（`E < 0.510`）：非必要不考虑

<!-- AUTO-TABLE-START -->

### M0 / M1 速查表

| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **M0** | Fable 5.2 | 1.439 | 1.514 | 1.383 | 1.570 | — |
| **M0** | Gemini 4 Neon | 1.409 | 1.463 | 1.368 | 1.504 | — |
| **M0** | GPT-6.2 Astra | 1.389 | 1.447 | 1.346 | 1.490 | — |
| **M0** | Gemini 4 Carbon | 1.360 | 1.392 | 1.335 | 1.417 | — |
| **M0** | GPT-6 Astra | 1.331 | 1.356 | 1.313 | 1.374 | — |
| **M0** | Opus 5.5 | 1.303 | 1.350 | 1.268 | 1.386 | — |
| **M0** | GPT-6.2 Sol | 1.288 | 1.312 | 1.270 | 1.330 | — |
| **M0** | GPT-6.1 Sol | 1.274 | 1.250 | 1.292 | 1.233 | — |
| **M1** | Fable 5.1 | 1.237 | 1.244 | 1.231 | 1.249 | — |
| **M1** | Sonnet 5.5 | 1.200 | 1.244 | 1.167 | 1.277 | — |
| **M1** | Gemini 4 Hydrogen | 1.235 | 1.236 | 1.233 | 1.237 | google-ai-studio(task) |
| **M1** | Gemini 4 Argon | 1.221 | 1.223 | 1.219 | 1.225 | — |
| **M1** | GPT-6.1 Terra | 1.160 | 1.151 | 1.166 | 1.144 | — |
| **M1** | Opus 5 | 1.159 | 1.143 | 1.172 | 1.130 | — |
| **M1** | GPT-6 Sol | 1.139 | 1.122 | 1.152 | 1.109 | — |
| **M1** | Qwen4-Max | 1.050 | 1.080 | 1.027 | 1.103 | chutes(task) |
| **M1** | Fable 5 | 1.121 | 1.076 | 1.155 | 1.042 | — |
| **M1** | MiniMax-M4 | 1.049 | 1.069 | 1.035 | 1.083 | — |
| **M1** | Kimi-K3.1-Pro | 1.053 | 1.041 | 1.062 | 1.032 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | Muse Wonder 1.0 | 1.072 | 1.030 | 1.104 | 0.998 | — |
| **M1** | GPT-5.6 Sol | 1.086 | 1.029 | 1.129 | 0.986 | — |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), ovh(burst) |
| **M1** | Amazon Ergo | 0.949 | 0.983 | 0.923 | 1.009 | chutes(task), huggingface(burst) |
| **M1** | Muse Wonder Full | 0.845 | 0.977 | 0.746 | 1.076 | — |
| **M1** | GLM-5.4 | 0.958 | 0.959 | 0.957 | 0.960 | aihubmix(burst) |
| **M1** | Hy4 | 0.888 | 0.944 | 0.846 | 0.986 | huggingface(burst) |

### M1 / M2 长任务免费渠道（共 37 条 `task` 级，完整 85 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.237 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.103 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.032 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.032 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 1.009 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.861 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.861 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.861 |
| **M2** | Kimi-K3 | `chutes` | `moonshotai/Kimi-K3-TEE` | 0.814 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.806 |
| **M2** | DeepSeek V4.1 Flash | `alibaba-model-studio` | `deepseek-v4.1-flash` | 0.800 |
| **M2** | DeepSeek V4.1 Flash | `amd-token-factory` | `DeepSeek-V4.1-Flash` | 0.800 |
| **M2** | DeepSeek V4.1 Flash | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash` | 0.800 |
| **M2** | DeepSeek V4.1 Flash | `nvidia` | `deepseek-ai/deepseek-v4.1-flash` | 0.800 |
| **M2** | DeepSeek V4.1 Flash | `opencode` | `deepseek-v4.1-flash-free` | 0.800 |
| **M2** | DeepSeek V4.1 Flash | `routeway` | `deepseek-v4.1-flash:free` | 0.800 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.799 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-2.4t-a95b` | 0.799 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
