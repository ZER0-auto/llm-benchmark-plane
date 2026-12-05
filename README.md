# llm-benchmark-plane

按推理（R）与执行（E）两条能力线整理的 LLM 分档表，附带免费 API 渠道映射。

![LLM 能力分档](out/benchmark_re.svg)

交互版（悬停三轴连线、搜索与排序）：本地打开 [`out/benchmark_re.html`](out/benchmark_re.html)，或在仓库 Settings → Pages 或直接打开 [`dist/index.html`](dist/index.html)。

## 分档口径

所有分数以 `DeepSeek V4.1 Flash 1017 = 1.000` 为基准，在 R（8 源）与 E（12 源）池内分别做留一法交叉验证与相关性门控 RMA 校准，按自然空档切分为五档：

- **M0**（规划，`0.7R + 0.3E ≥ 1.226`）：复杂方案设计、架构拆解与跨模块审查
- **M1**（执行，`0.3R + 0.7E ≥ 0.925`）：常规编码与工具调用主力
- **M2**（细则执行，`E ≥ 0.554`）：有明确规范时的批量实现与改写
- **M3**（轻量，`0.429 ≤ E < 0.554`）：简单格式化、摘要与兜底
- **M4**（`E < 0.429`）：非必要不考虑

数据文件：[`out/benchmark_re.csv`](out/benchmark_re.csv) · [`out/benchmark_re.json`](out/benchmark_re.json)

## 免费渠道目录

`scripts/fetch_free_channels.py` 聚合 3 个开源免费 API 雷达与 12 家公开 `/v1/models` 接口（不含任何私钥），对齐到上述 M0–M4 分档并按上下文与配额标注 `task` / `burst`，输出 [`out/free_channels.json`](out/free_channels.json) 与 [`out/free_channels.csv`](out/free_channels.csv) 供下游（如 ATF）导入。延迟（`latency`）固定留空，由本地按需实测。

## 更新与测试

```bash
python scripts/fetch_free_channels.py
python scripts/pipeline_re.py
python scripts/make_chart_re.py
python -m unittest discover -s tests -v
```
