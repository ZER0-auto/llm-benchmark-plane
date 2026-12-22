# 免费渠道审计报告 — 2026-12-19

范围：`providers_meta.json` 全部 25 家手写渠道（Q1=B）。方法：逐家查官网定价/限额/文档页（分三批并行核查），只采信官方页面明示的内容；未做带 Key 的活体 API 调用。产物重跑采用 CI 同序两遍流水线 + 单测。

## 结果总览

- 25 家全部加 `last_verified: "2026-12-19"`；`tencent-tokenhub` 额外加 `valid_until: "2026-12-31"`（官网明示活动截止日，其余渠道无固定截止日不填）。
- `models_url` 置空 2 家：`chutes`（免费层停服，Q13）、`fireworks-ai`（官方要求 Bearer，401 属预期，Q8）。其余 9 家维持 `null`（Q10）。
- `free_type` 变更 1 家：`aihubmix` `rotating_free → daily_reset`（41 款永久免费模型，非限时轮换）。
- `quota_scope` 变更 1 家：`ovh` `per_channel → per_model`（匿名 2 RPM 按 IP 与模型计）。
- 代码修复（Q9）：`fetch_free_channels.py` 去掉 `capacity_reason` 的 note `[:38]` 截断；README「更新与测试」命令顺序改为与 CI 一致（pipeline → fetch_free → pipeline → make_chart → 单测）；测试同步新增 `last_verified`/`valid_until` 校验。
- 测试调整（因官方证据冲突）：`test_free_channels.test_05` 的 opencode 期望由 `task → burst`（官网未公布配额，留空后按保守规则归 burst）；`test_benchmark_re.test_32` 的 minimax 断言改为官方口径「M Plan（付费）含 5h 滚动窗口」。

## 25 家逐家核实

