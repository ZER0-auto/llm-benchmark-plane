# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

**[打开在线交互版（悬停三轴连线 · 搜索 · 排序 · 免费筛选）](https://zer0-auto.github.io/llm-benchmark-plane/)**

[![LLM 能力分档（点击打开在线交互版）](out/benchmark_re.svg)](https://zer0-auto.github.io/llm-benchmark-plane/)

## 本地查看

直接用浏览器打开 `out/benchmark_re.html` 即可查看交互式榜单。数据已内嵌在页面中，无需联网或启动服务。

也可以启动本地静态服务器：

```bash
python -m http.server 8000
```

然后访问 [http://localhost:8000/out/benchmark_re.html](http://localhost:8000/out/benchmark_re.html)。

静态图见 `out/benchmark_re.svg`，原始数据见 `out/benchmark_re.csv` 和 `out/benchmark_re.json`。

## 免费渠道目录（L1–L4）

在线页顶部可在「模型能力分档」与「免费渠道目录」之间切换（`#models` / `#free-channels`）。目录按渠道可信度 L1–L4、接入形态（API Key / CLI 底座）、免费类型（每日重置 / 高频轮换 / 签到积分 / 一次性赠金）与模型档位筛选；前端嵌入数据硬过滤 M4，只展示 M0–M3 的免费映射，无 M0–M3 模型的渠道收拢进底部淘汰区。

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1214 = 1.000` 为基准，在 R 与 E 两个源池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.191`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 0.945`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.812`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.706 ≤ E < 0.812`）：简单格式化、摘要与兜底
- **M4**（`E < 0.706`）：非必要不考虑

当前活跃源 **138** 个（R 60 / E 78：核心榜 + `data/expanded/` 二批扩源），全部为纯 R/E 通用能力榜。垂类专业榜（金融/法律/税务/医疗/企业运营/职业技能）、重复镜像与低重叠/非对齐榜永久排除，清单见 [`data/expanded/_excluded_sources.md`](data/expanded/_excluded_sources.md)。

### v3.20 方法论要点

- **单模型公开源上限**：每个模型在每个轴上，公开源总权重严格 `<= pub_cap × 私有源权重`（默认 0.2，页面可切 0.2/0.3/0.4/0.5）；纯公开轴不受此限，仍走 `_all_public` 经验贝叶斯收缩。
- **两阶段 M1 FCM**：先在 `upper_exec` 上做 k=3 剥离扩源长尾，再在核心带重拟合 M1 切线，避免 M1 被长尾稀释。
- **条件式局部空档吸附**：切线优先落在 `>= 0.014` 的自然缝中央；否则在 ±0.06 内按缝宽与距离打分吸附到 `>= 0.011` 的最优缝。
- **标签硬屏障**：SVG 与交互页标签排布在切线两侧强制 7.5px 净空，模型标签不跨线、不压线。

<!-- AUTO-TABLE-START -->

### M0 / M1 速查表

| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **M0** | GPT-6.3 Astra | 1.352 | 1.271 | 1.412 | 1.211 | — |
| **M0** | Fable 5.2 | 1.344 | 1.257 | 1.410 | 1.192 | — |
| **M0** | Gemini 4 Neon | 1.318 | 1.221 | 1.390 | 1.149 | — |
| **M0** | GPT-6.2 Astra | 1.311 | 1.215 | 1.383 | 1.143 | — |
| **M0** | Gemini 4 Carbon | 1.284 | 1.192 | 1.353 | 1.124 | — |
| **M0** | GPT-6 Astra | 1.241 | 1.159 | 1.302 | 1.098 | — |
| **M0** | Opus 5.5 | 1.205 | 1.150 | 1.246 | 1.109 | — |
| **M0** | GPT-6.2 Sol | 1.205 | 1.138 | 1.256 | 1.088 | — |
| **M0** | GPT-6.1 Sol | 1.199 | 1.109 | 1.266 | 1.041 | — |
| **M1** | Gemini 4 Hydrogen | 1.183 | 1.106 | 1.241 | 1.049 | google-ai-studio(burst) |
| **M1** | Gemini 4 Argon | 1.157 | 1.094 | 1.205 | 1.046 | — |
| **M1** | Fable 5.1 | 1.156 | 1.092 | 1.204 | 1.045 | — |
| **M1** | Sonnet 5.5 | 1.097 | 1.076 | 1.112 | 1.060 | — |
| **M1** | GPT-6.1 Terra | 1.102 | 1.043 | 1.146 | 0.999 | — |
| **M1** | Opus 5 | 1.088 | 1.036 | 1.126 | 0.997 | — |
| **M1** | gemini-helium | 0.994 | 1.028 | 0.969 | 1.053 | — |
| **M1** | GPT-6 Sol | 1.069 | 1.016 | 1.108 | 0.977 | — |
| **M1** | Fable 5 | 1.064 | 1.014 | 1.101 | 0.977 | — |
| **M1** | muse-wonder-full | 1.075 | 1.008 | 1.125 | 0.958 | — |
| **M1** | DeepSeek V4.1 Flash 1214 | 1.000 | 1.000 | 1.000 | 1.000 | modelscope(burst), navy(burst), orcarouter(burst), tokenrouter(burst), uncensoredlabs(burst) |
| **M1** | GPT-5.6 Sol | 1.038 | 0.982 | 1.081 | 0.940 | — |
| **M1** | Qwen4-Max | 0.976 | 0.973 | 0.978 | 0.971 | — |
| **M1** | Kimi-K3.1-Pro | 0.991 | 0.968 | 1.009 | 0.951 | modelscope(burst), nvidia(task), wallaby(burst) |
| **M1** | Muse Wonder 1.0 | 1.008 | 0.963 | 1.041 | 0.929 | — |
| **M1** | MiniMax-M4 | 0.947 | 0.959 | 0.938 | 0.968 | — |

### M1 / M2 长任务免费渠道（共 11 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）

| 档位 | 模型 | 渠道 | Model ID | 执行 E |
| --- | --- | --- | --- | ---: |
| **M1** | Kimi-K3.1-Pro | `nvidia` | `moonshotai/kimi-k3.1-pro` | 0.951 |
| **M2** | DeepSeek V4.1 Flash | `amd-token-factory` | `DeepSeek-V4.1-Flash` | 0.875 |
| **M2** | Inkling 2 Small | `nvidia` | `thinkingmachines/inkling-2-small` | 0.858 |
| **M2** | MiMo-V2.6-Flash | `amd-token-factory` | `MiMo-V2.6-Flash` | 0.827 |
| **M2** | MiniMax-M3.1-Flash | `nvidia` | `minimaxai/minimax-m3.1-flash` | 0.851 |
| **M2** | Step 5 Preview | `nvidia` | `stepfun-ai/step-5-preview` | 0.834 |
| **M2** | GLM-5.3-Flash | `amd-token-factory` | `GLM-5.3-Flash` | 0.835 |
| **M2** | GLM-5.3-Flash | `nvidia` | `z-ai/glm-5.3-flash` | 0.835 |
| **M2** | qwen4-35b-a3b | `amd-token-factory` | `Qwen4-35B-A3B` | 0.834 |
| **M2** | Qwen3.8-Flash | `amd-token-factory` | `Qwen3.8-Flash-Next` | 0.816 |
| **M2** | qwen4-35b-a3b | `nvidia` | `qwen/qwen4-35b-a3b` | 0.834 |

<!-- AUTO-TABLE-END -->

完整数据：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json) · [`out/free_channels.json`](out/free_channels.json)

## 更新与测试

```bash
python scripts/pipeline_re.py
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```

## v3.20 变更

- 二批扩源 +31（24 私有 / 7 公开），净增 28，活跃源 110 → 138（R 60 / E 78）；移除 3 个垂类/偏轴源并建立永久排除清单。
- 新增单模型公开源权重上限 `cap_per_model_public_items`、两阶段 M1 FCM 与条件式局部空档吸附 `snap_cut_to_visual_gap`。
- SVG/HTML 模型标签切线硬屏障（7.5px 净空）。

