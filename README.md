# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

**[打开在线交互版（悬停三轴连线 · 搜索 · 排序 · 免费筛选）](https://zer0-auto.github.io/llm-benchmark-plane/)**

[![LLM 能力分档（点击打开在线交互版）](out/benchmark_re.svg)](https://zer0-auto.github.io/llm-benchmark-plane/)

## 免费渠道目录（L1–L4）

在线页顶部可在「模型能力分档」与「免费渠道目录」之间切换（`#models` / `#free-channels`）。目录按渠道可信度 L1–L4、接入形态（API Key / CLI 底座）、免费类型（每日重置 / 高频轮换 / 签到积分 / 一次性赠金）与模型档位筛选；前端嵌入数据硬过滤 M4，只展示 M0–M3 的免费映射，无 M0–M3 模型的渠道收拢进底部淘汰区。

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1017 = 1.000` 为基准，在 R 与 E 两个源池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.257`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 0.947`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.695`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.518 ≤ E < 0.695`）：简单格式化、摘要与兜底
- **M4**（`E < 0.518`）：非必要不考虑

<!-- AUTO-TABLE-START -->

### M0 / M1 速查表

| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **M0** | Fable 5.2 | 1.440 | 1.517 | 1.382 | 1.576 | — |
| **M0** | Gemini 4 Neon | 1.409 | 1.463 | 1.368 | 1.504 | — |
| **M0** | GPT-6.2 Astra | 1.389 | 1.448 | 1.345 | 1.492 | — |
| **M0** | Gemini 4 Carbon | 1.360 | 1.394 | 1.335 | 1.420 | — |
| **M0** | GPT-6 Astra | 1.332 | 1.358 | 1.313 | 1.378 | — |
| **M0** | Opus 5.5 | 1.305 | 1.357 | 1.266 | 1.396 | — |
| **M0** | GPT-6.2 Sol | 1.290 | 1.319 | 1.269 | 1.340 | — |
| **M0** | GPT-6.1 Sol | 1.276 | 1.254 | 1.292 | 1.238 | — |
| **M1** | Fable 5.1 | 1.238 | 1.248 | 1.230 | 1.256 | — |
| **M1** | Sonnet 5.5 | 1.201 | 1.248 | 1.166 | 1.283 | — |
| **M1** | Gemini 4 Hydrogen | 1.235 | 1.239 | 1.232 | 1.243 | google-ai-studio(task) |
| **M1** | Gemini 4 Argon | 1.222 | 1.225 | 1.219 | 1.228 | — |
| **M1** | GPT-6.1 Terra | 1.162 | 1.157 | 1.165 | 1.153 | — |
| **M1** | Opus 5 | 1.162 | 1.147 | 1.174 | 1.135 | — |
| **M1** | GPT-6 Sol | 1.140 | 1.126 | 1.151 | 1.115 | — |
| **M1** | Qwen4-Max | 1.050 | 1.083 | 1.025 | 1.108 | chutes(task) |
| **M1** | Fable 5 | 1.123 | 1.080 | 1.156 | 1.047 | — |
| **M1** | MiniMax-M4 | 1.051 | 1.076 | 1.032 | 1.095 | — |
| **M1** | Kimi-K3.1-Pro | 1.055 | 1.047 | 1.061 | 1.041 | huggingface(burst), llmtr(burst), modelscope(task), nvidia(task), wallaby(burst) |
| **M1** | Muse Wonder 1.0 | 1.074 | 1.035 | 1.103 | 1.006 | — |
| **M1** | GPT-5.6 Sol | 1.086 | 1.031 | 1.128 | 0.990 | — |
| **M1** | muse-ember-1.1 | 0.975 | 1.021 | 0.940 | 1.056 | kilo(task), opencode(task), openrouter(burst) |
| **M1** | DeepSeek V4.1 Flash 1017 | 1.000 | 1.000 | 1.000 | 1.000 | cheapllm-shop(burst), chutes(task), huggingface(burst), modelscope(task), navy(burst), opencode(task), ovh(burst) |
| **M1** | Amazon Ergo | 0.950 | 0.987 | 0.922 | 1.014 | chutes(task), huggingface(burst) |
| **M1** | Hy4 | — | 0.981 | — | 0.981 | huggingface(burst) |
| **M1** | Muse Wonder Full | 0.847 | 0.979 | 0.747 | 1.079 | — |
| **M1** | GLM-5.4 | 0.958 | 0.962 | 0.955 | 0.965 | aihubmix(burst) |

### M1 / M2 长任务免费渠道（共 40 条 `task` 级，完整 88 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Gemini 4 Hydrogen | `google-ai-studio` | `gemini-4-hydrogen` | 1.243 |
| **M1** | Qwen4-Max | `chutes` | `Qwen/Qwen4-Max` | 1.108 |
| **M1** | Kimi-K3.1-Pro | `modelscope` | `moonshotai/Kimi-K3.1-Pro` | 1.041 |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 1.041 |
| **M1** | muse-ember-1.1 | `kilo` | `meta/muse-ember-1.1:free` | 1.056 |
| **M1** | muse-ember-1.1 | `kilo` | `meta/muse-ember-1.1` | 1.056 |
| **M1** | muse-ember-1.1 | `opencode` | `muse-ember-1.1-free` | 1.056 |
| **M1** | DeepSeek V4.1 Flash 1017 | `chutes` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1.000 |
| **M1** | DeepSeek V4.1 Flash 1017 | `opencode` | `deepseek-v4.1-flash-free` | 1.000 |
| **M1** | Amazon Ergo | `chutes` | `Amazon-FMR/Ergo-TEE` | 1.014 |
| **M2** | GLM-5.3 | `alibaba-model-studio` | `glm-5.3` | 0.866 |
| **M2** | GLM-5.3 | `chutes` | `zai-org/GLM-5.3` | 0.866 |
| **M2** | GLM-5.3 | `sambanova` | `GLM-5.3` | 0.866 |
| **M2** | Kimi-K3 | `chutes` | `moonshotai/Kimi-K3-TEE` | 0.820 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.808 |
| **M2** | DeepSeek V4.1 Flash | `alibaba-model-studio` | `deepseek-v4.1-flash` | 0.806 |
| **M2** | DeepSeek V4.1 Flash | `amd-token-factory` | `DeepSeek-V4.1-Flash` | 0.806 |
| **M2** | DeepSeek V4.1 Flash | `modelscope` | `deepseek-ai/DeepSeek-V4.1-Flash` | 0.806 |
| **M2** | DeepSeek V4.1 Flash | `nvidia` | `deepseek-ai/deepseek-v4.1-flash` | 0.806 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