| 渠道 | 免费层现状 | 本次更新 | 依据 |
| --- | --- | --- | --- |
| nvidia | 有（NVIDIA Developer Program 免费原型） | rpm 40 保留；note 改为官方口径「40 RPM/key for most models, no per-token billing」；删去「多 Key 叠加」未核实说法（constraints 标注未核实） | build.nvidia.com FAQ、docs.api.nvidia.com/nim/docs/product |
| modelscope | 有，改为魔粒（Magicube）计费 | rpm/rpd 均置 `null` + note「以官网为准（按魔粒计费，需绑定阿里云实名）」；原 2000 RPD 口径已不在官方文档 | modelscope.cn/docs/model-service/API-Inference/limits（文档更新 2026-12-10） |
| huggingface | 免费账号无（PRO $2/月） | signup_url `…/settings/tokens → …/join`；quota 全 null + note；constraints 标「建议删除候选」；models_url 按 Q8 保留（公开目录端点仍免鉴权） | huggingface.co/docs/inference-providers/pricing（Free Users: None）、huggingface.co/pricing |
| chutes | **无**（原 200 RPD 于 2026-03-15 停止） | `models_url: null`；quota 全 null + note；constraints 注明停服日期与「建议删除候选」 | chutes.ai/news/community-announcement-february/、chutes.ai/pricing |
| sambanova | 有（免费层按模型） | rpd `200 → 20`，tpd 加 `200000`；note 更新「20 RPM / 20 RPD / 200K TPD (per model)」；constraints 补充当前仅列 2 个预览模型 | docs.sambanova.ai/docs/en/models/rate-limits |
| google-ai-studio | 有（按项目/模型限流） | rpm/rpd 置 `null` + note「以官网为准（AI Studio 控制台查看）」；旧「15 RPM / 1500 RPD」已不在官方限额页 | aistudio.google.com/docs/rate-limits、aistudio.google.com/docs/pricing |
| alibaba-model-studio | 有（新用户单模型约 1M Token，90 天，仅新加坡区，清单缩减中） | rpm/rpd 置 `null`；note/constraints 补「90 天有效 / 新加坡区 / 一次性」及限流未公布 | alibabacloud.com/help/en/model-studio/new-free-quota、…/rate-limit |
| amd-token-factory | 有（免费试用） | rpd `300 → null`（每日上限按积分计，无请求数上限）；rpm 20 保留（账号级 20、Key 30、IP 120）；note/constraints 补 8 并发/积分日限/UTC+8 重置 | amd-aim.github.io/radeon-cloud-docs/guides/token-factory/、…/api/rate-limits/、…/api/usage/ |
| opencode | 有（限时轮换免费模型，仅 OpenCode 客户端） | quota 全 null + note「官方未公布数值（实测经验 ~800 RPD）」；constraints 移除未核实数值与 1017 型号断言，注明官方文档端点与 `/zen/v1` 有差异 | opencode.ai/docs/console/models、opencode.ai/docs/models |
| kilo | 有（永久 $0 模型池） | rph `200 → null` + note「以官网为准（历史快照 200 req/hr，现页未展示）」；constraints 保留历史快照口径并注明账号/IP 计 | kilo.ai/docs/getting-started/rate-limits-and-costs、kilo.ai/docs/gateway/usage-and-billing |
| requesty | 有（按组织计） | 数据库字段更新：rpm `null → 20`，rpd 200 保留；note/constraints 改为「新组织 20 RPM / 200 RPD；付费组织 60 RPM / 1000 RPD；按组织计，多 Key 不叠加」 | docs.requesty.ai/features/free-models、requesty.ai/pricing |
| openrouter | 有（`:free` 模型） | rpm 20 / rpd 50 保留；note/constraints 补充 20 RPM、累计 $10 后 1000 RPD、按账号计 | openrouter.ai/docs/api_reference/limits、openrouter.ai/pricing |
| navy | 有（官方 Discord 口径 150K/day） | rpm `20 → null`；tpd 150000 保留并注明来源为官方 Discord、官网 504 不可达；删去「需 Discord」未核实说法 | api.navy/docs/errors（504）、官方 Discord 描述 |
| ovh | 有（匿名免 Key 持续可用） | signup_url 改为官方 AI Endpoints 目录页；quota_scope `per_channel → per_model`；note/constraints 补「匿名 2 RPM/IP/模型 + 2MB；认证 400 RPM/项目/模型」；free_type 未改（官网未称轮换，枚举无对应项，见下「待复核」） | docs.ovhcloud.com/…/ai-endpoints-capabilities、ovhcloud.com/en/public-cloud/free-ai-api/ |
| routeway | 有（`:free` 模型） | rpm 5 / rpd 200 保留；note/constraints 标明官方文档自相矛盾（Rate Limits 页 5 RPM vs FAQ/Models 页 20 RPM）、00:00 UTC 重置、单并发 | docs.routeway.ai/getting-started/rate-limits、…/faq、…/models |
| siliconflow-cn | 有（固定免费模型 + 新用户 ¥14 一次性额度） | rpm 20 / rpd 1000 置 `null` + note「以官网为准（未公布统一 RPM/RPD）」；constraints 更新 | docs.siliconflow.com/en/userguide/rate-limits/rate-limit-and-upgradation、…/faqs/billing-rules |
| zai-glm | 有（GLM-4.7-Flash / GLM-4.5-Flash / GLM-4.6V-Flash 免费） | rpm `10 → null` + note；constraints 改为免费 Flash 型号 + 200K + 按模型并发（数值控制台可见） | docs.bigmodel.cn/cn/api/rate-limit、docs.z.ai/guides/overview/pricing |
| cloudflare-workers-ai | 有（10,000 Neurons/日免费） | rpm `20 → 300`（免费层文本生成默认 300 RPM）；tpd `300000 → null`（10K neurons 非 token 数，官网未公布 token/日）；note/constraints 补重置时间与付费模型 20 RPM | developers.cloudflare.com/workers-ai/platform/pricing/、…/limits/ |
| cohere | 有（Trial key：1000 次/月调用） | rpm 20 保留，rpd 33 保留但 note 明确「~33 RPD avg」为月额度折算、非 credit；constraints 更新「非 credit、仅试用不可商用」 | docs.cohere.com/docs/rate-limits、cohere.com/pricing |
| fireworks-ai | 未见免费赠金记载（官方预付制；无支付方式 10 RPM） | `models_url: null`（Bearer 必填，401 预期）；signup_url 改为 `app.fireworks.ai/signup`；rpm 加 10；note/constraints 标未核实 + 「建议删除候选」 | fireworks.ai/pricing、docs.fireworks.ai/guides/quotas_usage/account-quotas、…/serverless/rate-limits |
| aihubmix | 有（41 款永久免费模型；充值前 10 次试用；充值 $1 后 10 RPM/100 RPD/1M TPD 共享池） | `free_type rotating_free → daily_reset`；rpm 10 / rpd 100 / tpd 1000000；note/constraints 更新 | aihubmix.com/models/free |
| minimax-code-cli | 官方文档未见 CLI 免费额度/签到（M Plan 为付费且有 5h + 周窗口） | quota 全 null + note「以官网为准（官方文档未见 CLI 免费额度/签到；未充值 API 账号 20 RPM / 1M TPM）」；constraints 注明 5h 滚动窗口事实 + 「建议删除候选」 | platform.minimax.cn/docs/guides/rate-limits、…/docs/m-plan/intro、…/docs/m-plan/usage-rules、…/docs/m-plan/minimax-cli |
| trae-cn | 有（免费用户 500 积分/月 + 每日签到 50 积分；TRAE CLI 需付费订阅） | note/constraints 中签到 100 → 50、注明 CLI 需付费订阅；quota 数值仍 null | docs.trae.cn/ide_plans-and-billing、docs.trae.cn/cli_about-trae-cli |
| workbuddy | 有（体验版 500 积分/月；国际站签到 Free 25/日；原每日活跃奖励已停发） | signup_url `copilot.tencent.com/work/ → www.workbuddy.cn/`；note/constraints 中 100/月 → 500/月并更新签到口径 | workbuddy.cn/docs/workbuddy/Pricing、…/Credits、workbuddy.ai/docs/zh/workbuddy/check-in-credits |
| tencent-tokenhub | 有，限时活动（截止 2026-12-31） | signup_url 404 修正为 `cloud.tencent.com/product/tokenhub`；base_url 修正为 `tokenhub.tencentcloudmaas.com/v1`；`valid_until: "2026-12-31"`；note/constraints 补「每主账号每模型 1M Token，领取后 1 年有效，同账号共享」 | cloud.tencent.com/document/product/1823/130053、…/130054、cloud.tencent.com/product/tokenhub |

