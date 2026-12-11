# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

**[打开在线交互版（悬停三轴连线 · 搜索 · 排序 · 免费筛选）](https://zer0-auto.github.io/llm-benchmark-plane/)**

[![LLM 能力分档（点击打开在线交互版）](out/benchmark_re.svg)](https://zer0-auto.github.io/llm-benchmark-plane/)

## 免费渠道目录（L1–L4）

在线页顶部可在「模型能力分档」与「免费渠道目录」之间切换（`#models` / `#free-channels`）。目录按渠道可信度 L1–L4、接入形态（API Key / CLI 底座）、免费类型（每日重置 / 高频轮换 / 签到积分 / 一次性赠金）与模型档位筛选；前端嵌入数据硬过滤 M4，只展示 M0–M3 的免费映射，无 M0–M3 模型的渠道收拢进底部淘汰区。

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1017 = 1.000` 为基准，在 R 与 E 两个源池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.210`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 0.938`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.691`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.491 ≤ E < 0.691`）：简单格式化、摘要与兜底
- **M4**（`E < 0.491`）：非必要不考虑

<!-- AUTO-TABLE-START -->

### M0 / M1 速查表

| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **M0** | Fable 5.2 | 1.433 | 1.500 | 1.382 | 1.551 | — |
| **M0** | Gemini 4 Neon | 1.402 | 1.451 | 1.366 | 1.487 | — |
| **M0** | GPT-6.2 Astra | 1.385 | 1.434 | 1.347 | 1.472 | — |
| **M0** | Gemini 4 Carbon | 1.358 | 1.384 | 1.338 | 1.403 | — |
| **M0** | GPT-6 Astra | 1.333 | 1.353 | 1.319 | 1.367 | — |
| **M0** | Opus 5.5 | 1.300 | 1.344 | 1.268 | 1.376 | — |
| **M0** | GPT-6.2 Sol | 1.284 | 1.302 | 1.271 | 1.315 | — |
| **M0** | GPT-6.1 Sol | 1.276 | 1.250 | 1.295 | 1.230 | — |
| **M0** | Fable 5.1 | 1.237 | 1.243 | 1.233 | 1.247 | — |
| **M0** | Gemini 4 Hydrogen | 1.232 | 1.231 | 1.233 | 1.230 | google-ai-studio(task) |
| **M0** | Gemini 4 Argon | 1.222 | 1.221 | 1.222 | 1.221 | — |
| **M1** | Sonnet 5.5 | 1.197 | 1.238 | 1.167 | 1.269 | — |
| **M1** | Opus 5 | 1.162 | 1.144 | 1.176 | 1.130 | — |
| **M1** | GPT-6.1 Terra | 1.157 | 1.143 | 1.168 | 1.132 | — |
| **M1** | GPT-6 Sol | 1.140 | 1.121 | 1.154 | 1.106 | — |
| **M1** | Qwen4-Max | 1.049 | 1.077 | 1.028 | 1.098 | chutes(task) |
| **M1** | Fable 5 | 1.123 | 1.076 | 1.159 | 1.040 | — |
| **M1** | MiniMax-M4 | 1.046 | 1.065 | 1.032 | 1.080 | — |
| **M1** | Kimi-K3.1-Pro | 1.053 | 1.042 | 1.060 | 1.035 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | Muse Ember 1.1 | 1.080 | 1.031 | 1.116 | 0.995 | aihubmix(burst), kilo(task), opencode(task), openrouter(burst) |
| **M1** | Muse Wonder 1.0 | 1.073 | 1.030 | 1.104 | 0.999 | — |
| **M1** | GPT-5.6 Sol | 1.086 | 1.028 | 1.129 | 0.984 | — |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), opencode(task), ovh(burst) |
| **M1** | Muse Wonder Full | 0.860 | 0.979 | 0.770 | 1.069 | — |
| **M1** | Amazon Ergo | 0.948 | 0.978 | 0.926 | 1.001 | chutes(task), huggingface(burst) |
| **M1** | GLM-5.4 | 0.952 | 0.960 | 0.946 | 0.966 | aihubmix(burst), navy(burst) |
| **M1** | Hy4 | 0.893 | 0.948 | 0.852 | 0.989 | huggingface(burst) |

### M1 / M2 长任务免费渠道（共 39 条 `task` 级，完整 85 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.098 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.035 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.035 |
| **M1** | Muse Ember 1.1 | `kilo` | `meta/muse-ember-1.1:free` | 0.995 |
| **M1** | Muse Ember 1.1 | `kilo` | `meta/muse-ember-1.1` | 0.995 |
| **M1** | Muse Ember 1.1 | `opencode` | `muse-ember-1.1-free` | 0.995 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `opencode` | `deepseek-v4.1-flash-free` | 1.000 |
| **M1** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 1.001 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.862 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.862 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.862 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.813 |
| **M2** | Kimi-K3 | `chutes` | `moonshotai/Kimi-K3-TEE` | 0.816 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-max` | 0.806 |
| **M2** | Qwen3.8-Max | `alibaba-model-studio` | `qwen3.8-2.4t-a95b` | 0.806 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-2.4T-A95B` | 0.806 |
| **M2** | Qwen3.8-Max | `chutes` | `Qwen/Qwen3.8-Max-0902` | 0.806 |
| **M2** | DeepSeek V4.1 Flash | `alibaba-model-studio` | `deepseek-v4.1-flash` | 0.804 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
