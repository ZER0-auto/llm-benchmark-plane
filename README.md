# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

**[打开在线交互版（悬停三轴连线 · 搜索 · 排序 · 免费筛选）](https://zer0-auto.github.io/llm-benchmark-plane/)**

[![LLM 能力分档（点击打开在线交互版）](out/benchmark_re.svg)](https://zer0-auto.github.io/llm-benchmark-plane/)

## 免费渠道目录（L1–L4）

在线页顶部可在「模型能力分档」与「免费渠道目录」之间切换（`#models` / `#free-channels`）。目录按渠道可信度 L1–L4、接入形态（API Key / CLI 底座）、免费类型（每日重置 / 高频轮换 / 签到积分 / 一次性赠金）与模型档位筛选；前端嵌入数据硬过滤 M4，只展示 M0–M3 的免费映射，无 M0–M3 模型的渠道收拢进底部淘汰区。

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1017 = 1.000` 为基准，在 R 与 E 两个源池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.255`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 1.010`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.892`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.591 ≤ E < 0.892`）：简单格式化、摘要与兜底
- **M4**（`E < 0.591`）：非必要不考虑

<!-- AUTO-TABLE-START -->

### M0 / M1 速查表

| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **M0** | Fable 5.2 | 1.440 | 1.516 | 1.383 | 1.573 | — |
| **M0** | Gemini 4 Neon | 1.408 | 1.461 | 1.368 | 1.502 | — |
| **M0** | GPT-6.2 Astra | 1.389 | 1.447 | 1.345 | 1.490 | — |
| **M0** | Gemini 4 Carbon | 1.359 | 1.393 | 1.335 | 1.417 | — |
| **M0** | GPT-6 Astra | 1.331 | 1.355 | 1.312 | 1.374 | — |
| **M0** | Opus 5.5 | 1.304 | 1.354 | 1.266 | 1.392 | — |
| **M0** | GPT-6.2 Sol | 1.290 | 1.318 | 1.269 | 1.338 | — |
| **M0** | GPT-6.1 Sol | 1.274 | 1.251 | 1.291 | 1.234 | — |
| **M1** | Sonnet 5.5 | 1.201 | 1.247 | 1.166 | 1.281 | — |
| **M1** | Fable 5.1 | 1.236 | 1.244 | 1.230 | 1.251 | — |
| **M1** | Gemini 4 Hydrogen | 1.234 | 1.237 | 1.232 | 1.240 | google-ai-studio(task) |
| **M1** | Gemini 4 Argon | 1.220 | 1.223 | 1.218 | 1.225 | — |
| **M1** | GPT-6.1 Terra | 1.164 | 1.162 | 1.165 | 1.160 | — |
| **M1** | Opus 5 | 1.160 | 1.143 | 1.172 | 1.131 | — |
| **M1** | GPT-6 Sol | 1.139 | 1.123 | 1.152 | 1.110 | — |
| **M1** | Qwen4-Max | 1.049 | 1.081 | 1.026 | 1.104 | chutes(task) |
| **M1** | Fable 5 | 1.121 | 1.075 | 1.155 | 1.040 | — |
| **M1** | MiniMax-M4 | 1.051 | 1.074 | 1.033 | 1.092 | — |
| **M1** | Kimi-K3.1-Pro | 1.053 | 1.041 | 1.062 | 1.032 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | Muse Wonder 1.0 | 1.074 | 1.033 | 1.104 | 1.003 | — |
| **M1** | GPT-5.6 Sol | 1.086 | 1.028 | 1.129 | 0.985 | — |
| **M1** | muse-ember-1.1 | 0.974 | 1.019 | 0.940 | 1.053 | kilo(task), opencode(task), openrouter(burst) |

### M1 / M2 长任务免费渠道（共 11 条 `task` 级，完整 88 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.240 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.104 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.032 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.032 |
| **M1** | muse-ember-1.1 | `kilo` | `meta/muse-ember-1.1:free` | 1.053 |
| **M1** | muse-ember-1.1 | `kilo` | `meta/muse-ember-1.1` | 1.053 |
| **M1** | muse-ember-1.1 | `opencode` | `muse-ember-1.1-free` | 1.053 |
| **M2** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M2** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M2** | DeepSeek V4.1 Flash 1017 | `opencode` | `deepseek-v4.1-flash-free` | 1.000 |
| **M2** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 1.011 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