## Q10 附注：11 家 `models_url: null` 的公开端点核查

11 家均无公开免鉴权 JSON 模型列表端点（0/11）。5 家有官方**需 API key** 的列表端点（仅记录，不填字段、不加新字段）：

| 渠道 | 官方需-key 列表端点 | 文档依据 |
| --- | --- | --- |
| google-ai-studio | `GET https://generativelanguage.googleapis.com/v1beta/models`（`?key=`） | ai.google.dev/api/models/list-models |
| amd-token-factory | `GET https://developer.amd.com.cn/radeon/api/v1/models`（Bearer） | amd-aim.github.io/radeon-cloud-docs/guides/token-factory/ |
| siliconflow-cn | `GET https://api.siliconflow.cn/v1/models`（Bearer，401 已列文档） | docs.siliconflow.cn/docs/api/models-get |
| cohere | `GET https://api.cohere.com/v1/models`（Bearer） | docs.cohere.com/reference/list-models |
| tencent-tokenhub | `GET https://tokenhub.tencentcloudmaas.com/v1/models`（Bearer；另有 intl/us 区域域名） | tencentcloud.com/document/product/1300/78941 |

其余 6 家官方文档无列表端点：`alibaba-model-studio`、`zai-glm`、`cloudflare-workers-ai`（仅账号作用域 API）、`minimax-code-cli`、`trae-cn`、`workbuddy`。
另：`chutes`、`fireworks-ai` 本次因「停服 / 需鉴权」主动置 null（不计入上面 11 家）。

