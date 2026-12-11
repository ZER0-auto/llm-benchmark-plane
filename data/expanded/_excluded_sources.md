# 永久排除源清单（_excluded_sources.md）

本文件记录**不得再次加入** `EXPANDED_REGISTRY` 的榜单。`fetch_expanded.py` 只收录纯 R/E 通用能力榜；
垂类专业榜、重复镜像与低重叠/非对齐榜一律排除。新增源前先核对本清单。

## 1. 垂类专业榜（金融 / 法律 / 税务 / 医疗 / 企业运营 / 职业技能）

这些榜单衡量单一垂直领域或职业场景，与通用 R/E 轴不同构，且会挤压纯能力榜的权重：

- `scale_prbench`（Scale Professional Reasoning，金融/法律/税务等专业推理）
- `bl_aa_enterpriseops`（AA EnterpriseOps-Gym，企业运营）
- `bl_aa_cybergym`（AA CyberGym E2E，网络安全攻防）
- `scale_hss`（Scale Humanity's Skills Set，职业技能）
- `scale_drugdiscovery`（药物发现）
- `legal_bench` / `legal_research` / `tax_agent_bench`（法律 / 税务）
- `hlab` / `medcode` / `medscribe` / `public-benefits-bench`（医疗 / 公共福利）
- `mercor_apex`（职业项目交付，非通用能力轴）

## 2. 重复镜像

同一上游数据以不同 id/季度重复出现，会造成权重重复计数：

- `bl_frontiermath_v2_t13` / `bl_frontiermath_v2_t4`（与 `epoch_frontiermath` 系列重复镜像）

## 3. 低重叠 / 非对齐榜

与主榜模型集合重叠过低，或指标口径无法对齐到 R/E：

- `steel_webarena`
- `steel_webvoyager`
- `steel_online_mind2web`
- `steel_odysseys2`
- `steel_agentbench`
- `steel_gaia`
- `steel_aider`
- `pydantic_code_review`

> 规则：任何被本清单记录的源都不得重新注册；如确需复议，必须先说明口径对齐方案并同步更新本文件。