## 失败源处置（本轮实跑 `out/free_channels.json.source_status` + 本机复测）

| 源 | 本轮状态 | 处置与理由 |
| --- | --- | --- |
| `official:fireworks-ai` | 已摘除（不再请求） | 官方文档明确所有请求须 Bearer；本机复测仍 HTTP 401（907ms）→ 永久 401，非公开探针，按 Q8 摘除 live 拉取 |
| `official:huggingface` | status 0，timeout（42016ms） | 官方目录端点仍为免鉴权公开端点，未迁移；按 Q8 保留原端点。本机复测同样连接超时（21266ms），按瞬时/网络问题对待，保留重试 |
| `official:aihubmix` | status 0，timeout（42040ms） | 旧端点 `/v1/models` 文档称免鉴权可用；新端点 `/api/v1/models` 文档示例自相矛盾（是否需鉴权未核实）。本机复测旧、新端点均连接超时（约 21s）→ 未满足「实测免鉴权可用」条件，按 Q8 保留旧端点、暂不切换 |

## 建议删除候选（Q13，由你终审，未删除、25 家计数不变）

| 渠道 | 证据 | 当前处置 |
| --- | --- | --- |
| `chutes` | 免费层 2026-03-15 停止，现为预付/月费制（官方公告） | models_url null、quota null、constraints 注明 |
| `huggingface` | 免费账号 Monthly Credits = None（仅 PRO $2/月） | quota null、constraints 注明；models_url 保留验证 |
| `fireworks-ai` | 官方定价为预付制，未见新账号免费赠金（第三方提 $1 未获官方证实） | models_url null、quota 仅记无支付方式 10 RPM |
| `minimax-code-cli` | 官方文档未见 CLI 免费额度/签到；M Plan 为付费且含 5h + 周窗口 | quota null、constraints 注明 |

## 待复核（证据冲突但枚举无更好取值，本次未改字段）

- `free_type` 枚举不含「停服/付费制/未公布」，以下渠道保留旧值并在 constraints 说明：`chutes` daily_reset（已无免费层）、`huggingface` monthly_credit（仅 PRO）、`fireworks-ai` one_time_trial（未核实）、`minimax-code-cli` daily_checkin（未核实）、`ovh` rotating_free（官方未称轮换，匿名持续可用）、`kilo`/`siliconflow-cn`/`zai-glm`/`nvidia` daily_reset（官网未明示每日重置语义）。
- `access_mode` 保留 `cli_harness` 但官方说明免费额度仅限客户端/IDE 而非 CLI：`trae-cn`；`minimax-code-cli` 免费层未获证实。
- `opencode`：官方文档端点已指向 `opencode.ai/inference/...`，现有 `base_url https://opencode.ai/zen/v1` 仍工作但官方文档存在差异，未擅自改；模型名亦从 1017 漂移到 1214 Free，`PROVIDER_MODEL_ALIASES` 仅保留原条目、待确认后再动。
- `cloudflare-workers-ai`：免费额度单位是 Neurons/日（非 token），填入 rpm 300 后 `classify_capacity` 会判 `task`；如需保守可考虑由规则层处理 Neurons 单位。

## 雷达发现渠道（61 家）晋升候选清单（Q11，本轮不晋升）

来源：`out/free_channels.json` providers 中不在 `providers_meta.json` 的渠道；61/61 `signup_url` 为空、quota 全 null、默认 `L4 / api_key / rotating_free / per_channel`（未核实占位）。仅列有 M0–M3 matched 的 25 家（按 matched 条数降序）；M4-only 13 家与零 matched 23 家只报数量。

### A. 涉及 M0–M3 且有 matched（25 家）

| 渠道 | matched | M0–M3 条数 | 最高档 | task | 上游来源 |
| --- | ---: | ---: | --- | ---: | --- |
| crowllm | 13 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| regolo | 7 | 2 | M3 | 0 | radar:awesome-free-ai-coding |
| llmtr | 5 | 2 | M3 | 0 | radar:awesome-free-ai-coding |
| sail-research | 5 | 5 | M2 | 0 | radar:awesome-free-ai-coding |
| vaaya | 4 | 1 | M3 | 0 | radar:awesome-free-ai-coding |
| aethercomputee | 3 | 3 | M2 | 0 | radar:awesome-free-ai-coding |
| bazaarlink | 3 | 1 | M2 | 0 | radar:awesome-free-ai-coding |
| beatapi | 3 | 3 | M2 | 0 | radar:awesome-free-ai-coding |
| dahl-inference | 3 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| freeinference | 3 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| gonka-broker | 3 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| hpc-ai | 3 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| impossibl | 3 | 3 | M2 | 0 | radar:awesome-free-ai-coding |
| infron | 3 | 3 | M2 | 0 | radar:awesome-free-ai-coding |
| tokenrouter | 3 | 3 | M1 | 0 | radar:awesome-free-ai-coding |
| wallaby | 3 | 3 | M1 | 0 | radar:awesome-free-ai-coding |
| anyapi | 2 | 1 | M3 | 0 | radar:awesome-free-ai-coding |
| orcarouter | 2 | 2 | M1 | 0 | radar:awesome-free-ai-coding |
| routerplex | 2 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| token-harbor | 2 | 2 | M2 | 0 | radar:awesome-free-ai-coding |
| cheapllm-shop | 1 | 1 | M2 | 0 | radar:awesome-free-ai-coding |
| freepi | 1 | 1 | M2 | 0 | radar:awesome-free-ai-coding |
| moark | 1 | 1 | M3 | 0 | radar:awesome-free-ai-coding |
| uncensoredlabs | 1 | 1 | M1 | 0 | radar:awesome-free-ai-coding |
| zro | 1 | 1 | M2 | 0 | radar:awesome-free-ai-coding |

### B. 其余 36 家

- M4-only（13 家）：vercel-ai-gateway, lg-exaone, opper, blockrun, meganova, sarvam, kiosapi-id, inception-labs, novai, onemin-ai, bytez, mixlayer, upstage
- 零 matched（23 家）：inferbase, nous-portal, krafton-raon, iteracompute, vlm-run-gateway, sea-lion, opentyphoon, the-grid, agnes-ai, merkium, qiniu-conatus, abliteration-ai, notrack-ai, standardcompute, llm-kiwi, miapi, plamo, aion-labs, jzstoken, sensenova, abliterator-ai, iflytek-spark, together-ai

## 验收结果

- 流水线（CI 同序）：`pipeline_re.py` → `fetch_free_channels.py` → `pipeline_re.py` → `make_chart_re.py` 全部成功。
- 产物摘要：`providers_total=86`（25 静态 + 61 雷达发现），`matched_count=273`，`unrated_count=236`；by_tier M0=0 / M1=10 / M2=77 / M3=46 / M4=131 / 仅R=9；task-capable M1=1 / M2=10（README 同步为「共 11 条 task 级，完整 86 渠道」）。
- 三者一致：`out/benchmark_re.json` 的 `free_channels` 列与 `out/free_channels.json` 条目按 `provider(capacity)` 去重后逐 `plane_key` 比对，**不一致 0 条**；README 自动表由 `make_chart_re.py` 回写，已修掉此前 M0 `experiential-labs` 幻影。
- 测试：`python -m unittest discover -s tests -v` — Ran 50 tests, **OK**。
- `out/free_channels.json` 生成时间 `2026-12-20T00:35:48Z`；`benchmark_re` generated_at `2026-12-20`。
