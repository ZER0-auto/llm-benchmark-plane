# -*- coding: utf-8 -*-
"""
LLM Benchmark Clean R/E Pipeline v2 (2026-12-04)
- 纯推理池 R 与纯执行/代码池 E 各自独立做 1D 留一残差校准，单源池内占比硬上限 <= 22%
  （彻底根治旧 27 源 weight_cal 让 code-migration 占 43% 的扭曲）
- 单源收缩护栏（按独立机构数：单源向另一池温和收缩 k=1.5；全库单机构模型按多机构中位先验 1:1 防虚高收缩）
- 内置 R-vs-E 异常审计器：自动列出所有 |R - E| >= 0.35 或跨档反常模型及其逐源明细，区分“真偏科”与“数据/权重异常”
"""
import csv, json, math, os, re, statistics, sys
from collections import Counter
from datetime import date as _date, datetime as _dt, timedelta as _td, timezone as _tz
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
OUT = BASE / "out"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(BASE / "scripts"))
from vals_map import VALS_MAP
from aa_map import AA_MAP

ANCHOR_KEY = "deepseekv4.1flash1017"
SECONDARY_KEY = "deepseekv4.1flash"
ZERO_KEY = "minimaxm3"
ZERO_OK_MAX = 0.50
ZERO_APPLY_MAX = 0.75
MIN_MODELS_PER_VERSION = 5
SINGLE_POOL_CAP = 0.22   # 单源在各自池内权重占比上限 22%（硬上限，任何来源不得突破）
PUBLIC_POOL_CAP = 0.20   # 公开源在各自池内总权重占比上限 20%（默认档，页面可切换）
PUBLIC_CAP_OPTIONS = (0.2, 0.3, 0.4, 0.5)  # 页面可切换公开榜总权重上限档位（默认 0.2）
ORG_POOL_CAP = 0.38      # 单独立机构多子榜合计占比上限 38%

ORG_MAP_CORE = {
    "logic": "zhizhi", "code_v3": "zhizhi", "shishan": "shishan",
    "proof_bench": "vals", "mysterymechanism": "vals", "sage": "vals",
    "vibe-code": "vals", "code-migration-v1-1": "vals", "srebench": "vals",
    "aa_hle": "cais", "aa_critpt": "critpt", "aa_lcr": "aa", "biomysterybench": "biomystery",
    "terminal-bench-4": "tbench", "terminal-bench-science": "tbench",
    "ioi": "ioi", "swebench-multimodal": "swebench", "aa_scicode": "scicode",
    "skillsbench": "skillsbench", "programbench": "programbench",
}
EXPANDED_URLS = {
    "livebench": "https://livebench.ai/",
    "scale": "https://labs.scale.com/leaderboard",
    "swe_pro": "https://labs.scale.com/leaderboard/swe_bench_pro_public_v2",
    "epoch": "https://pydantic.dev/models/benchmarks/frontiermath/",
    "simplebench": "https://pydantic.dev/models/benchmarks/simplebench/",
    "arcprize": "https://arcprize.org/leaderboard",
    "lmarena": "https://arena.ai/leaderboard/code/webdev",
    "kaggle_game": "https://pydantic.dev/models/benchmarks/chess/",
    "pydantic_evals": "https://pydantic.dev/models/benchmarks/",
    "gpqa": "https://pydantic.dev/models/benchmarks/gpqa/",
    "aime": "https://pydantic.dev/models/benchmarks/aime/",
    "sakana": "https://sakanaai.github.io/ALE-Bench-Leaderboard/",
    "matharena": "https://matharena.ai/models",
    "msr_swebench_live": "https://swe-bench-live.github.io/",
    "sierra": "https://leaderboard.steel.dev/leaderboards/tau-bench/",
    "designarena": "https://www.designarena.ai/leaderboard",
    "andon": "https://andonlabs.com/evals/vending-bench-2",
    "nebius": "https://swe-rebench.com/",
    "ppbench": "https://benchlm.ai/benchmarks/ppbench",
    "thudm": "https://benchlm.ai/benchmarks/longbench-v2",
    "openai_eval": "https://benchlm.ai/benchmarks/mrcrv2",
    "supergpqa": "https://benchlm.ai/benchmarks/supergpqa",
    "stembench": "https://benchlm.ai/benchmarks/stembench",
    "osworld": "https://leaderboard.steel.dev/leaderboards/osworld/",
    "berkeley_bfcl": "https://gorilla.cs.berkeley.edu/leaderboard.html",
    "toolathlon": "https://benchlm.ai/benchmarks/toolathlonverified",
}
GRADE_MAP = {"A": 1.00, "A-": 0.90, "B+": 0.80, "B": 0.70, "C+": 0.55, "C": 0.40}
# v3.7: 只保留 15 条「不可化简的语义跨名映射」（中文名/缩写/代号 → 规范键）。
# 厂商前缀、量化后缀、思考档、日期尾巴、参数量/MoE 尾巴等结构性拆裂一律交给
# norm_base()（Stage 1 归一化）+ apply_rule_based_auto_merges()（Stage 2 存在性校验引擎），
# 不再逐条硬编码——新增模型只要符合通用规则即可自动合并。
ALIAS = {
    "混元3.0": "hy3",
    "deepseekflash": "deepseekv4.1flash",
    "qwen3.8max0902": "qwen3.8max",
    "ergo": "amazonergo",
    "musespark": "musespark1.3",
    "nemotronsupervl3.5": "nemotron3.5supervl",
    "mistrallarge40": "mistrallarge4",
    "gemini3.1propreview": "gemini3.1pro",
    "gemini3flashpreview": "gemini3flash",
    "qwen3.8flash": "qwen3.8flashnext",
    "qwen3.5plus": "qwen3.5plus20260420",
    "gemini2.5pro0605": "gemini2.5pro",
    "qwen3.82.4ta95b": "qwen3.8max",
    "musesparkopen": "musespark1.2",
    "musewonder": "musewonder1.0",
}

REASON_SOURCES = {"logic", "proof_bench", "mysterymechanism", "biomysterybench", "sage", "aa_hle", "aa_critpt", "aa_lcr"}
EXEC_SOURCES = {"code_v3", "shishan", "vibe-code", "code-migration-v1-1", "terminal-bench-4", "terminal-bench-science", "srebench", "programbench", "skillsbench", "ioi", "swebench-multimodal", "aa_scicode"}
CORE_SOURCES = REASON_SOURCES | EXEC_SOURCES
PAREN_RE = re.compile(r"\s*[\(（]([^)）]*)[\)）]\s*$")

def parse_name_and_effort(raw_name):
    s = raw_name.strip()
    effort_bucket, effort_tag = "default", "high/max"
    m = PAREN_RE.search(s)
    if m:
        inside = m.group(1).strip().lower()
        base_name = PAREN_RE.sub("", s).strip()
        if any(k in inside for k in ("non-think", "no-think", "non-reason", "off", "无思考", "非思考")):
            effort_bucket, effort_tag = "none", "no-think"
        elif re.search(r"\blow\b|minimal", inside):
            effort_bucket, effort_tag = "low", "low"
        elif re.search(r"\bmed(ium)?\b", inside):
            effort_bucket, effort_tag = "medium", "medium"
        elif "xhigh" in inside:
            effort_bucket, effort_tag = "default", "xhigh"
        elif "max" in inside:
            effort_bucket, effort_tag = "default", "max"
        elif "high" in inside:
            effort_bucket, effort_tag = "default", "high"
        else:
            effort_bucket, effort_tag = "default", inside[:16] or "default"
    else:
        base_name = s
        low = s.lower()
        if "non-reasoning" in low or "non-thinking" in low:
            effort_bucket, effort_tag = "none", "no-think"
        elif "low-reasoning" in low:
            effort_bucket, effort_tag = "low", "low"
        else:
            effort_tag = "default"
    return base_name, effort_bucket, effort_tag

def norm_base(name):
    """Stage 1: 与存在性无关的纯文本归一化（厂商前后缀 + 量化/评测模式后缀 + 语义 ALIAS）。

    只做「同一个名字的不同写法」的折叠，绝不猜测版本号；跨名归并（是否需要目标键真实存在）
    交给 Stage 2 apply_rule_based_auto_merges()。
    """
    s = re.sub(r"^claude(?:[\s\-_]+|(?=opus|sonnet|haiku))", "", name.strip(), flags=re.I)
    # Batch-1: strip "anthropic" vendor prefix when it directly precedes opus/sonnet/haiku
    # (handles both "anthropic opus" and "anthropicopus" forms), mirroring the claude strip.
    s = re.sub(r"^anthropic[\s\-_]*(?=opus|sonnet|haiku)", "", s, flags=re.I)
    s = re.sub(r"[\s\-_·]+", "", s).lower()
    # 厂商前缀（NVIDIA 只在其后紧跟 nemotron 时剥离，避免误伤 Nvidia 自有型号名）
    s = re.sub(r"^nvidia(?=nemotron)", "", s)
    # 厂商后缀（Gemini 的 DeepMind 变体）
    s = re.sub(r"deepmind$", "", s)
    # 量化 / 评测模式后缀（可连续叠加，如 nvfp4closedbook）
    s = re.sub(r"(?:nvfp4|fp8|fp4|bf16|int8|int4|awq|gguf|closedbook|openbook)+$", "", s)
    return ALIAS.get(s, s)

def make_key(base_name, effort_bucket):
    k = norm_base(base_name)
    return k if effort_bucket == "default" else f"{k}@{effort_bucket}"


# === Unified thinking-effort SSOT (out/thinking_levels.json, schema_version 1) ===
# Canonical 7-level ordering. 'default' is NOT a level: it means "flagship / no explicit
# effort variant". Leaderboard-parenthesis noise (preview / cowork / nvfp4 / devin / manus /
# chatgpt / 05-06 / openrouter run / default ...) is always dropped, never emitted.
THINKING_CANONICAL_ORDER = ["off", "minimal", "low", "medium", "high", "xhigh", "max"]
_THINKING_OFF = {"off", "none", "no thinking", "no-thinking", "no_thinking",
                 "non-reasoning", "non reasoning", "nonreasoning",
                 "non-think", "non-thinking", "non-reason", "non_reasoning"}
_THINKING_HIGH = {"high", "think", "thinking", "reasoning"}
_THINKING_XHIGH = {"xhigh", "x-high", "x_high", "extra high", "extra_high", "extra-high", "extrahigh"}
_THINKING_SPLIT_RE = re.compile(r"[/,|;]+")
_AA_PAREN_RE = re.compile(r"\s*[\(（]([^)）]*)[\)）]\s*$")


def normalize_thinking_level(token):
    """Map one raw effort label to the strict 7-level whitelist (None => drop as noise)."""
    if not token:
        return None
    t = token.strip().lower()
    if not t:
        return None
    if t in _THINKING_OFF:
        return "off"
    if t == "minimal":
        return "minimal"
    if t == "low":
        return "low"
    if t in ("medium", "med"):
        return "medium"
    if t in _THINKING_HIGH:
        return "high"
    if t in _THINKING_XHIGH:
        return "xhigh"
    if t == "max":
        return "max"
    return None


def effort_field_to_level(eff):
    """Map a parsed effort *bucket* to a canonical level ('default' carries no level)."""
    if eff == "none":
        return "off"
    if eff in ("minimal", "low", "medium"):
        return eff
    return None


def collect_aa_thinking_and_slugs():
    """Scan data/aa/aa_rows.csv: per base_k collect explicit effort parens + raw AA slugs.

    Mapping: AA_MAP hit wins, then both paths run through norm_base() (Stage 1 归一化，
    含 ALIAS). Parentheses are split on [/,|;] and each token normalized.
    """
    aa_levels, aa_slugs = {}, {}
    path = DATA / "aa" / "aa_rows.csv"
    if not path.exists():
        return aa_levels, aa_slugs
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            slug = (r.get("model_slug") or "").strip()
            name = (r.get("model_name") or "").strip()
            if not slug:
                continue
            k = AA_MAP.get(slug)
            if not k:
                k = parse_name_and_effort(name)[0]
            k = norm_base(k)
            if not k:
                continue
            aa_slugs.setdefault(k, set()).add(slug)
            m = _AA_PAREN_RE.search(name)
            if not m:
                continue
            for tok in _THINKING_SPLIT_RE.split(m.group(1)):
                lv = normalize_thinking_level(tok)
                if lv:
                    aa_levels.setdefault(k, set()).add(lv)
    return aa_levels, aa_slugs


def _strip_effort_display(name):
    """'Mistral [medium]' -> 'Mistral' (for orphan @<effort> rows with no bare parent)."""
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", (name or "")).strip()


def _thinking_aliases(base_k, display_name, aa_slugs, free_ids):
    """Ordered, de-duplicated alias list: base_k first, then name variants / reverse ALIAS / slugs / ids."""
    aliases = [base_k]

    def _add(a):
        if a and a not in aliases:
            aliases.append(a)

    dn = (display_name or "").strip()
    if dn:
        low = dn.lower()
        dotted = re.sub(r"\s+", "-", low)   # keep dots: "qwen3.8-max"
        hyphen = dotted.replace(".", "-")   # all-hyphen: "qwen3-8-max"
        _add(dotted)
        _add(hyphen)
    for ak, tgt in ALIAS.items():
        if tgt == base_k and ak != base_k:
            _add(ak)
    for s in sorted(aa_slugs or ()):
        _add(s)
    for mid in sorted(free_ids or ()):
        _add(mid)
    return aliases


def build_thinking_levels_ssot(profiles, rows_out, free_model_ids, generated_at):
    """Aggregate per-base-model thinking levels from parent + @<effort> sub-rows + AA evidence.

    Never fabricates a level: with no evidence the model keeps thinking_levels=[] and
    default_thinking_level=None. The highest level (last in canonical order) is the default.
    Mutates every row across all profiles to carry (thinking_levels, default_thinking_level)
    for backward compatibility, then writes out/thinking_levels.json.
    """
    aa_levels, aa_slugs = collect_aa_thinking_and_slugs()

    by_base, order = {}, []
    for r in rows_out:
        bk = r["key"].split("@")[0]
        if bk not in by_base:
            by_base[bk] = {"parent": None, "subs": []}
            order.append(bk)
        if "@" in r["key"]:
            by_base[bk]["subs"].append(r)
        else:
            by_base[bk]["parent"] = r

    models = {}
    for bk in order:
        info = by_base[bk]
        levels = set()
        parent = info["parent"]
        if parent is not None:
            lv = effort_field_to_level(parent["effort"])
            if lv:
                levels.add(lv)
            for tok in _THINKING_SPLIT_RE.split(parent["effort_tags"] or ""):
                lv = normalize_thinking_level(tok)
                if lv:
                    levels.add(lv)
        for sub in info["subs"]:
            lv = effort_field_to_level(sub["effort"])
            if lv:
                levels.add(lv)
            for tok in _THINKING_SPLIT_RE.split(sub["effort_tags"] or ""):
                lv = normalize_thinking_level(tok)
                if lv:
                    levels.add(lv)
        for lv in aa_levels.get(bk, ()):  # AA explicit parentheses still count even for orphans
            levels.add(lv)
        thinking_levels = [x for x in THINKING_CANONICAL_ORDER if x in levels]
        default_thinking_level = thinking_levels[-1] if thinking_levels else None

        if parent is not None:
            display_name = parent["name"]
        elif info["subs"]:
            display_name = _strip_effort_display(info["subs"][0]["name"])
        else:
            display_name = bk

        models[bk] = {
            "name": display_name,
            "aliases": _thinking_aliases(bk, display_name, aa_slugs.get(bk, ()), free_model_ids.get(bk, ())),
            "thinking_levels": thinking_levels,
            "default_thinking_level": default_thinking_level,
        }

    def _attach(row):
        m = models.get(row["key"].split("@")[0])
        if m is not None:
            row["thinking_levels"] = list(m["thinking_levels"])
            row["default_thinking_level"] = m["default_thinking_level"]

    for prof in (profiles or {}).values():
        for row in prof.get("rows", []):
            _attach(row)
    for row in rows_out:
        _attach(row)

    ssot = {
        "schema_version": 1,
        "generated_at": generated_at,
        "canonical_order": list(THINKING_CANONICAL_ORDER),
        "models": models,
    }
    with open(OUT / "thinking_levels.json", "w", encoding="utf-8") as f:
        json.dump(ssot, f, ensure_ascii=False, indent=2)
    return ssot


VENDOR_RULES = [
    (re.compile(r"^(?:gemini|gemma)"), "Google"),
    (re.compile(r"^(?:gpt|chatgpt|o1(?:mini|preview|pro|@|$)|o3|o4)"), "OpenAI"),
    (re.compile(r"^(?:opus|sonnet|haiku|claude|(?:3\.5|3\.7|4\.1|4|3)(?:opus|sonnet|haiku))"), "Anthropic"),
    (re.compile(r"^(?:deepseek|r10528)"), "DeepSeek"),
    (re.compile(r"^(?:qwen|qwq)"), "Alibaba (Qwen)"),
    (re.compile(r"^fable"), "Fable"),
    (re.compile(r"^mythos"), "Mythos"),
    (re.compile(r"^glm"), "Zhipu (GLM)"),
    (re.compile(r"^kimi"), "Moonshot (Kimi)"),
    (re.compile(r"^minimax"), "MiniMax"),
    (re.compile(r"^grok"), "xAI"),
    (re.compile(r"^muse"), "Muse"),
    (re.compile(r"^step"), "StepFun"),
    (re.compile(r"^(?:hy3|hy4|hunyuan)"), "Tencent (Hunyuan)"),
    (re.compile(r"^(?:amazon|ergo|nova)"), "Amazon"),
    (re.compile(r"(?:nemotron|^nvidia)"), "NVIDIA"),
    (re.compile(r"^(?:mistral|codestral|devstral|magistral)"), "Mistral"),
    (re.compile(r"^mimo"), "Xiaomi (MiMo)"),
    (re.compile(r"^(?:seed|doubao)"), "ByteDance (Seed)"),
    (re.compile(r"^ernie"), "Baidu (ERNIE)"),
    (re.compile(r"^longcat"), "Meituan (LongCat)"),
    (re.compile(r"^llama"), "Meta"),
    (re.compile(r"^inkling"), "Inkling"),
    (re.compile(r"^holo"), "Holo"),
    (re.compile(r"^ornith"), "Ornith"),
    (re.compile(r"^manus"), "Manus"),
    (re.compile(r"^spark"), "iFlytek (Spark)"),
    (re.compile(r"^beam"), "Beam"),
    (re.compile(r"^sakana"), "Sakana"),
    (re.compile(r"^(?:openpangu|pangu)"), "Huawei (Pangu)"),
    (re.compile(r"^ling"), "Ant (Ling)"),
    (re.compile(r"^granite"), "IBM (Granite)"),
    (re.compile(r"^minicpm"), "ModelBest (MiniCPM)"),
    (re.compile(r"^solar"), "Upstage (Solar)"),
    (re.compile(r"^falcon"), "TII (Falcon)"),
    (re.compile(r"^microsoft"), "Microsoft"),
    (re.compile(r"^composer"), "Cursor"),
    (re.compile(r"^clef"), "Clef"),
    (re.compile(r"^decider"), "Decider"),
    (re.compile(r"^jev"), "Jev"),
    (re.compile(r"^mercury"), "Inception (Mercury)"),
    (re.compile(r"^uimate"), "UI-Mate"),
    (re.compile(r"^k2"), "K2"),
    (re.compile(r"^agentsa1"), "Agents-A1"),
    (re.compile(r"^d1\."), "d1"),
    (re.compile(r"^swe"), "SWE"),
    (re.compile(r"^dots"), "Dots"),
    (re.compile(r"^laguna"), "Laguna"),
    (re.compile(r"^llada"), "LLaDA"),
    (re.compile(r"^pokee"), "Pokee"),
    (re.compile(r"^qed"), "QED"),
]

def infer_vendor(key, name=""):
    base = (key or "").split("@")[0].lower()
    for rx, vendor in VENDOR_RULES:
        if rx.search(base):
            return vendor
    return "Other"

def make_display(base_name, effort_bucket):
    return base_name if effort_bucket == "default" else f"{base_name} [{effort_bucket}]"

def load_sources():
    reg = {}
    with open(BASE / "sources.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["id"] not in CORE_SOURCES: continue
            if r["status"] not in ("active", "guarded") and r["id"] != "programbench": continue
            wp = (r.get("weight_prior") or "").strip()
            w_val = float(wp) if wp and float(wp) > 0 else 0.03
            pool = "R" if r["id"] in REASON_SOURCES else "E"
            reg[r["id"]] = {
                "name": r["name"], "w_prior": w_val, "w": w_val,
                "pool": pool, "grade": (r.get("grade") or "B").strip(),
                "public": (r.get("public") or "public").strip(),
                "org": ORG_MAP_CORE.get(r["id"], "vals"),
                "url": (r.get("url") or "").strip(),
            }
    return reg

SOURCES = load_sources()

def load_logic():
    out = []
    d = DATA / "zhizhi/logic"
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".csv"): continue
        ver = fn[:-4]
        for r in csv.DictReader(open(d / fn, encoding="utf-8-sig")):
            raw = r["模型"]
            if "~Estimated" in raw: continue
            try: val = float(r["中位分数"])
            except Exception: continue
            bname, eb, etag = parse_name_and_effort(raw)
            out.append({"key": make_key(bname, eb), "name": make_display(bname, eb),
                        "raw_name": raw, "effort": eb, "effort_tag": etag,
                        "version": ver, "date": ver, "value": val})
    return out

TASKS = ["Simple Model(H)", "iOS+Server(I)", "Animation(J)", "Data Process(K)",
         "Metal(L)", "Science(M)", "Rust App(N)"]
GMAP = {"A+": 1.00, "A": 0.85, "B+": 0.70, "B": 0.55, "C+": 0.35, "C": 0.20, "D+": 0.10, "D": 0.00}

def grade(cell):
    c = (cell or "").strip()
    if c in ("Skip", "Pending", "", "—", "-"): return None
    if c == "Failed": return 0.0
    if c.startswith("Perfect") or c == "Pass": return 1.0
    m = re.match(r"^(?:\d+\s*/\s*)?([A-D][+]?)", c)
    return GMAP.get(m.group(1), 0.0) if m else 0.0

def load_code_v3():
    out = []
    d = DATA / "zhizhi/code_v3"
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".csv"): continue
        ver = fn[:-4]
        with open(d / fn, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            task_cols = [c for c in (reader.fieldnames or []) if c and "(" in c and ")" in c]
            if not task_cols:
                task_cols = TASKS
            for r in reader:
                pts, judged = 0.0, 0
                for t in task_cols:
                    v = grade(r.get(t, ""))
                    if v is None: continue
                    judged += 1; pts += v
                if judged < 5: continue
                bname, eb, etag = parse_name_and_effort(r["Model"])
                out.append({"key": make_key(bname, eb), "name": make_display(bname, eb),
                            "raw_name": r["Model"], "effort": eb, "effort_tag": etag,
                            "version": ver, "date": ver, "value": 100.0 * pts / judged})
    return out

def load_shishan():
    d = json.load(open(DATA / "shishan/assessment_data.json", encoding="utf-8"))
    obs, models, items = [], [], set()
    for slug, v in d.items():
        if v.get("disputed"): continue
        models.append(v["name"])
        for t in v["topics"]:
            obs.append((v["name"], t["id"], 1 if t["verdicts"].startswith("W") else 0))
            items.add(t["id"])
    th = {m: 0.0 for m in models}; b = {i: 0.0 for i in items}
    sig = lambda z: 1 / (1 + math.exp(-z))
    for _ in range(3000):
        gt = {m: 0.0 for m in models}; gb = {i: 0.0 for i in items}
        for m, i, y in obs:
            r = y - sig(th[m] - b[i]); gt[m] += r; gb[i] -= r
        for m in models: th[m] += 0.08 * (gt[m] - 0.6 * th[m])
        for i in items:  b[i]  += 0.08 * (gb[i] - 0.6 * b[i])
    shift = sum(b.values()) / len(b)
    out = []
    for slug, v in d.items():
        if v.get("disputed"): continue
        bname, eb, etag = parse_name_and_effort(v["name"])
        out.append({"key": make_key(bname, eb), "name": make_display(bname, eb),
                    "raw_name": v["name"], "effort": eb, "effort_tag": "high/max",
                    "version": "board", "date": (v.get("date") or "")[:10],
                    "value": 100.0 * sig(th[v["name"]] - shift)})
    return out

_VENDOR_PREFIX_RE = re.compile(r"^[^/\s]+/")
_DATE8_SUFFIX_RE = re.compile(r"[-_]?(?:19|20)\d{6}$")
_DATE4_SUFFIX_RE = re.compile(r"[-_](\d{4})$")
_THINK_SUFFIX_RE = re.compile(
    r"[-_](?=(?:thinking|reasoning|low|medium|high|xhigh|max|minimal)$)", re.I)


def _fallback_vals_canon(raw_model):
    """v3.21: canonicalize an unmapped Vals model id with zero per-model table.

    Structural pipeline: vendor prefix -> '_' to '-' -> date suffix ->
    version hyphen to dot ('4-7' -> '4.7') -> thinking-tier hyphen to space
    (so canon_expanded_name's trailing-effort parser can still emit
    '@low' / '@medium') -> canon_expanded_name.
    """
    s = (raw_model or "").strip()
    s = _VENDOR_PREFIX_RE.sub("", s)
    s = s.replace("_", "-")
    s = _DATE8_SUFFIX_RE.sub("", s)
    m = _DATE4_SUFFIX_RE.search(s)
    if m:
        mm, dd = int(m.group(1)[:2]), int(m.group(1)[2:])
        if 1 <= mm <= 12 and 1 <= dd <= 31:
            s = s[:m.start()]
    s = re.sub(r"(?<![0-9])(\d)-(\d)(?![0-9])", r"\1.\2", s)
    s = _THINK_SUFFIX_RE.sub(" ", s)
    return canon_expanded_name(s)


def load_vals():
    agg = {}
    for r in csv.DictReader(open(DATA / "vals/vals_rows.csv", encoding="utf-8-sig")):
        if r["slug"] not in CORE_SOURCES: continue
        name = VALS_MAP.get(r["model"])
        if name:
            bname, eb, etag = parse_name_and_effort(name)
            k, disp, etag = make_key(bname, eb), make_display(bname, eb), "default"
        else:
            # v3.21: dynamic fallback - an unmapped Vals id is canonicalized
            # structurally (vendor/date/version/thinking suffix), never by
            # hardcoding a model name. Keep the parsed effort bucket and tag.
            k, disp, eb, etag = _fallback_vals_canon(r["model"])
            if not k or len(k) < 3:
                continue
        try: acc = float(r["accuracy"])
        except Exception: continue
        a = agg.setdefault(r["slug"], {})
        cur = a.get(k)
        if cur is None or acc > cur["value"]:
            a[k] = {"key": k, "name": disp, "raw_name": r["model"],
                    "effort": eb, "effort_tag": etag,
                    "version": r.get("updated", ""), "date": (r.get("updated") or "")[:10], "value": acc}
    return {s: list(v.values()) for s, v in agg.items()}

def load_aa():
    agg = {}
    for r in csv.DictReader(open(DATA / "aa/aa_rows.csv", encoding="utf-8-sig")):
        if r["source_id"] not in CORE_SOURCES: continue
        k = AA_MAP.get(r["model_slug"])
        if k:
            k = norm_base(k)
            bname, eb, etag = parse_name_and_effort(r["model_name"])
            disp = bname
        else:
            # v3.21: dynamic fallback for unmapped AA slugs. Drop the
            # leaderboard's ", Default Fallback" marker, canonicalize the
            # display name, and keep non-default tiers (@low / @medium) so a
            # variant can never overwrite the default model's evidence.
            clean_nm = re.sub(r",\s*Default Fallback", "", r["model_name"] or "").strip()
            k, disp, eb, etag = canon_expanded_name(clean_nm)
            if not k or len(k) < 3:
                continue
        try: val = float(r["score"])
        except Exception: continue
        agg.setdefault(r["source_id"], []).append({
            "key": k, "name": disp, "raw_name": r["model_slug"],
            "effort": eb, "effort_tag": etag,
            "version": "aa-live", "date": (r.get("fetched_at") or "")[:10], "value": val})
    return agg

HARNESS_RE = re.compile(r"\s*\((?:codex|claude[\s\-]code|mini-swe-agent|mcp-atlas|swe-agent|gemini cli|openhands|opencode|muse[\s\-]code|grok[\s\-]build|antigravity[\s\-](?:sdk|cli)|deepseek[\s\-]harness|kimi[\s\-]code[\s\-]cli|mistral[\s\-]vibe|terminus[\s\-]2|0902|dsh|max,\s*dsh|0\.99|adaptive|thinking|default)\)", re.I)
TRAIL_EFF_RE = re.compile(r"\s+(?:xhigh|high|max|medium|low|minimal)$", re.I)
CLAUDE_PREF_RE = re.compile(r"^claude[\s\-_]+", re.I)
EFF_MAP_CANON = {
    "deepseekv4.1flash1017": "DeepSeek V4.1 Flash 1017",
    "deepseekv4.1flash": "DeepSeek V4.1 Flash",
    "gemini4neon": "Gemini 4 Neon",
    "gemini4carbon": "Gemini 4 Carbon",
    "gemini4argon": "Gemini 4 Argon",
    "gemini4hydrogen": "Gemini 4 Hydrogen",
    "gpt6.2astra": "GPT-6.2 Astra",
    "gpt6.3astra": "GPT-6.3 Astra",
    "gpt6.2sol": "GPT-6.2 Sol",
    "gpt6.1sol": "GPT-6.1 Sol",
    "gpt6.1terra": "GPT-6.1 Terra",
    "gpt6astra": "GPT-6 Astra",
    "gpt6sol": "GPT-6 Sol",
    "fable5.2": "Fable 5.2",
    "fable5.1": "Fable 5.1",
    "fable5": "Fable 5",
    "opus5.5": "Opus 5.5",
    "opus5": "Opus 5",
    "sonnet5.5": "Sonnet 5.5",
    "haiku5.5": "Haiku 5.5",
    "qwen4max": "Qwen4-Max",
    "kimik3.1pro": "Kimi-K3.1-Pro",
    "kimik3": "Kimi-K3",
    "minimaxm4": "MiniMax-M4",
    "glm5.4": "GLM-5.4",
    "glm5.3": "GLM-5.3",
    "grok4.7": "Grok 4.7",
    "qwen3.8flashnext": "Qwen3.8-Flash-Next",
    "qwen3.7max": "Qwen3.7-Max",
}

def canon_expanded_name(raw_name):
    s = raw_name.strip()
    # Handle agent+model format like "TianxiCode + Deepseek-v4.1-Flash"
    if " + " in s:
        s = s.split(" + ", 1)[1].strip()
    # Strip trailing metadata notes from Steel.dev rows
    for sep in (" Direct technical report", " Official ", " Verified via", " Technical Report", " Sierra Research", " τ-bench"):
        if sep in s:
            s = s.split(sep, 1)[0].strip()
    s = HARNESS_RE.sub("", s).strip()
    bname, eb, etag = parse_name_and_effort(s)
    # Also detect trailing effort words without parens (e.g. "Gemini 4 Neon xhigh")
    m = TRAIL_EFF_RE.search(bname)
    if m:
        ew = m.group(0).strip().lower()
        bname = TRAIL_EFF_RE.sub("", bname).strip()
        if eb == "default":
            if ew in ("low", "minimal"):
                eb, etag = "low", ew
            elif ew == "medium":
                eb, etag = "medium", "medium"
            else:
                etag = ew
    bname = CLAUDE_PREF_RE.sub("", bname).strip()
    # Normalize "Muse Wonder" -> keep distinct from "Muse Wonder Full"
    k = make_key(bname, eb)
    base_k = k.split("@")[0]
    disp = EFF_MAP_CANON.get(base_k, bname)
    return k, make_display(disp, eb), eb, etag

def load_expanded():
    exp_dir = DATA / "expanded"
    mf = exp_dir / "_manifest.json"
    if not mf.exists():
        return {}
    agg = {}
    for item in json.load(open(mf, encoding="utf-8")):
        sid = item["id"]
        fp = exp_dir / f"{sid}.json"
        if not fp.exists():
            continue
        doc = json.load(open(fp, encoding="utf-8"))
        org = doc["org"]
        pool = doc["pool"]
        # Batch-1 robustness: accept both bool and string ("public"/"private") public flags,
        # prefer doc-provided name/url, and register the board under SOURCES for downstream caps.
        pub_raw = doc.get("public", False)
        is_pub = (pub_raw is True) or (isinstance(pub_raw, str) and pub_raw.strip().lower() == "public")
        SOURCES[sid] = {
            "name": doc.get("name") or doc.get("note") or sid,
            "w_prior": 0.02 if is_pub else 0.05,
            "w": 0.02 if is_pub else 0.05,
            "pool": pool,
            "grade": "B" if is_pub else "B+",
            "public": "public" if is_pub else "private",
            "org": org,
            "url": doc.get("url") or EXPANDED_URLS.get(org, ""),
        }
        # Batch-1 robustness: drop corrupted negative raw scores (e.g. swe-bench-live -9761.67)
        # so a poisoned data source can never enter the scale.
        vals = []
        for raw_m, val in doc.get("scores", {}).items():
            try:
                fv = float(val)
            except Exception:
                continue
            if fv < 0:
                continue
            vals.append((raw_m, fv))
        if not vals:
            continue
        # Batch-1 robustness: heavy-tail exponential boards (max>500 and max/median>10) are log1p'd
        # so val/anchor is not amplified ~100x. log1p is monotonic, so per-key max-dedup stays correct.
        # (Verified: only bl_lisanbench (max 11089) triggers among all 96 boards; lmarena/andon do not.)
        arr = [v for _, v in vals]
        if len(arr) >= 5:
            mx = max(arr)
            med = statistics.median(arr)
            if mx > 500 and mx / max(med, 1e-6) > 10.0:
                vals = [(rm, math.log1p(v)) for rm, v in vals]
        dedup = {}
        for raw_m, fv in vals:
            k, disp, eb, etag = canon_expanded_name(raw_m)
            if not k or len(k) < 3:
                continue
            cur = dedup.get(k)
            if cur is None or fv > cur["value"]:
                dedup[k] = {
                    "key": k, "name": disp, "raw_name": raw_m,
                    "effort": eb, "effort_tag": etag,
                    "version": "exp-live", "date": "2026-12-05", "value": fv,
                }
        if len(dedup) >= 5:
            agg[sid] = list(dedup.values())
    return agg

# === Stage 2: existence-validated auto-merge engine =========================
# Six generic rules. Every rule is *validated against the live key universe*
# (the target key must actually exist and carry enough evidence), so a rule can
# never invent a model or swallow a legitimately distinct SKU. Merges are
# transitively closed first, then rewritten in place (effort suffix preserved).
RULE_A_SIZE_RE = re.compile(r"^(.+?)(?:[1-9]\d{1,3}b|[1-9](?:\.\d+)?t)(?:a\d+(?:\.\d+)?b)?$")
RULE_B_MOE_RE = re.compile(r"\d+b$")
RULE_C_QWEN_FLAGSHIP_RE = re.compile(r"^qwen\d+(?:\.\d+)?$")
RULE_D2_THINK_RE = re.compile(r"(?:thinking|reasoning)$")
RULE_F_DATE_RE = re.compile(r"20\d{2}(\d{4})$")

RULE_LABELS = {
    "A": "参数量/MoE后缀→基座",
    "B": "总参数量→完整MoE键",
    "C": "Qwen旗舰省称→Max",
    "D1": "-it 量化变体→基座",
    "D2": "思考档后缀→基座",
    "E": "1.0 无版本尾巴",
    "F": "8位日期→4位日期",
}


def apply_rule_based_auto_merges(logic_ok, code_ok, shi_rows, vals):
    """Stage 2: 存在性校验自动归并。就地重写 r["key"]（保留 @effort 后缀）。

    统计全部活跃源（logic / code_v3 / shishan / 各 vals 源）的 src_cnt[bk] 与
    has_think_tag，按 6 条通用规则计算合并映射 → 传递闭包 → 一步到位重写。
    """
    stream = []   # (source_id, row)
    for _ver, rs in logic_ok.items():
        stream.extend(("logic", r) for r in rs)
    for _ver, rs in code_ok.items():
        stream.extend(("code_v3", r) for r in rs)
    stream.extend(("shishan", r) for r in shi_rows)
    for slug, rs in vals.items():
        stream.extend((slug, r) for r in rs)

    src_of, has_think_tag = {}, {}
    for sid, r in stream:
        bk = r["key"].split("@")[0]
        src_of.setdefault(bk, set()).add(sid)
        et = (r.get("effort_tag") or "").lower()
        if "think" in et or "reason" in et:
            has_think_tag[bk] = True
    src_cnt = {k: len(v) for k, v in src_of.items()}
    keys = sorted(src_cnt)

    merges = {}   # source_key -> (target_key, rule_id)

    def _add(src_k, tgt_k, rule):
        if src_k != tgt_k and src_k not in merges:
            merges[src_k] = (tgt_k, rule)

    for bk in keys:
        # Rule A: 参数量 / MoE 尾巴（...550ba55b / ...2.4ta95b / ...n120ba12b）
        m = RULE_A_SIZE_RE.match(bk)
        if m:
            base = m.group(1)
            if src_cnt.get(base, 0) >= 2:
                _add(bk, base, "A")
                continue
        # Rule B: 只有总参数量尾巴（...397b）且库内存在唯一的完整 MoE 键（...397ba17b）
        if RULE_B_MOE_RE.search(bk):
            cand = [k for k in keys if re.fullmatch(re.escape(bk) + r"a\d+(?:\.\d+)?b", k)]
            if len(cand) == 1:
                _add(bk, cand[0], "B")
                continue
        # Rule C: Qwen 旗舰省称（qwen3.7 → qwen3.7max）
        if RULE_C_QWEN_FLAGSHIP_RE.match(bk) and (bk + "max") in src_cnt:
            _add(bk, bk + "max", "C")
            continue
        # Rule D1: -it 量化变体（gemma431bit → gemma431b）
        if bk.endswith("it") and bk[:-2] in src_cnt:
            _add(bk, bk[:-2], "D1")
            continue
        # Rule D2: 思考/推理档后缀（...thinking / ...reasoning），基座须有思考档证据或足够覆盖
        m = RULE_D2_THINK_RE.search(bk)
        if m:
            base = bk[:m.start()]
            if base in src_cnt and (has_think_tag.get(base) or src_cnt[base] >= 4):
                _add(bk, base, "D2")
                continue
        # Rule E: 1.0 无版本尾巴（ergo1.0 / museember1.0 / musewonder1.0）→ 归并到 src_cnt 更多的一方
        if bk.endswith("1.0"):
            cand = ALIAS.get(bk[:-3], bk[:-3])
            if cand in src_cnt and cand != bk:
                if src_cnt[cand] > src_cnt[bk]:
                    _add(bk, cand, "E")
                elif src_cnt[bk] > src_cnt[cand]:
                    _add(cand, bk, "E")
                else:
                    _add(bk, cand, "E")
                continue
        # Rule F: 8 位日期 → 4 位日期键（...flash20261017 → ...flash1017）
        fb = RULE_F_DATE_RE.sub(r"\1", bk)
        if fb != bk and fb in src_cnt:
            _add(bk, fb, "F")

    # 传递闭包：链式合并一步到位（如 qwen3.82.4ta95b → qwen3.8 → qwen3.8max）
    resolved = {}
    for k in merges:
        tgt, rule = merges[k]
        seen = {k}
        while tgt in merges and tgt not in seen:
            seen.add(tgt)
            tgt = merges[tgt][0]
        resolved[k] = (tgt, rule)

    rewritten = 0
    for _sid, r in stream:
        base, _at, eff = r["key"].partition("@")
        if base not in resolved:
            continue
        new_base, _rule = resolved[base]
        new_key = f"{new_base}@{eff}" if eff else new_base
        if new_key != r["key"]:
            r["key"] = new_key
            rewritten += 1

    print("\n=== [Auto-Merge Rules] Stage 2 存在性校验自动归并 ===")
    for src_k in sorted(resolved):
        tgt, rule = resolved[src_k]
        print(f"  [Rule {rule}] {src_k} -> {tgt} "
              f"(src_cnt {src_cnt.get(src_k, 0)} -> {src_cnt.get(tgt, 0)}) | {RULE_LABELS[rule]}")
    print(f"  命中 {len(resolved)} 条自动规则合并 | 重写 {rewritten} 行")
    return resolved


def usable_versions(rows):
    by_ver = {}
    for r in rows: by_ver.setdefault(r["version"], []).append(r)
    return {v: rs for v, rs in sorted(by_ver.items())
            if any(r["key"] == ANCHOR_KEY for r in rs) and len(rs) >= MIN_MODELS_PER_VERSION}

def fit_1d_robust(items, min_n=4, k=2.0, floor=0.25, rounds=8):
    if not items: return None
    w0 = [it[0] for it in items]
    rs = [it[1] for it in items]
    tw = sum(w0)
    if tw <= 0: return None
    s = sum(w * r for w, r in zip(w0, rs)) / tw
    if len(items) < min_n: return s
    fac = [1.0] * len(items)
    for _ in range(rounds):
        wf = [w0[i] * fac[i] for i in range(len(items))]
        s_new = sum(wf[i] * rs[i] for i in range(len(items))) / sum(wf)
        res = [abs(rs[i] - s_new) for i in range(len(items))]
        med = statistics.median(res)
        # Standard MAD of the residuals (scale factor 1.4826 for consistency with sigma).
        # The old code took a second MAD around the absolute residuals (double MAD), which
        # systematically under-estimated the scale and over-truncated frontier models.
        scale = 1.4826 * med if med > 0 else math.sqrt(sum(w0[i] * res[i] ** 2 for i in range(len(items))) / tw)
        if scale <= 1e-9:
            s = s_new; break
        new_fac = [min(1.0, max(floor, k * scale / res[i])) if res[i] > 1e-9 else 1.0 for i in range(len(items))]
        delta = max(abs(new_fac[i] - fac[i]) for i in range(len(items)))
        fac, s = new_fac, s_new
        if delta < 1e-3: break
    return s

def quantile(sv, frac):
    i = (len(sv) - 1) * frac
    lo = int(i); hi = min(lo + 1, len(sv) - 1)
    return sv[lo] + (sv[hi] - sv[lo]) * (i - lo)

def jenks_cuts(values, k=4):
    vs = sorted(values)
    cuts = [quantile(vs, i / (k - 1)) for i in range(k)]
    for _ in range(300):
        groups = [[] for _ in range(k)]
        for x in vs:
            groups[min(range(k), key=lambda i: abs(x - cuts[i]))].append(x)
        new = [statistics.mean(g) if g else cuts[i] for i, g in enumerate(groups)]
        if all(abs(a - b) < 1e-12 for a, b in zip(new, cuts)): break
        cuts = new
    groups = [g for g in groups if g]
    return sorted([(groups[i][-1] + groups[i + 1][0]) / 2 for i in range(len(groups) - 1)], reverse=True)

def fcm_1d_cuts(vals, k, m=2.0, iters=120):
    """连续 1D Fuzzy C-Means 软聚类切点（零硬编码区间与模型名）。

    在 Winsorized [p02, p98] 区间上均匀初始化 k 个质心，按标准 FCM 隶属度迭代
    （模糊指数 m、收敛阈值 1e-7），返回相邻质心的中点（降序、3 位小数）。
    连续隶属度使切点对单点增减不敏感，根治离散 Fisher-Jenks 的双稳态相变塌缩。
    """
    xs = sorted(vals)
    if len(xs) <= k:
        return sorted(xs, reverse=True)[:max(0, k - 1)]
    lo, hi = quantile(xs, 0.02), quantile(xs, 0.98)
    if hi <= lo:  # 退化（全体几乎同分）时回退到极值区间
        lo, hi = xs[0], xs[-1]
    centers = [lo + (hi - lo) * (c + 0.5) / k for c in range(k)]
    exp_p = 2.0 / (m - 1.0)
    for _ in range(iters):
        num = [0.0] * k
        den = [0.0] * k
        for x in xs:
            dists = [max(abs(x - mu), 1e-6) for mu in centers]
            inv = [dd ** (-exp_p) for dd in dists]
            inv_sum = sum(inv)
            for c in range(k):
                u_m = (inv[c] / inv_sum) ** m
                num[c] += u_m * x
                den[c] += u_m
        new_c = [num[c] / den[c] if den[c] > 1e-12 else centers[c] for c in range(k)]
        delta = max(abs(new_c[c] - centers[c]) for c in range(k))
        centers = new_c
        if delta < 1e-7:
            break
    centers.sort(reverse=True)
    return [(centers[c] + centers[c + 1]) / 2.0 for c in range(k - 1)]

FAMILY_CAP = {
    "R": {"aa": 0.45, "vals": 0.50, "zhizhi": 0.35},
    "E": {"vals": 0.72, "zhizhi": 0.35, "shishan": 0.30, "aa": 0.15},
}

# v3.11 continuous empirical-Bayes anti-inflation: a sparse-evidence axis is
# pulled toward the multi-org median prior with pseudo-count EB_TAU. EB_FULL is
# the weight above which an axis counts as fully covered.
EB_TAU = 0.035
EB_FULL = 0.07


def _all_public(sids):
    """True when every backing board is public.

    Local SOURCES stores string flags ("public"/"private"), but bool True is
    accepted too; bool("private") would be True, so strings must be compared.
    """
    if not sids:
        return False
    return all((SOURCES[s]["public"] is True) or (SOURCES[s]["public"] == "public") for s in sids)


def _sparse_evidence(n_orgs, w_sum, all_pub):
    """An axis is sparse when its total weight is thin for its org/board shape."""
    return (w_sum < EB_FULL) or (n_orgs == 1 and w_sum < 0.12) or (all_pub and w_sum < 0.08)


def stabilize_new_model_sparse_axis(R, E, wR, wE, n_oR, n_oE, age_days,
                                    delta_fam=0.0, max_days=15, full_w=0.30,
                                    min_gap=0.05):
    """v3.21: 15-day new-model dual-axis completion for a sparse single axis.

    A just-released model often has solid evidence on one axis and a thin
    handful of boards on the other. Its two axes must agree on the same
    checkpoint, so the sparse axis is pulled toward the opposite axis (offset
    by the family's inherited R-E skew, clamped to +-0.08) with a
    freshness-decayed pseudo-count tau. No model name, date or tier interval is
    hardcoded: the window, freshness and weights are all parameters.

    Returns (R, E, note); the note is '' when nothing moved.
    """
    try:
        age = float(age_days)
    except (TypeError, ValueError):
        return R, E, ""
    if R is None or E is None or not (0 <= age < max_days):
        return R, E, ""
    fresh = (max_days - age) / float(max_days)
    d_fam = max(-0.08, min(0.08, float(delta_fam or 0.0)))
    # Sparse R: only when E is the better-covered side and backed by >= 2 orgs.
    if wR < full_w and wE > wR and n_oE >= 2:
        r_prior = E + d_fam
        if R < r_prior - min_gap:
            tau = min(wE, full_w - wR) * fresh
            if tau > 1e-12:
                r_new = (wR * R + tau * r_prior) / (wR + tau)
                if r_new - R > 0.01:
                    return r_new, E, f"R新模型双轴补全({R:.2f}→{r_new:.2f})"
    # Sparse E: exact mirror.
    if wE < full_w and wR > wE and n_oR >= 2:
        e_prior = R - d_fam
        if E < e_prior - min_gap:
            tau = min(wR, full_w - wE) * fresh
            if tau > 1e-12:
                e_new = (wE * E + tau * e_prior) / (wE + tau)
                if e_new - E > 0.01:
                    return R, e_new, f"E新模型双轴补全({E:.2f}→{e_new:.2f})"
    return R, E, ""


def publisher_of(sid):
    return SOURCES.get(sid, {}).get("org", ORG_MAP_CORE.get(sid, "other"))

def spearman_rho(xs, ys):
    n = len(xs)
    if n < 4: return 0.0
    def ranks(vals):
        order = sorted(range(n), key=lambda i: vals[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return num / (dx * dy) if dx > 1e-12 and dy > 1e-12 else 0.0

def _average_ranks(vals):
    """1-based average ranks with tie handling (shared by weighted Spearman)."""
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    r = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def weighted_spearman_rho(xs, ys, ws):
    """Weighted Spearman rho = weighted Pearson correlation of average ranks.

    Falls back to the unweighted spearman_rho when the weights are degenerate.
    """
    if sum(ws) <= 1e-12:
        return spearman_rho(xs, ys)
    n = len(xs)
    if n < 4:
        return 0.0
    rx, ry = _average_ranks(xs), _average_ranks(ys)
    sw = sum(ws)
    mx = sum(w * a for w, a in zip(ws, rx)) / sw
    my = sum(w * b for w, b in zip(ws, ry)) / sw
    num = sum(w * (a - mx) * (b - my) for w, a, b in zip(ws, rx, ry))
    dx = math.sqrt(sum(w * (a - mx) ** 2 for w, a in zip(ws, rx)))
    dy = math.sqrt(sum(w * (b - my) ** 2 for w, b in zip(ws, ry)))
    return num / (dx * dy) if dx > 1e-12 and dy > 1e-12 else 0.0


def error_obs_weight(pred, n_rest):
    """Frontier + coverage weight for one LOO error observation.

    Level weight is a logistic in the predicted score (frontier ~1.0 gets ~10x the
    weight of a ~0.2 tail model); coverage factor n_rest/(n_rest+5) smoothly down-
    weights models backed by few boards.
    """
    z = max(-20.0, min(20.0, -3.2 * (pred - 0.95)))
    w_level = 0.12 + 3.88 / (1.0 + math.exp(z))
    w_cov = n_rest / (n_rest + 5.0)
    return w_level * w_cov


def apply_pw_map(x, spec):
    """Apply a 2-tuple linear (a, b) or 4-tuple monotone piecewise-linear map.

    4-tuple spec is (a, b, kx, ky): piecewise linear through the knots (kx[j], ky[j]),
    linearly extrapolated with the first/last segment slope outside the knot range.
    The (a, b) head is kept as the linear fallback.
    """
    if not spec:
        return x
    if len(spec) == 2:
        a, b = spec
        return a * x + b
    a, b, kx, ky = spec
    if len(kx) < 2:
        return a * x + b
    if x <= kx[0]:
        span = kx[1] - kx[0]
        slope = (ky[1] - ky[0]) / span if span > 1e-12 else a
        return ky[0] + slope * (x - kx[0])
    if x >= kx[-1]:
        span = kx[-1] - kx[-2]
        slope = (ky[-1] - ky[-2]) / span if span > 1e-12 else a
        return ky[-1] + slope * (x - kx[-1])
    for j in range(len(kx) - 1):
        if kx[j] <= x <= kx[j + 1]:
            span = kx[j + 1] - kx[j]
            t = (x - kx[j]) / span if span > 1e-12 else 0.0
            return ky[j] + t * (ky[j + 1] - ky[j])
    return a * x + b


def cap_per_model_org_items(items, org_cap=0.45):
    """Cap one model's per-org weight share inside a pool while keeping total weight.

    items: [(w, r)] or [(w, r, source_id)]. Orgs come from SOURCES[s]["org"].
    With >= 2 independent orgs the cap is max(org_cap, 1/len(orgs)+0.05), enforced by
    at most 10 rebalancing rounds. Returns [(w_capped, r), ...].
    """
    if not items:
        return []
    rows = [(float(it[0]), it[1], it[2] if len(it) > 2 else None) for it in items]
    tot = sum(w for w, _, _ in rows)
    if tot <= 0:
        return [(w, r) for w, r, _ in rows]
    org_idx = {}
    for i, (_, _, s) in enumerate(rows):
        org = SOURCES.get(s, {}).get("org", "other") if s is not None else "other"
        org_idx.setdefault(org, []).append(i)
    if len(org_idx) < 2:
        return [(w, r) for w, r, _ in rows]
    cap = max(org_cap, 1.0 / len(org_idx) + 0.05)
    ws = [w for w, _, _ in rows]
    for _ in range(10):
        over = {}
        for org, idxs in org_idx.items():
            osum = sum(ws[i] for i in idxs)
            if osum > cap * tot + 1e-12:
                over[org] = osum
        if not over:
            break
        for org, osum in over.items():
            sc = cap * tot / osum
            for i in org_idx[org]:
                ws[i] *= sc
        slack = tot - sum(ws)
        if slack > 1e-12:
            free = [i for i in range(len(ws)) if all(i not in org_idx[o] for o in over)]
            fw = sum(ws[i] for i in free)
            if free and fw > 1e-12:
                for i in free:
                    ws[i] += slack * ws[i] / fw
            else:
                for i in range(len(ws)):
                    ws[i] += slack / len(ws)
    return [(ws[i], rows[i][1]) for i in range(len(rows))]


def cap_per_model_public_items(items, pub_ratio=PUBLIC_POOL_CAP):
    """Cap one model's public-source weight share on an axis at pub_ratio * private.

    items: [(w, r)] or [(w, r, source_id)]. Once a private board backs the axis,
    public boards are rescaled proportionally so their total weight never exceeds
    pub_ratio times the private total (single-model anti-inflation). A pure-public
    axis is returned untouched: it is handled by the _all_public EB shrink instead.
    """
    if not items:
        return []
    rows = [(float(it[0]), it[1], it[2] if len(it) > 2 else None) for it in items]

    def is_pub(s):
        flag = SOURCES.get(s, {}).get("public") if s is not None else None
        return flag is True or flag == "public"

    w_priv = sum(w for w, _, s in rows if not is_pub(s))
    w_pub = sum(w for w, _, s in rows if is_pub(s))
    if w_priv <= 0 or w_pub <= 0 or w_pub <= pub_ratio * w_priv + 1e-12:
        return [(w, r, s) if s is not None else (w, r) for w, r, s in rows]
    scale = (pub_ratio * w_priv) / w_pub
    return [((w * scale if is_pub(s) else w), r, s) if s is not None else
            ((w * scale if is_pub(s) else w), r) for w, r, s in rows]


# Version token for same-series monotonicity audit. The optional v prefix and the
# digit/dot boundaries keep "4.1.2" from being mis-read as "1.2".
_VERSION_TOKEN_RE = re.compile(r"(?<![\d.])[vV]?(\d+(?:\.\d+)?)(?![\d.])")


def series_version(name):
    """Return (version-stripped family skeleton, float version) for a model name.

    Versions are compared as floats, so "4.20" (4.2) is correctly older than "4.5"
    instead of sorting after it as a string. 4-digit date suffixes (0423 / 0813 /
    1017) are dropped from the skeleton, while parameter counts (235b, a22b) and
    context sizes (128k) stay in it (different sizes are different SKUs) and are
    never returned as the version. Returns (skeleton, None) when the name carries
    no genuine version.
    """
    ver = None
    kept, last = [], 0
    for m in _VERSION_TOKEN_RE.finditer(name):
        num = m.group(1)
        start, end = m.span(1)
        nxt = name[end:end + 1].lower()
        prev = name[start - 1:start].lower() if start else ""
        int_part = num.split(".")[0]
        is_param = nxt in ("b", "k") or (prev == "a" and nxt == "b")
        is_date = "." not in num and len(int_part) >= 4
        if is_param:
            continue                      # 规格标识：留在骨架里，不当版本
        kept.append(name[last:m.start()])
        last = m.end()
        if not is_date and ver is None:    # 日期后缀只从骨架移除
            ver = float(num)
    kept.append(name[last:])
    skeleton = re.sub(r"[^a-z0-9]+", " ", " ".join(kept).lower()).strip()
    return skeleton, ver


def build_version_audit(rows, per_source, w_R, w_E):
    """Read-only same-series version-monotonicity audit (never edits scores).

    Groups default-effort models by (vendor, version-stripped skeleton), orders
    each family by float version, and flags every older->newer pair with
    newer_score - older_score < -0.01. h2h_R / h2h_E report the NEWER model's raw
    board wins-losses against the older one over shared active boards, e.g.
    "2W-3L/5" (ties stay in the denominator).
    """
    scored = []
    for r in rows:
        if r.get("effort") != "default":
            continue
        avail = r.get("avail")
        if avail == "双池":
            vals = [float(r[f]) for f in ("S_plan", "S_exec") if r.get(f) not in ("", None)]
        elif avail == "仅执行":
            vals = [float(r["S_exec"])] if r.get("S_exec") not in ("", None) else []
        else:  # 仅推理
            vals = [float(r["S_plan"])] if r.get("S_plan") not in ("", None) else []
        if not vals:
            continue
        skel, ver = series_version(r["name"])
        if ver is None:
            continue
        is_prev_ver = bool(re.search(r"\bpreview\b", r["name"], re.I))
        fam_skel = re.sub(r"\s+", " ", re.sub(r"\bpreview\b", "", skel)).strip()
        scored.append({"key": r["key"], "name": r["name"], "vendor": r.get("vendor", "Other"),
                       "tier": r.get("tier", "?"), "score": max(vals),
                       "family": fam_skel, "version": ver, "is_preview": is_prev_ver})

    families = {}
    for m in scored:
        families.setdefault((m["vendor"], m["family"]), []).append(m)

    def h2h(pool_sids, key_old, key_new):
        wins = losses = n = 0
        for sid in pool_sids:
            by = per_source.get(sid, {})
            ro, rn = by.get(key_old), by.get(key_new)
            if not ro or not rn:
                continue
            if ro.get("effort") != "default" or rn.get("effort") != "default":
                continue
            try:
                vo, vn = float(ro.get("value")), float(rn.get("value"))
            except (TypeError, ValueError):
                continue
            n += 1
            if vn > vo:
                wins += 1
            elif vn < vo:
                losses += 1
        return f"{wins}W-{losses}L/{n}"

    checked = 0
    inversions = []
    def ord_key(m):
        # v3.17: preview ranks before its formal sibling at the same version so the
        # preview -> formal pair is audited instead of being skipped as a tie.
        return (m["version"], 0 if m["is_preview"] else 1)

    for (vendor, fam), ms in families.items():
        ms = sorted(ms, key=lambda m: ord_key(m) + (m["key"],))
        for i, old in enumerate(ms):
            for new in ms[i + 1:]:
                if ord_key(new) <= ord_key(old):
                    continue
                checked += 1
                delta = new["score"] - old["score"]
                if delta >= -0.01:
                    continue
                inversions.append({
                    "family": f"{vendor}: {fam}",
                    "older_name": old["name"], "newer_name": new["name"],
                    "older_tier": old["tier"], "newer_tier": new["tier"],
                    "older_score": round(old["score"], 3), "newer_score": round(new["score"], 3),
                    "delta": round(delta, 3),
                    "h2h_R": h2h(list(w_R), old["key"], new["key"]),
                    "h2h_E": h2h(list(w_E), old["key"], new["key"]),
                })
    inversions.sort(key=lambda x: (x["delta"], x["family"], x["older_name"], x["newer_name"]))
    return {"checked_pairs": checked, "inversions_count": len(inversions), "inversions": inversions}


def calibrate_pool_weights(pool_parts, pool_sids, pool_name="R", single_cap=SINGLE_POOL_CAP, public_cap=PUBLIC_POOL_CAP):
    """闭环锁尺 RMA 仿射去偏 + 阻尼 LOO-IRLS + 单源/同机构权重上限校准。
    返回 (weights, affine_map, reliability_metrics, pool_nrmse, piecewise_map)。
    """
    by_src = {s: [] for s in pool_sids}
    for mk, items in pool_parts.items():
        for r, s in items:
            by_src[s].append(r)
    active = [s for s in pool_sids if len(by_src[s]) >= 3]
    if not active:
        eq = {s: 1.0 / max(1, len(pool_sids)) for s in pool_sids}
        ident = {s: (1.0, 0.0) for s in pool_sids}
        return eq, ident, {}, 0.0, dict(ident)

    fam_caps = FAMILY_CAP.get(pool_name, {})

    def cap_norm(weights):
        v = {k: max(1e-6, float(val)) for k, val in weights.items()}
        pub_keys = {k for k in v if SOURCES.get(k, {}).get("public") == "public"}
        for _ in range(50):
            tot = sum(v.values())
            if tot <= 0:
                break
            v = {k: val / tot for k, val in v.items()}
            changed = False
            # 1. Single source cap <= 0.22
            for k in list(v):
                if v[k] > single_cap + 1e-9:
                    v[k] = single_cap; changed = True
            # 2. Public sources total cap <= 0.20 (public-source hard cap)
            if pub_keys:
                psum = sum(v[k] for k in pub_keys)
                if psum > public_cap + 1e-9:
                    sc = public_cap / psum
                    for k in pub_keys: v[k] *= sc
                    changed = True
            # 3. Single independent org cap <= ORG_POOL_CAP (0.38)
            fams = {}
            for k in v:
                fams.setdefault(publisher_of(k), []).append(k)
            for fam, ms in fams.items():
                fs = sum(v[k] for k in ms)
                if fs > ORG_POOL_CAP + 1e-9:
                    sc = ORG_POOL_CAP / fs
                    for k in ms: v[k] *= sc
                    changed = True
            tot = sum(v.values())
            if not changed and abs(tot - 1.0) < 1e-9:
                break
            if tot < 1.0 - 1e-9:
                psum = sum(v[k] for k in pub_keys)
                fsums = {fam: sum(v[k] for k in ms) for fam, ms in fams.items()}
                # Only redistribute slack to private sources once public is at cap
                free = [
                    k for k in v
                    if v[k] < single_cap - 1e-9
                    and fsums[publisher_of(k)] < ORG_POOL_CAP - 1e-9
                    and (k not in pub_keys or psum < public_cap - 1e-9)
                ]
                ft = sum(v[k] for k in free)
                if free and ft > 0:
                    slack = 1.0 - tot
                    for k in free: v[k] += slack * (v[k] / ft)
                else:
                    v = {k: val / tot for k, val in v.items()}; break
        tot = sum(v.values())
        return {k: val / tot for k, val in v.items()}

    def eval_loo(weights, adj_parts):
        pairs = {s: [] for s in active}
        for mk, items in adj_parts.items():
            if len(items) < 3: continue
            for i, (r_i, s_i) in enumerate(items):
                if s_i not in pairs: continue
                rest = [(weights[s_j], r_j) for j, (r_j, s_j) in enumerate(items) if j != i and s_j in weights]
                if len(rest) < 2: continue
                pred = fit_1d_robust(rest)
                if pred is not None:
                    pairs[s_i].append((r_i, pred, error_obs_weight(pred, len(rest))))
        out = {}
        for s in active:
            ps = pairs[s]
            n = len(ps)
            if n == 0:
                out[s] = {"n_eval": 0, "loo_rmse": 0.35, "spearman": 0.0, "outlier_rate": 0.0, "reliability": 0.0}
                continue
            xs, ys, us = [p[0] for p in ps], [p[1] for p in ps], [p[2] for p in ps]
            res = [x - y for x, y in zip(xs, ys)]
            u_sum = sum(us)
            rmse = math.sqrt(sum(u * r * r for u, r in zip(us, res)) / max(u_sum, 1e-9))
            rho = weighted_spearman_rho(xs, ys, us)
            out_r = sum(u for u, r in zip(us, res) if abs(r) > 0.35) / max(u_sum, 1e-9)
            cov = math.sqrt(n / (n + 6.0))
            rel = 100.0 * cov * (0.50 / (1.0 + rmse / 0.25) + 0.50 * (max(0.0, rho) ** 2)) * max(0.2, 1.0 - 0.5 * out_r)
            out[s] = {"n_eval": n, "loo_rmse": round(rmse, 4), "spearman": round(rho, 4),
                      "outlier_rate": round(out_r, 4), "reliability": round(rel, 1)}
        return out

    w = cap_norm({s: SOURCES[s]["w_prior"] for s in active})
    aff = {s: (1.0, 0.0) for s in active}
    pw_map = {s: (1.0, 0.0) for s in active}

    for _iter in range(10):
        # 1. Estimate per-source RMA affine alignment against LOO consensus
        pairs_raw = {s: [] for s in active}
        for mk, items in pool_parts.items():
            if len(items) < 3: continue
            for i, (r_i, s_i) in enumerate(items):
                if s_i not in pairs_raw: continue
                rest = [(w[s_j], apply_pw_map(r_j, pw_map[s_j])) for j, (r_j, s_j) in enumerate(items) if j != i and s_j in w]
                if len(rest) < 2: continue
                pred = fit_1d_robust(rest)
                if pred is not None:
                    pairs_raw[s_i].append((r_i, pred))
        raw_pw = {}
        for s in active:
            ps = pairs_raw[s]
            if len(ps) >= 6:
                xs, ys = [p[0] for p in ps], [p[1] for p in ps]
                sxs, sys_ = sorted(xs), sorted(ys)
                qx_lo, qx_hi = quantile(sxs, 0.20), quantile(sxs, 0.92)
                qy_lo, qy_hi = quantile(sys_, 0.20), quantile(sys_, 0.92)
                sx, sy = qx_hi - qx_lo, qy_hi - qy_lo
                rho_s = spearman_rho(xs, ys)
                a_rma = (sy / sx) if sx > 1e-6 else 1.0
                b_rma = qy_hi - a_rma * qx_hi
                lam = len(ps) / (len(ps) + 10.0)
                # Gate max slope by rank correlation: only high-signal (rho >= 0.70) compressed sources get wide stretch
                a_hi = 3.20 if rho_s >= 0.70 else 1.60
                b_lo = -2.20 if rho_s >= 0.70 else -0.80
                a_s = max(0.35, min(a_hi, lam * a_rma + (1.0 - lam) * 1.0))
                b_s = max(b_lo, min(1.20, lam * b_rma))
                a_blend = 0.5 * a_s + 0.5 * aff[s][0]
                b_blend = 0.5 * b_s + 0.5 * aff[s][1]
                raw_pw[s] = (a_blend, b_blend)
                # 4-node regularized monotone piecewise quantile alignment: only for
                # well-covered high-signal sources, mixed with linear RMA by coverage.
                if len(ps) >= 16 and rho_s >= 0.72:
                    q_probs = (0.15, 0.50, 0.80, 0.96)
                    kx = [quantile(sxs, q) for q in q_probs]
                    ky_q = [quantile(sys_, q) for q in q_probs]
                    beta = min(0.75, len(ps) / (len(ps) + 16.0))
                    ky = [(1.0 - beta) * (a_blend * kx[j] + b_blend) + beta * ky_q[j] for j in range(4)]
                    if all(kx[j + 1] - kx[j] > 1e-4 for j in range(3)):
                        slopes = [(ky[j + 1] - ky[j]) / (kx[j + 1] - kx[j]) for j in range(3)]
                        slopes = [max(0.25, min(4.0, sl)) for sl in slopes]
                        # Rebuild monotonically from the clamped segment slopes, then shift
                        # the whole curve so the median node keeps its mixed value ky[1].
                        ky_med = ky[1]
                        ky = [0.0, ky_med, 0.0, 0.0]
                        ky[2] = ky[1] + slopes[1] * (kx[2] - kx[1])
                        ky[3] = ky[2] + slopes[2] * (kx[3] - kx[2])
                        ky[0] = ky[1] - slopes[0] * (kx[1] - kx[0])
                        raw_pw[s] = (a_blend, b_blend, tuple(kx), tuple(ky))
            else:
                raw_pw[s] = pw_map[s]
        # 2. Pin global gauge by reference consensus (Anchor=1.0, initial 15th-pct preserved)
        #    so negative-intercept compressed sources (sage/aa_lcr/biomystery) never lift normal sources' floor!
        if _iter == 0:
            init_vals = sorted([fit_1d_robust([(w[s], r) for r, s in items if s in w]) for items in pool_parts.values() if len(items) >= 2])
            init_vals = [v for v in init_vals if v is not None]
            ref_lo, ref_hi = quantile(init_vals, 0.15), quantile(init_vals, 0.85)
        tmp_adj = {mk: [(apply_pw_map(r, raw_pw[s]), s) for r, s in items if s in active] for mk, items in pool_parts.items()}
        cur_vals = sorted([fit_1d_robust([(w[s], r) for r, s in items if s in w]) for items in tmp_adj.values() if len(items) >= 2])
        cur_vals = [v for v in cur_vals if v is not None]
        cur_lo, cur_hi = quantile(cur_vals, 0.15), quantile(cur_vals, 0.85)
        sc = (ref_hi - ref_lo) / max(cur_hi - cur_lo, 1e-6)
        sh = ref_hi - sc * cur_hi
        aff = {s: (raw_pw[s][0] * sc, raw_pw[s][1] * sc + sh) for s in active}
        pw_map = {}
        for s in active:
            spec = raw_pw[s]
            if len(spec) == 2:
                pw_map[s] = (spec[0] * sc, spec[1] * sc + sh)
            else:
                pw_map[s] = (spec[0] * sc, spec[1] * sc + sh, spec[2],
                             tuple(y * sc + sh for y in spec[3]))
        # 3. Evaluate LOO reliability on calibrated ratios and damped-update weights
        adj_parts = {mk: [(apply_pw_map(r, pw_map[s]), s) for r, s in items if s in active] for mk, items in pool_parts.items()}
        m = eval_loo(w, adj_parts)
        cand = {}
        for s in active:
            g = GRADE_MAP.get(SOURCES[s]["grade"], 0.70)
            rel = max(5.0, m[s]["reliability"]) / 100.0
            noise_pen = 0.35 if m[s]["spearman"] < 0.65 else 1.0
            cand[s] = noise_pen * (0.80 * rel + 0.20 * g) / (m[s]["loo_rmse"] + 0.08)
        w_t = cap_norm(cand)
        w = cap_norm({s: 0.5 * w_t[s] + 0.5 * w[s] for s in active})

    adj_parts = {mk: [(apply_pw_map(r, pw_map[s]), s) for r, s in items if s in active] for mk, items in pool_parts.items()}
    m_final = eval_loo(w, adj_parts)
    fits = [fit_1d_robust([(w[s], r) for r, s in items]) for mk, items in adj_parts.items() if len(items) >= 2]
    fits = [f for f in fits if f is not None]
    std_y = statistics.pstdev(fits) if fits else 1.0
    w_rmse = sum(w[s] * m_final[s]["loo_rmse"] for s in active)
    return w, aff, m_final, round(w_rmse / max(std_y, 1e-6), 4), pw_map

def main():
    logic_ok = usable_versions(load_logic())
    code_ok = usable_versions(load_code_v3())
    shi_rows = load_shishan()
    vals = load_vals()
    vals.update(load_aa())
    vals.update(load_expanded())
    auto_merge_map = apply_rule_based_auto_merges(logic_ok, code_ok, shi_rows, vals)

    def latest(by_ver):
        best = {}
        for ver, rs in by_ver.items():
            for r in rs:
                cur = best.get(r["key"])
                if cur is None or ver > cur["version"] or (ver == cur["version"] and r["value"] > cur["value"]):
                    best[r["key"]] = r
        return best

    per_source = {"logic": latest(logic_ok), "code_v3": latest(code_ok)}
    anchor_of = {}
    for s, by_ver in (("logic", logic_ok), ("code_v3", code_ok)):
        for ver, rs in by_ver.items():
            a = [r["value"] for r in rs if r["key"] == ANCHOR_KEY]
            if a: anchor_of[(s, ver)] = max(a)

    vals_ok, vals_chained = {}, {}
    for slug, rows in vals.items():
        if slug not in SOURCES: continue
        if len(rows) < MIN_MODELS_PER_VERSION:
            continue
        # Batch-1 robustness: a board that carries the main anchor but with a near-zero anchor
        # value (bl_arcagi3-style ultra-hard board, anc_v < 5% of board max) would amplify
        # val/anchor ~100x -> defer it to chained/anchor-free RMA guidance instead of vals_ok.
        anchor_rows = [r for r in rows if r["key"] == ANCHOR_KEY]
        if anchor_rows:
            anc_v = anchor_rows[0]["value"]
            max_v = max(r["value"] for r in rows)
            if anc_v > 0 and anc_v >= 0.05 * max_v:
                vals_ok[slug] = rows
                continue
        if any(r["key"] == SECONDARY_KEY for r in rows):
            vals_chained[slug] = rows
    if any(r["key"] == SECONDARY_KEY for r in shi_rows):
        vals_chained["shishan"] = shi_rows

    for slug, rows in vals_ok.items():
        per_source[slug] = {r["key"]: r for r in rows}
        for ver in {r["version"] for r in rows}:
            a = [r["value"] for r in rows if r["version"] == ver and r["key"] == ANCHOR_KEY]
            if a: anchor_of[(slug, ver)] = a[0]

    sec_r_items, sec_e_items = [], []
    for s, rows in per_source.items():
        if SECONDARY_KEY not in rows: continue
        r = rows[SECONDARY_KEY]
        a = anchor_of.get((s, r["version"]))
        if not a: continue
        (sec_r_items if SOURCES[s]["pool"] == "R" else sec_e_items).append((SOURCES[s]["w_prior"], r["value"] / a))
    sec_R = fit_1d_robust(sec_r_items) or 0.85
    sec_E = fit_1d_robust(sec_e_items) or 0.78

    anchor_free = {}
    for slug, rows in vals_chained.items():
        ref = next((r for r in rows if r["key"] == SECONDARY_KEY), None)
        ceiling = 1.0 if max(r["value"] for r in rows) <= 1.05 else 100.0
        sec_fac = sec_R if SOURCES[slug]["pool"] == "R" else sec_E
        ok = False
        if ref and ref["value"] > 0:
            scale = ref["value"] / sec_fac
            if not (scale < 0.05 * ceiling or (scale > ceiling and slug != "shishan")):
                ok = True
                for r in rows:
                    if r["key"] == SECONDARY_KEY: continue
                    per_source.setdefault(slug, {})[r["key"]] = r
                    anchor_of[(slug, r["version"])] = scale
        if not ok:
            anchor_free[slug] = rows
    # Also catch any CORE_SOURCES present in vals without primary/secondary anchor
    for slug, rows in vals.items():
        if slug in SOURCES and slug not in per_source and slug not in anchor_free and len(rows) >= MIN_MODELS_PER_VERSION:
            anchor_free[slug] = rows

    zero_of, zero_pen = {}, {}
    for s, rows in per_source.items():
        for ver in {r["version"] for r in rows.values()}:
            a = anchor_of.get((s, ver))
            if not a: continue
            zr = [r["value"] / a for r in rows.values() if r["version"] == ver and r["key"] == ZERO_KEY]
            if not zr: continue
            z = zr[0]
            zero_pen[s] = min(1.0, max(0.10, (1 - z) / ZERO_OK_MAX))
            if z <= ZERO_APPLY_MAX:
                zero_of[(s, ver)] = z

    # Collect raw ratios per pool first for independent pool calibration
    raw_R, raw_E = {}, {}
    detail_R, detail_E = {}, {}
    names, effort_of, effort_tags = {}, {}, {}
    for s, rows in per_source.items():
        pool = SOURCES[s]["pool"]
        for k, r in rows.items():
            a = anchor_of.get((s, r["version"]))
            if not a: continue
            z = zero_of.get((s, r["version"]))
            base = r["value"] / a
            ratio = base if z is None else (base - z) / (1 - z)
            names.setdefault(k, r["name"])
            effort_of.setdefault(k, r["effort"])
            effort_tags.setdefault(k, set()).add(r["effort_tag"])
            (raw_R if pool == "R" else raw_E).setdefault(k, []).append((ratio, s))
            (detail_R if pool == "R" else detail_E).setdefault(k, []).append({
                "src": s, "raw": round(r["value"], 2), "anchor": round(a, 2),
                "z": round(z, 3) if z is not None else None, "ratio": round(ratio, 3),
            })

    # Bootstrap anchor-free high-reliability sources (e.g. srebench, terminal-bench-science, programbench)
    # onto the anchored pool consensus via multi-model RMA before unified IRLS calibration
    if anchor_free:
        prelim_R = {k: statistics.median(r for r, _ in items) for k, items in raw_R.items() if items}
        prelim_E = {k: statistics.median(r for r, _ in items) for k, items in raw_E.items() if items}
        for slug, rows in anchor_free.items():
            pool = SOURCES[slug]["pool"]
            target = prelim_R if pool == "R" else prelim_E
            by_m = {}
            for r in rows:
                cur = by_m.get(r["key"])
                if cur is None or r["value"] > cur["value"]:
                    by_m[r["key"]] = r
            # Filter out floor-censored raw <= 0.0 scores so hard benchmarks don't project 0 -> intercept (+0.55)
            by_m = {k: r for k, r in by_m.items() if r["value"] > 0.0}
            # Batch-1 robustness: drop extreme prelim-consensus outliers from the RMA overlap set
            ov = [(r["value"], target[k]) for k, r in by_m.items()
                  if k in target and -2.0 <= target[k] <= 3.0]
            if len(ov) < 5:
                continue
            xs, ys = [p[0] for p in ov], [p[1] for p in ov]
            sx, sy = statistics.pstdev(xs), statistics.pstdev(ys)
            if sx <= 1e-6:
                continue
            a0 = sy / sx
            b0 = statistics.mean(ys) - a0 * statistics.mean(xs)
            per_source[slug] = by_m
            for k, r in by_m.items():
                ratio = a0 * r["value"] + b0
                names.setdefault(k, r["name"])
                effort_of.setdefault(k, r["effort"])
                effort_tags.setdefault(k, set()).add(r["effort_tag"])
                (raw_R if pool == "R" else raw_E).setdefault(k, []).append((ratio, slug))
                (detail_R if pool == "R" else detail_E).setdefault(k, []).append({
                    "src": slug, "raw": round(r["value"], 2), "anchor": "RMA",
                    "z": None, "ratio": round(ratio, 3),
                })

    r_sids = sorted(s for s in per_source if SOURCES[s]["pool"] == "R")
    e_sids = sorted(s for s in per_source if SOURCES[s]["pool"] == "E")

    free_map = {}
    free_model_ids = {}
    fc_v1 = OUT / "free_channels.json"
    fc_old = OUT / "free_catalog.json"
    if fc_v1.exists():
        with open(fc_v1, encoding="utf-8") as f:
            fc = json.load(f)
        for m in fc.get("entries", []):
            pk = m["plane_key"].split("@")[0]
            free_map.setdefault(pk, []).append(f"{m['provider']}({m['capacity']})")
            if m.get("model_id"):
                free_model_ids.setdefault(pk, set()).add(m["model_id"])
    elif fc_old.exists():
        with open(fc_old, encoding="utf-8") as f:
            fc = json.load(f)
        for m in fc.get("matched", []):
            pk = norm_base(m["plane_model"])
            free_map.setdefault(pk, []).append(f"{m['provider']}({m['capacity']})")

    release_dates_map = {}
    rd_direct = {}
    rd_alias = {}
    rd_file = DATA / "expanded" / "_release_dates.json"
    if rd_file.exists():
        for raw_nm, dt in json.load(open(rd_file, encoding="utf-8")).items():
            # v3.19: also map hyphenated single-digit versions (e.g. solar-mini-4-5 -> 4.5)
            # and merge via earliest-wins (<) since third-party listings never precede release.
            # Prefer direct normalized matches over rolling-alias redirects (e.g. Muse Spark -> 1.3).
            cands = {raw_nm, re.sub(r"(?<!\d)(\d)-(\d)(?!\d)", r"\1.\2", raw_nm)}
            for cand_nm in cands:
                ck, _, _, _ = canon_expanded_name(cand_nm)
                bk0 = ck.split("@")[0]
                bk = auto_merge_map[bk0][0] if bk0 in auto_merge_map else bk0
                if not bk:
                    continue
                raw_flat = re.sub(r"[\s\-_·]+", "", cand_nm.strip()).lower()
                is_direct = (raw_flat not in ALIAS) and (bk0 not in auto_merge_map)
                bucket = rd_direct if is_direct else rd_alias
                if bk not in bucket or dt < bucket[bk]:
                    bucket[bk] = dt
        release_dates_map = {**rd_alias, **rd_direct}

    # v3.17: dynamic Beijing-time "today" drives every recency decision (no fixed date).
    today_bjt = (_dt.now(_tz.utc) + _td(hours=8)).date()

    raw_R_base = {k: list(v) for k, v in raw_R.items()}
    raw_E_base = {k: list(v) for k, v in raw_E.items()}
    all_keys = sorted(set(raw_R_base) | set(raw_E_base))

    def build_profile(pub_cap):
        w_R, aff_R, rel_R, nrmse_R, pw_R = calibrate_pool_weights(
            raw_R_base, r_sids, pool_name="R", single_cap=SINGLE_POOL_CAP, public_cap=pub_cap
        )
        w_E, aff_E, rel_E, nrmse_E, pw_E = calibrate_pool_weights(
            raw_E_base, e_sids, pool_name="E", single_cap=SINGLE_POOL_CAP, public_cap=pub_cap
        )

        # Apply calibrated (piecewise) alignment before final model fitting
        cal_R = {k: [(apply_pw_map(r, pw_R[s]), s) for r, s in items if s in pw_R] for k, items in raw_R_base.items()}
        cal_E = {k: [(apply_pw_map(r, pw_E[s]), s) for r, s in items if s in pw_E] for k, items in raw_E_base.items()}

        # Pure constant re-pinning so ANCHOR_KEY == 1.000 on both R and E (preserves all ranks & Jenks breaks)
        anc_R = fit_1d_robust([(w_R[s] * zero_pen.get(s, 1.0), r) for r, s in cal_R.get(ANCHOR_KEY, []) if s in w_R])
        anc_E = fit_1d_robust([(w_E[s] * zero_pen.get(s, 1.0), r) for r, s in cal_E.get(ANCHOR_KEY, []) if s in w_E])
        if anc_R and anc_R > 0.2:
            cal_R = {k: [(r / anc_R, s) for r, s in items] for k, items in cal_R.items()}
        if anc_E and anc_E > 0.2:
            cal_E = {k: [(r / anc_E, s) for r, s in items] for k, items in cal_E.items()}

        # v3.8: 经验贝叶斯先验——全库「多机构双池」模型的 R/E 中位数（零魔数，供单机构防虚高收缩使用）
        _multi_R, _multi_E = [], []
        for k in all_keys:
            if effort_of.get(k) != "default":
                continue
            _pR = [(w_R[s] * zero_pen.get(s, 1.0), r, s) for r, s in cal_R.get(k, []) if s in w_R]
            _pE = [(w_E[s] * zero_pen.get(s, 1.0), r, s) for r, s in cal_E.get(k, []) if s in w_E]
            if not _pR or not _pE:
                continue
            _orgs = {SOURCES[s]["org"] for _, _, s in _pR} | {SOURCES[s]["org"] for _, _, s in _pE}
            if len(_orgs) >= 2:
                _r0 = fit_1d_robust([(w, r) for w, r, _ in _pR])
                _e0 = fit_1d_robust([(w, r) for w, r, _ in _pE])
                if _r0 is not None and _e0 is not None:
                    _multi_R.append(_r0)
                    _multi_E.append(_e0)
        prior_R = statistics.median(_multi_R) if _multi_R else 0.50
        prior_E = statistics.median(_multi_E) if _multi_E else 0.50

        # v3.18: generalized lineage EB prior across same-vendor model families.
        # Every default model gets a topological slot inside its (vendor, family)
        # lineage; older versions (and same-version previews) run first so a
        # well-evidenced predecessor can only raise, never lower, the next prior.
        key_lineage = {}
        for lk in all_keys:
            if effort_of.get(lk) != "default":
                continue
            _nm = names.get(lk, lk)
            _skel, _ver = series_version(_nm)
            if _ver is None:
                continue
            _is_prev = bool(re.search(r"\bpreview\b", _nm, re.I))
            _fam = re.sub(r"\s+", " ", re.sub(r"\bpreview\b", "", _skel)).strip()
            _vend = infer_vendor(lk, _nm)
            key_lineage[lk] = ((_vend, _fam), (_ver, 0 if _is_prev else 1))

        ordered_keys = sorted(
            all_keys,
            key=lambda lk: (0 if lk in key_lineage else 1,
                            key_lineage[lk][1] if lk in key_lineage else (9999.0, 9),
                            lk),
        )
        lineage_final_R, lineage_final_E = {}, {}
        lineage_final_pairs = {}

        p_rows = []
        for k in ordered_keys:
            pR = cap_per_model_public_items(
                [(w_R[s] * zero_pen.get(s, 1.0), r, s) for r, s in cal_R.get(k, []) if s in w_R],
                pub_ratio=pub_cap)
            pE = cap_per_model_public_items(
                [(w_E[s] * zero_pen.get(s, 1.0), r, s) for r, s in cal_E.get(k, []) if s in w_E],
                pub_ratio=pub_cap)
            R_raw = fit_1d_robust(cap_per_model_org_items(pR)) if pR else None
            E_raw = fit_1d_robust(cap_per_model_org_items(pE)) if pE else None
            if R_raw is None and E_raw is None:
                continue

            eff_prior_R, eff_prior_E = prior_R, prior_E
            if k in key_lineage:
                _fam_key, _ord_k = key_lineage[k]
                _prev_R = [v for po, v in lineage_final_R.get(_fam_key, []) if po < _ord_k]
                _prev_E = [v for po, v in lineage_final_E.get(_fam_key, []) if po < _ord_k]
                if _prev_R:
                    eff_prior_R = max(eff_prior_R, max(_prev_R))
                if _prev_E:
                    eff_prior_E = max(eff_prior_E, max(_prev_E))
            shrink_note = ""
            R, E = R_raw, E_raw
            wR_sum = sum(w for w, _, _ in pR)
            wE_sum = sum(w for w, _, _ in pE)
            orgs_R = {SOURCES[s]["org"] for _, _, s in pR}
            orgs_E = {SOURCES[s]["org"] for _, _, s in pE}
            orgs_all = orgs_R | orgs_E
            n_oR, n_oE = len(orgs_R), len(orgs_E)
            if R_raw is not None and E_raw is not None:
                if len(orgs_all) == 1:
                    # 全库单机构防虚高：同一机构的 R/E 子榜互相"背书"不构成独立证据，
                    # 仅对高于先验的分数做 1:1 向下保守收缩（不反向拉抬低于先验的旧模型）
                    R_sh = min(R_raw, 0.5 * (R_raw + prior_R))
                    E_sh = min(E_raw, 0.5 * (E_raw + prior_E))
                    if R_sh < R_raw - 1e-4 or E_sh < E_raw - 1e-4:
                        R, E = R_sh, E_sh
                        shrink_note = f"单机构防虚高收缩(R {R_raw:.2f}→{R:.2f}, E {E_raw:.2f}→{E:.2f})"
                elif n_oR == 1 and (n_oE >= 2 or wR_sum < 0.02) and not (wE_sum < 0.03 and E_raw > prior_E and E_raw > R_raw):
                    k_sh = 0.02 / max(wR_sum, 1e-4) if wR_sum < 0.02 else 1.5
                    R = (1.0 * R_raw + k_sh * E_raw) / (1.0 + k_sh)
                    shrink_note = f"R单源收缩({R_raw:.2f}→{R:.2f})"
                elif n_oE == 1 and (n_oR >= 2 or wE_sum < 0.02) and not (wR_sum < 0.03 and R_raw > prior_R and R_raw > E_raw):
                    k_sh = 0.02 / max(wE_sum, 1e-4) if wE_sum < 0.02 else 1.5
                    E = (1.0 * E_raw + k_sh * R_raw) / (1.0 + k_sh)
                    shrink_note = f"E单源收缩({E_raw:.2f}→{E:.2f})"
                elif n_oR > 1 and wR_sum < 0.10 and wE_sum >= 3.0 * wR_sum and n_oE >= 5 and R_raw > E_raw + 0.15:
                    R = (wR_sum * R_raw + 0.10 * E_raw) / (wR_sum + 0.10)
                    shrink_note = f"R低覆盖收缩({R_raw:.2f}→{R:.2f})"
                elif n_oE > 1 and wE_sum < 0.10 and wR_sum >= 3.0 * wE_sum and n_oR >= 5 and E_raw > R_raw + 0.15:
                    E = (wE_sum * E_raw + 0.10 * R_raw) / (wE_sum + 0.10)
                    shrink_note = f"E低覆盖收缩({E_raw:.2f}→{E:.2f})"
                elif n_oR == 1 and n_oE == 1 and abs(R_raw - E_raw) >= 0.60:
                    mid = (wR_sum * R_raw + wE_sum * E_raw) / max(wR_sum + wE_sum, 1e-6)
                    R = 0.5 * R_raw + 0.5 * mid
                    E = 0.5 * E_raw + 0.5 * mid
                    shrink_note = f"1v1撕裂收缩(R {R_raw:.2f}→{R:.2f}, E {E_raw:.2f}→{E:.2f})"
            elif R_raw is None and E_raw is not None:
                # 仅执行单池：单机构 + 极低权重(<0.01) + 高于先验 -> 向多机构中位先验保守收缩，
                # 防单个 E 子榜把纯执行模型虚抬到双池上游水平。
                if n_oE == 1 and wE_sum < 0.01 and E_raw > eff_prior_E:
                    E = (wE_sum * E_raw + 0.02 * eff_prior_E) / (wE_sum + 0.02)
                    shrink_note = f"E低权重单源收缩({E_raw:.2f}→{E:.2f})"
                elif n_oE == 1 and E_raw > eff_prior_E:
                    # 单机构防虚高：唯一 E 子榜权重已不低(>=0.01)却仍高于多机构中位先验，
                    # 用 1:1 保守下向收缩到 (raw+prior)/2，防纯执行模型压过 M0 顶层。
                    E = 0.5 * (E_raw + eff_prior_E)
                    shrink_note = f"E单机构防虚高收缩({E_raw:.2f}→{E:.2f})"
            elif E_raw is None and R_raw is not None:
                # 仅推理单池：对称处理
                if n_oR == 1 and wR_sum < 0.01 and R_raw > eff_prior_R:
                    R = (wR_sum * R_raw + 0.02 * eff_prior_R) / (wR_sum + 0.02)
                    shrink_note = f"R低权重单源收缩({R_raw:.2f}→{R:.2f})"
                elif n_oR == 1 and R_raw > eff_prior_R:
                    R = 0.5 * (R_raw + eff_prior_R)
                    shrink_note = f"R单机构防虚高收缩({R_raw:.2f}→{R:.2f})"

            # v3.11: continuous empirical-Bayes downward anti-inflation, layered on top of the
            # discrete guards. Only axes above the multi-org median prior are touched, so low
            # M3/M4 models are never moved.
            # v3.12: the sparse-axis target is tightened to min(prior, opposite axis) so a thin
            # axis can never be propped up by an equally thin opposite axis (pure-public /
            # single-org inflation converges instead of being mutually reinforced).
            if R is not None and E is not None and len(orgs_all) > 1:
                sparse_R = _sparse_evidence(n_oR, wR_sum, _all_public([s for _, _, s in pR]))
                sparse_E = _sparse_evidence(n_oE, wE_sum, _all_public([s for _, _, s in pE]))
                if sparse_R and R > eff_prior_R:
                    tgt_R = min(eff_prior_R, E)
                    if R > tgt_R + 0.02:
                        R_eb = (wR_sum * R + EB_TAU * tgt_R) / (wR_sum + EB_TAU)
                        if R - R_eb > 0.01:
                            shrink_note = (shrink_note + "; " if shrink_note else "") + f"R低覆盖收缩({R:.2f}→{R_eb:.2f})"
                            R = R_eb
                if sparse_E and E > eff_prior_E:
                    tgt_E = min(eff_prior_E, R)
                    if E > tgt_E + 0.02:
                        E_eb = (wE_sum * E + EB_TAU * tgt_E) / (wE_sum + EB_TAU)
                        if E - E_eb > 0.01:
                            shrink_note = (shrink_note + "; " if shrink_note else "") + f"E低覆盖收缩({E:.2f}→{E_eb:.2f})"
                            E = E_eb
            elif R is None and E is not None:
                if _sparse_evidence(n_oE, wE_sum, _all_public([s for _, _, s in pE])) and E_raw > eff_prior_E:
                    tau_eff = 0.02 if (n_oE == 1 and wE_sum < 0.01) else EB_TAU
                    E_eb = (wE_sum * E_raw + tau_eff * eff_prior_E) / (wE_sum + tau_eff)
                    if E - E_eb > 0.01:
                        E = E_eb
                        shrink_note = (shrink_note + "; " if shrink_note else "") + f"E低覆盖收缩({E_raw:.2f}→{E_eb:.2f})"
            elif E is None and R is not None:
                if _sparse_evidence(n_oR, wR_sum, _all_public([s for _, _, s in pR])) and R_raw > eff_prior_R:
                    tau_eff = 0.02 if (n_oR == 1 and wR_sum < 0.01) else EB_TAU
                    R_eb = (wR_sum * R_raw + tau_eff * eff_prior_R) / (wR_sum + tau_eff)
                    if R - R_eb > 0.01:
                        R = R_eb
                        shrink_note = (shrink_note + "; " if shrink_note else "") + f"R低覆盖收缩({R_raw:.2f}→{R_eb:.2f})"

            # v3.21: recency + release date move ahead of lineage registration so a
            # brand-new model can be stabilized before it seeds its family lineage.
            base_k = k.split("@")[0]
            rel_dt = release_dates_map.get(base_k, "")
            age_days = None
            if rel_dt:
                try:
                    y1, m1, d1 = map(int, rel_dt.split("-"))
                    age_days = (today_bjt - _date(y1, m1, d1)).days
                except Exception:
                    age_days = None
            is_new = age_days is not None and 0 <= age_days <= 15

            # v3.21: a just-released model with one thin axis inherits its family's
            # R-E skew from the nearest mature predecessor and gets the sparse axis
            # completed toward the opposite axis (freshness-decayed, zero hardcoding).
            if (is_new and effort_of[k] == "default" and R is not None
                    and E is not None and len(orgs_all) >= 2):
                _delta_fam = 0.0
                if k in key_lineage:
                    _fam_key, _ord_k = key_lineage[k]
                    _mature = [t for t in lineage_final_pairs.get(_fam_key, [])
                               if t[0] < _ord_k]
                    if _mature:
                        _, _R_prev, _E_prev = max(_mature, key=lambda t: t[0])
                        _delta_fam = _R_prev - _E_prev
                R, E, _nm_note = stabilize_new_model_sparse_axis(
                    R, E, wR_sum, wE_sum, n_oR, n_oE, age_days, delta_fam=_delta_fam)
                if _nm_note:
                    shrink_note = (shrink_note + "; " if shrink_note else "") + _nm_note

            # v3.18: register a predecessor anchor only when the axis is backed by
            # >= 3 boards from >= 2 independent orgs (a single board must never seed
            # the lineage prior and self-promote into M1/M0).
            if k in key_lineage and R is not None and E is not None:
                _fam_key, _ord_k = key_lineage[k]
                if len(pR) >= 3 and n_oR >= 2:
                    lineage_final_R.setdefault(_fam_key, []).append((_ord_k, R))
                if len(pE) >= 3 and n_oE >= 2:
                    lineage_final_E.setdefault(_fam_key, []).append((_ord_k, E))
                if len(pR) >= 3 and n_oR >= 2 and len(pE) >= 3 and n_oE >= 2:
                    lineage_final_pairs.setdefault(_fam_key, []).append((_ord_k, R, E))

            if R is not None and E is not None:
                s_plan = 0.70 * R + 0.30 * E
                s_exec = 0.30 * R + 0.70 * E
                avail = "双池"
            elif R is not None:
                s_plan, s_exec, avail = R, None, "仅推理"
            else:
                s_plan, s_exec, avail = None, E, "仅执行"

            tags = sorted(t for t in effort_tags[k] if t and t != "default")
            base_k = k.split("@")[0]
            fc_list = sorted(set(free_map.get(base_k, []))) if effort_of[k] == "default" else []
            err_r = round(math.sqrt(sum((rel_R[s]["loo_rmse"] ** 2) for _, _, s in pR if s in rel_R)) / len(pR), 3) if pR else ""
            err_e = round(math.sqrt(sum((rel_E[s]["loo_rmse"] ** 2) for _, _, s in pE if s in rel_E)) / len(pE), 3) if pE else ""
            is_preview = (avail != "双池") or (len(pR) + len(pE) <= 2)
            p_rows.append({
                "name": names[k], "key": k, "vendor": infer_vendor(k, names[k]), "effort": effort_of[k],
                "effort_tags": "/".join(tags) if tags else "default",
                "avail": avail, "is_preview": is_preview, "is_new": is_new, "release_date": rel_dt, "shrink_note": shrink_note,
                "S_plan": round(s_plan, 3) if s_plan is not None else "",
                "S_exec": round(s_exec, 3) if s_exec is not None else "",
                "R": round(R, 3) if R is not None else "",
                "E": round(E, 3) if E is not None else "",
                "err_R": err_r, "err_E": err_e,
                "n_R": len(pR), "n_E": len(pE), "n_total": len(pR) + len(pE),
                "free_channels": ", ".join(fc_list),
                "sources_R": "+".join(s for _, _, s in pR),
                "sources_E": "+".join(s for _, _, s in pE),
            })

        # 同模型低样本思考档单调性约束：低样本(<=2源)变体不得反超多源(>=3源)满血主版
        for r in p_rows:
            if r["effort"] == "default" or "@" not in r["key"]:
                continue
            base = next((b for b in p_rows if b["key"] == r["key"].split("@")[0]), None)
            if not base:
                continue
            clamped = []
            if r["n_R"] <= 2 and base["n_R"] >= 3 and r["R"] != "" and base["R"] != "" and r["R"] > base["R"]:
                r["R"] = base["R"]
                clamped.append(f"R→{base['R']:.3f}")
            if r["n_E"] <= 2 and base["n_E"] >= 3 and r["E"] != "" and base["E"] != "" and r["E"] > base["E"]:
                r["E"] = base["E"]
                clamped.append(f"E→{base['E']:.3f}")
            if clamped:
                if r["R"] != "" and r["E"] != "":
                    r["S_plan"] = round(0.70 * r["R"] + 0.30 * r["E"], 3)
                    r["S_exec"] = round(0.30 * r["R"] + 0.70 * r["E"], 3)
                elif r["R"] != "":
                    r["S_plan"], r["S_exec"] = r["R"], ""
                else:
                    r["S_plan"], r["S_exec"] = "", r["E"]
                # 主版 S_plan / S_exec 做 min() 钳制，防 0.001 舍入越界
                if base["S_plan"] != "" and r["S_plan"] != "" and r["S_plan"] > base["S_plan"]:
                    r["S_plan"] = base["S_plan"]
                if base["S_exec"] != "" and r["S_exec"] != "" and r["S_exec"] > base["S_exec"]:
                    r["S_exec"] = base["S_exec"]
                r["shrink_note"] = (r["shrink_note"] + "; " if r["shrink_note"] else "") + "思考档约束(" + ",".join(clamped) + ")"

        # 五档级联 1D Fuzzy C-Means 软聚类切点（连续平滑，完全数据驱动，零硬编码区间与模型名）。
        # v3.16: M0 改为二阶段连续 FCM（先 k=3 取上 frontier，再 k=2 二分出真正的 M0 精英带），
        # M1 与 M0 严格解耦（在全部 upper_exec 上 k=4 取第 2 条切线），M2/M3 在 rem_e_pos 上中位池
        # 拟合 k=3；最后只保留与绘图一致的纯视觉断层居中对齐。
        main_dual = [r for r in p_rows if r["avail"] == "双池" and r["effort"] == "default"
                     and r["n_total"] >= 3 and not r.get("is_new")]
        dual_plan_pos = [float(r["S_plan"]) for r in main_dual if r["S_plan"] != "" and float(r["S_plan"]) >= 0.0]
        med_plan = statistics.median(dual_plan_pos) if dual_plan_pos else 0.0
        upper_plan = [x for x in dual_plan_pos if x >= med_plan]
        # v3.16: 2-stage continuous FCM — first isolate the upper frontier (k=3),
        # then bisect that frontier (k=2) into true M0 elite vs upper-M1.
        frontier_cut = fcm_1d_cuts(upper_plan, 3)[0]
        frontier_plan = [x for x in upper_plan if x >= frontier_cut]
        m0_cut = fcm_1d_cuts(frontier_plan, 2)[0] if len(frontier_plan) >= 3 else frontier_cut

        # v3.16: M1 is strictly decoupled from M0 — fitted directly on all upper_exec
        # (k=4, 2nd cut separates M1 from M2) so moving M0 never drags M1.
        dual_exec_pos = [float(r["S_exec"]) for r in main_dual if r["S_exec"] != "" and float(r["S_exec"]) >= 0.0]
        med_exec = statistics.median(dual_exec_pos) if dual_exec_pos else 0.0
        upper_exec = [x for x in dual_exec_pos if x >= med_exec]
        # v3.20: two-stage continuous FCM on upper_exec. A k=3 fit first strips the
        # small-model long tail pulled in by batch-2 expansion (second cut), then the
        # M1 boundary is re-fitted (k=3, second cut) on the dense core only, so a long
        # tail can no longer dilute the M1 cut.
        exec_core_cut = fcm_1d_cuts(upper_exec, 3)[1]
        core_exec = [x for x in upper_exec if x >= exec_core_cut]
        m1_cut = (fcm_1d_cuts(core_exec, 3)[1] if len(core_exec) >= 6
                  else fcm_1d_cuts(upper_exec, 4)[1])

        rem_e_pos = [
            float(r["E"]) for r in main_dual
            if r["E"] != "" and float(r["E"]) >= 0.0 and float(r["S_exec"]) < m1_cut
        ]
        med_e = statistics.median(rem_e_pos) if rem_e_pos else 0.0
        upper_e = [x for x in rem_e_pos if x >= med_e]
        cuts_e = fcm_1d_cuts(upper_e, 3)
        m2_cut, m3_cut = cuts_e[0], cuts_e[1]

        # v3.16: 切线视觉居中对齐——严格使用与 make_chart_re.py 相同的可见散点过滤条件
        # （排除未绘制的 仅执行+M4 隐藏点），把虚线精准移到图上相邻可见散点的正中。
        def _is_plotted(r, cur_m3):
            if r["effort"] != "default":
                return False
            if r["avail"] == "双池" or r.get("is_new"):
                return True
            return r["avail"] == "仅执行" and r["E"] != "" and float(r["E"]) >= cur_m3

        def snap_cut_to_visual_gap(cut_val, vals, lo=None, hi=None, g_clear=0.014,
                                   g_min=0.011, radius=0.06, sigma=0.030):
            """Center a cut in a plotted gap, snapping to a nearby wide gap if needed.

            If the gap straddling cut_val is already >= g_clear, just center it.
            Otherwise score every adjacent gap within +-radius with gap >= g_min by
            gap * (1.15 if mid >= cut_val else 1.0) * exp(-0.5*(dist/sigma)^2) and take
            the best midpoint (preferring empty space above the raw cut). Falls back to
            the centered original gap (or the raw cut) when no candidate qualifies.
            """
            ordered = sorted(vals)
            above = [v for v in ordered if v >= cut_val]
            below = [v for v in ordered if v < cut_val]
            if not above or not below:
                return cut_val
            lo_a, hi_b = min(above), max(below)
            mid = round((lo_a + hi_b) / 2.0, 3)
            in_bounds = (lo is None or mid > lo) and (hi is None or mid < hi)
            if hi_b < mid <= lo_a and in_bounds and (lo_a - hi_b) >= g_clear:
                return mid
            best, best_score = None, None
            for a, b in zip(ordered, ordered[1:]):
                gap = b - a
                if gap < g_min:
                    continue
                cmid = (a + b) / 2.0
                dist = abs(cmid - cut_val)
                if dist > radius:
                    continue
                if (lo is not None and cmid <= lo) or (hi is not None and cmid >= hi):
                    continue
                score = gap * (1.15 if cmid >= cut_val else 1.0) * math.exp(
                    -0.5 * (dist / sigma) ** 2)
                if best_score is None or score > best_score:
                    best, best_score = cmid, score
            if best is not None:
                return round(best, 3)
            return mid if (hi_b < mid <= lo_a and in_bounds) else cut_val

        vis_plan = [float(r["S_plan"]) for r in p_rows
                    if r["effort"] == "default" and r["avail"] == "双池"
                    and r["S_plan"] != "" and float(r["S_plan"]) >= 0.0]
        m3_raw = m3_cut
        for _ in range(4):  # M3 迭代收敛（最多 4 轮），始终以原始 m3_raw 为锚点，同步刷新可见散点集
            vis_e = [float(r["E"]) for r in p_rows
                     if _is_plotted(r, m3_cut) and r["E"] != "" and float(r["E"]) >= 0.0]
            _m3 = snap_cut_to_visual_gap(m3_raw, vis_e, lo=0.0, hi=m2_cut)
            if _m3 == m3_cut:
                break
            m3_cut = _m3
        vis_e = [float(r["E"]) for r in p_rows
                 if _is_plotted(r, m3_cut) and r["E"] != "" and float(r["E"]) >= 0.0]
        vis_exec = [float(r["S_exec"]) for r in p_rows
                    if _is_plotted(r, m3_cut) and r["S_exec"] != "" and float(r["S_exec"]) >= 0.0]
        m2_cut = snap_cut_to_visual_gap(m2_cut, vis_e, lo=m3_cut, hi=m1_cut)
        m1_cut = snap_cut_to_visual_gap(m1_cut, vis_exec, lo=m2_cut, hi=m0_cut)
        m0_cut = snap_cut_to_visual_gap(m0_cut, vis_plan, lo=m1_cut)

        for r in p_rows:
            sp, se, ev = r["S_plan"], r["S_exec"], r["E"]
            if r["avail"] == "双池" and sp != "" and sp >= m0_cut and se != "" and se >= m1_cut:
                r["tier"] = "M0"
            elif se != "" and se >= m1_cut:
                r["tier"] = "M1"
            elif ev != "" and ev >= m2_cut:
                r["tier"] = "M2"
            elif ev != "" and ev >= m3_cut:
                r["tier"] = "M3"
            elif ev != "":
                r["tier"] = "M4"
            else:
                r["tier"] = "仅R"

        tier_order = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "M4": 4, "仅R": 5}
        p_rows.sort(key=lambda r: (
            tier_order.get(r["tier"], 9),
            -(r["S_plan"] if r["tier"] == "M0" and r["S_plan"] != "" else
              r["S_exec"] if r["tier"] == "M1" and r["S_exec"] != "" else
              r["E"] if r["E"] != "" else
              r["R"] if r["R"] != "" else -999),
            0 if r["effort"] == "default" else 1,
        ))
        for i, r in enumerate(p_rows, 1):
            r["rank"] = i

        pub_sum_R = round(sum(v for s, v in w_R.items() if SOURCES[s]["public"] == "public"), 4)
        pub_sum_E = round(sum(v for s, v in w_E.items() if SOURCES[s]["public"] == "public"), 4)
        p_meta = {
            "public_cap": pub_cap,
            "public_weight": {"R": pub_sum_R, "E": pub_sum_E},
            "w_R": {k: round(v, 4) for k, v in w_R.items()},
            "w_E": {k: round(v, 4) for k, v in w_E.items()},
            "aff_R": {k: [round(v[0], 3), round(v[1], 3)] for k, v in aff_R.items()},
            "aff_E": {k: [round(v[0], 3), round(v[1], 3)] for k, v in aff_E.items()},
            "rel_R": rel_R, "rel_E": rel_E,
            "nrmse": {"R": nrmse_R, "E": nrmse_E},
            "cuts": {"M0": m0_cut, "M1": round(m1_cut, 3), "M2": m2_cut, "M3": m3_cut},
            "tier_counts": dict(Counter(r["tier"] for r in p_rows)),
            "total_models": len(p_rows),
            "dual_pool_models": sum(1 for r in p_rows if r["avail"] == "双池"),
            "non_default_effort": sum(1 for r in p_rows if r["effort"] != "default"),
        }
        return p_meta, p_rows, w_R, w_E, rel_R, rel_E

    profiles = {}
    default_key = f"{PUBLIC_POOL_CAP:.1f}"
    default_wR = default_wE = default_relR = default_relE = None
    for cap in PUBLIC_CAP_OPTIONS:
        cap_key = f"{cap:.1f}"
        pm, pr, wR_c, wE_c, relR_c, relE_c = build_profile(cap)
        profiles[cap_key] = {"meta": pm, "rows": pr}
        if cap_key == default_key:
            default_wR, default_wE, default_relR, default_relE = wR_c, wE_c, relR_c, relE_c
        m0_top = [r["name"] for r in pr if r["tier"] == "M0"][:5]
        print(
            f"[Profile pub_cap={cap_key}] pub_sum R={pm['public_weight']['R']*100:.1f}%/E={pm['public_weight']['E']*100:.1f}% | "
            f"NRMSE R={pm['nrmse']['R']}/E={pm['nrmse']['E']} | "
            f"Cuts M0>={pm['cuts']['M0']} M1>={pm['cuts']['M1']} M2>={pm['cuts']['M2']} M3>={pm['cuts']['M3']} | "
            f"Counts {pm['tier_counts']} | M0 top5: {m0_top}"
        )

    rows_out = profiles[default_key]["rows"]
    def_meta = profiles[default_key]["meta"]
    w_R, w_E, rel_R, rel_E = default_wR, default_wE, default_relR, default_relE

    print(f"\n=== RE-CALIBRATED POOL WEIGHTS (default pub_cap={default_key}, R-NRMSE={def_meta['nrmse']['R']}, E-NRMSE={def_meta['nrmse']['E']}) ===")
    print("  [R 池]:", ", ".join(f"{s}={w_R[s]*100:.1f}%(Rel {rel_R[s]['reliability']})" for s in sorted(w_R, key=lambda x: -w_R[x])))
    print("  [E 池]:", ", ".join(f"{s}={w_E[s]*100:.1f}%(Rel {rel_E[s]['reliability']})" for s in sorted(w_E, key=lambda x: -w_E[x])))

    fields = ["rank", "tier", "name", "key", "effort", "effort_tags", "avail",
              "S_plan", "S_exec", "R", "E", "shrink_note", "n_R", "n_E", "n_total",
              "free_channels", "sources_R", "sources_E"]
    out_csv = OUT / "benchmark_re.csv"
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows_out)

    meta = {
        "generated_at": today_bjt.isoformat(),
        "public_cap_default": default_key,
        "public_cap_options": [f"{c:.1f}" for c in PUBLIC_CAP_OPTIONS],
        "r_sources": r_sids, "e_sources": e_sids,
        "source_meta": {sid: {"name": SOURCES[sid]["name"], "url": SOURCES[sid]["url"], "pool": SOURCES[sid]["pool"], "public": SOURCES[sid]["public"], "org": SOURCES[sid].get("org", publisher_of(sid))} for sid in sorted(set(r_sids) | set(e_sids))},
        "quadrant_orgs": {
            "priv_R": sorted({SOURCES[s]["org"] for s in w_R if SOURCES[s]["public"] != "public"}),
            "priv_E": sorted({SOURCES[s]["org"] for s in w_E if SOURCES[s]["public"] != "public"}),
            "pub_R": sorted({SOURCES[s]["org"] for s in w_R if SOURCES[s]["public"] == "public"}),
            "pub_E": sorted({SOURCES[s]["org"] for s in w_E if SOURCES[s]["public"] == "public"}),
        },
        **def_meta,
    }

    # === Unified thinking-effort SSOT -> out/thinking_levels.json (+ attach to every row) ===
    ssot = build_thinking_levels_ssot(profiles, rows_out, free_model_ids, meta["generated_at"])
    tl_models = ssot["models"]
    tl_empty = sum(1 for m in tl_models.values() if not m["thinking_levels"])
    print(f"\n[thinking_levels SSOT] wrote {OUT / 'thinking_levels.json'} | "
          f"models={len(tl_models)} | empty_levels={tl_empty} | "
          f"canonical_order={THINKING_CANONICAL_ORDER}")

    json.dump({"meta": meta, "rows": rows_out, "profiles": profiles}, open(OUT / "benchmark_re.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    kk = next((r for r in rows_out if r["key"] == "kimik3"), None)
    if kk:
        print(f"\n[CHECK Kimi-K3] tier={kk['tier']} | M0={kk['S_plan']} M1={kk['S_exec']} | R={kk['R']}({kk['n_R']}) E={kk['E']}({kk['n_E']})")

    # === AUTOMATIC R-vs-E ANOMALY AUDITOR ===
    print("\n=== AUTOMATIC R-vs-E ANOMALY AUDIT (|R - E| >= 0.45 in dual-pool) ===")
    anoms = []
    for r in rows_out:
        if r["avail"] != "双池": continue
        gap = float(r["R"]) - float(r["E"])
        if abs(gap) >= 0.45:
            anoms.append((abs(gap), gap, r))
    anoms.sort(key=lambda x: -x[0])
    for _, gap, r in anoms:
        k = r["key"]
        r_det = ", ".join(f"{x['src']}={x['ratio']}(raw {x['raw']})" for x in detail_R.get(k, []))
        e_det = ", ".join(f"{x['src']}={x['ratio']}(raw {x['raw']})" for x in detail_E.get(k, []))
        print(f"  [{r['tier']:2s}] {r['name']:24s} | R={r['R']:>6.3f}({r['n_R']}) vs E={r['E']:>6.3f}({r['n_E']}) | Δ(R-E)={gap:+.3f}")
        print(f"       R: {r_det}")
        print(f"       E: {e_det}")

    # === AUTOMATIC CROSS-TIER NEIGHBOR AUDIT (逐榜跨档邻居报警) ===
    # 读刚写出的 out/benchmark_re.json，取 default 档最终层级映射 M0..M4 -> 0..4。
    # 逐榜扫描全部活跃榜（s_id in w_R or w_E，且有效默认档模型数 >= 10），按该榜原始分降序排名；
    # 对每个模型取前后 ±2 名邻居（至少 3 个），算单榜邻居中位层级 med_n；若 |med_n - own_t| >= 1.5，
    # 或 4 个邻居全部严格高于/低于 own_t，记为严重单榜跨档报警。按模型汇总 median_neighbor_tier
    # 与严重跨档榜数，凡 total_boards >= 3 且（|median_neighbor_tier - own_t| >= 0.75 或
    # alarm_boards >= 4 且占比 >= 0.30）按偏离降序打印前 20 条，并写入 meta["tier_audit"]。
    with open(OUT / "benchmark_re.json", encoding="utf-8") as f:
        _ta_data = json.load(f)
    _TIER_NUM = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "M4": 4}
    _NUM_TIER = {0: "M0", 1: "M1", 2: "M2", 3: "M3", 4: "M4"}
    _own_tier = {}
    for r in _ta_data["rows"]:
        if r["effort"] == "default" and r["tier"] in _TIER_NUM:
            _own_tier[r["key"]] = _TIER_NUM[r["tier"]]

    # 逐榜：默认档 + 有最终层级的模型，按原始分降序排名
    board_rank = {}
    for s_id, by_key in per_source.items():
        if s_id not in w_R and s_id not in w_E:
            continue
        items = []
        for k, rr in by_key.items():
            if rr.get("effort") != "default" or k not in _own_tier:
                continue
            try:
                v = float(rr.get("value"))
            except (TypeError, ValueError):
                continue
            items.append((k, v))
        if len(items) < 10:
            continue
        items.sort(key=lambda t: -t[1])
        board_rank[s_id] = items

    boards_scanned = len(board_rank)
    _agg = {}          # key -> {own_t, nbr_tiers[], total_boards, alarm_boards}
    total_severe = 0
    for items in board_rank.values():
        n = len(items)
        for i, (k, _v) in enumerate(items):
            own_t = _own_tier[k]
            lo, hi = max(0, i - 2), min(n, i + 3)
            neigh_idx = [j for j in range(lo, hi) if j != i]
            if len(neigh_idx) < 3:
                continue
            neigh_t = [_own_tier[items[j][0]] for j in neigh_idx]
            med_n = statistics.median(neigh_t)
            severe = (abs(med_n - own_t) >= 1.5) or (
                len(neigh_idx) == 4 and (all(t > own_t for t in neigh_t) or all(t < own_t for t in neigh_t))
            )
            a = _agg.setdefault(k, {"own_t": own_t, "nbr_tiers": [], "total_boards": 0, "alarm_boards": 0})
            a["nbr_tiers"].extend(neigh_t)
            a["total_boards"] += 1
            if severe:
                a["alarm_boards"] += 1
                total_severe += 1

    flagged = []
    for k, a in _agg.items():
        if a["total_boards"] < 3:
            continue
        med_nt = statistics.median(a["nbr_tiers"])
        dev = abs(med_nt - a["own_t"])
        hit = (dev >= 0.75) or (a["alarm_boards"] >= 4 and a["alarm_boards"] / a["total_boards"] >= 0.30)
        if hit:
            flagged.append({
                "key": k, "name": names.get(k, k),
                "own_tier": _NUM_TIER.get(a["own_t"], "?"),
                "median_neighbor_tier": round(med_nt, 3),
                "deviation": round(dev, 3),
                "total_boards": a["total_boards"],
                "alarm_boards": a["alarm_boards"],
                "alarm_ratio": round(a["alarm_boards"] / a["total_boards"], 3),
            })
    flagged.sort(key=lambda t: -t["deviation"])
    top_flags = flagged[:20]

    print("\n=== AUTOMATIC CROSS-TIER NEIGHBOR AUDIT (逐榜跨档邻居报警) ===")
    print(f"  boards_scanned={boards_scanned} | models_with_neighbors={len(_agg)} | "
          f"flagged_models={len(flagged)} | total_severe_board_alarms={total_severe}")
    for t in top_flags:
        print(f"  [{t['own_tier']}/nbr={t['median_neighbor_tier']} Δ={t['deviation']:.2f}] "
              f"{t['key']:26s} boards={t['total_boards']:3d} alarm={t['alarm_boards']:3d} "
              f"({t['alarm_ratio']:.0%}) | {t['name']}")

    meta["tier_audit"] = {
        "boards_scanned": boards_scanned,
        "flagged_models": len(flagged),
        "total_severe_board_alarms": total_severe,
        "models_with_neighbors": len(_agg),
        "top_flags": top_flags,
    }

    # === AUTOMATIC VERSION-MONOTONICITY AUDIT（同系列版本单调性，只读）===
    # 同一 (vendor, 去版本号骨架) 家族内按浮点版本老→新比较主分；新版本反而更低
    # （< -0.01）即记一条倒挂，并统计两者在共享活跃榜上的原始胜负。绝不改分数/切线。
    va = build_version_audit(rows_out, per_source, w_R, w_E)
    meta["version_audit"] = va
    print("\n=== AUTOMATIC VERSION-MONOTONICITY AUDIT (same-series newer vs older) ===")
    print(f"  checked_pairs={va['checked_pairs']} | inversions={va['inversions_count']}")
    for rec in va["inversions"][:10]:
        print(f"  [{rec['older_tier']}->{rec['newer_tier']} Δ={rec['delta']:+.3f}] "
              f"{rec['family']} | {rec['older_name']} -> {rec['newer_name']} | "
              f"R {rec['h2h_R']} E {rec['h2h_E']}")

    # 将 tier_audit / version_audit 回写进已写出的 out/benchmark_re.json（保持 meta 与文件一致）
    json.dump({"meta": meta, "rows": rows_out, "profiles": profiles},
              open(OUT / "benchmark_re.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # === AUTOMATIC DUPLICATE-SPLIT AUDIT (audit hint only, never auto-merge) ===
    print("\n=== AUTOMATIC DUPLICATE-SPLIT AUDIT (default effort, audit only) ===")
    AUDIT_VENDOR_RE = re.compile(
        r"^(?:nvidia|deepmind|google|meta|microsoft|alibaba|anthropic|openai|claude)+"
        r"|(?:nvidia|deepmind|google|meta|microsoft|alibaba|anthropic|openai|claude)+$"
    )
    AUDIT_TAIL_RE = re.compile(
        r"(?:nvidia|deepmind|google|meta|microsoft|alibaba|anthropic|openai|claude"
        r"|nvfp4|fp8|fp4|bf16|int8|int4|awq|gguf|closedbook|openbook"
        r"|thinking|reasoning|preview|it|(?:19|20)\d{6}|\d{4})$"
    )

    def split_skeleton(key):
        s = AUDIT_VENDOR_RE.sub("", key.split("@")[0])
        for _ in range(6):
            t = AUDIT_TAIL_RE.sub("", s)
            if t == s:
                break
            s = t
        return s

    def_rows = [r for r in rows_out if r["effort"] == "default"]
    suspects = []
    for i, a in enumerate(def_rows):
        for b in def_rows[i + 1:]:
            reasons = []
            if {a["avail"], b["avail"]} == {"仅推理", "仅执行"} and (
                a["name"] == b["name"] or a["name"].startswith(b["name"]) or b["name"].startswith(a["name"])
            ):
                reasons.append("互补单池同名/前缀包含")
            if split_skeleton(a["key"]) == split_skeleton(b["key"]):
                reasons.append("去厂商/量化/日期后缀同骨架")
            if reasons:
                suspects.append((a, b, reasons))
    for a, b, reasons in suspects:
        print(f"  [{'/'.join(reasons)}] {a['key']} ({a['avail']}/{a['tier']}) <-> {b['key']} ({b['avail']}/{b['tier']})")
    print(f"  共 {len(suspects)} 组疑似拆裂候选（仅审计提示，未自动合并）")

    # --- Rule 3: 同厂商 M0–M3 极近分审计（主轴差 <= 0.025 且源重叠 <= 50%，仅提示）---
    def _src_set(k):
        return {x["src"] for x in detail_R.get(k, [])} | {x["src"] for x in detail_E.get(k, [])}

    close_pool = [r for r in def_rows if r["tier"] in ("M0", "M1", "M2", "M3")]
    close_src = {r["key"]: _src_set(r["key"]) for r in close_pool}
    close_pairs, pair_seen = [], set()
    for i, a in enumerate(close_pool):
        for b in close_pool[i + 1:]:
            if a["vendor"] != b["vendor"] or a["vendor"] == "Other":
                continue
            pair = tuple(sorted((a["key"], b["key"])))
            if pair in pair_seen:
                continue
            axes = [(ax, abs(float(a[ax]) - float(b[ax])))
                    for ax in ("S_plan", "S_exec", "E")
                    if a[ax] != "" and b[ax] != ""]
            if not axes:
                continue
            ax, delta = min(axes, key=lambda t: t[1])
            if delta > 0.025:
                continue
            sa, sb = close_src[a["key"]], close_src[b["key"]]
            inter, union = len(sa & sb), len(sa | sb)
            overlap = inter / union if union else 0.0
            if overlap <= 0.5:
                pair_seen.add(pair)
                close_pairs.append((delta, a, b, ax, inter, union, overlap))
    close_pairs.sort(key=lambda t: t[0])
    print("\n--- Rule 3: 同厂商 M0–M3 主轴极近分（Δ<=0.025 且源重叠<=50%，仅审计）---")
    for delta, a, b, ax, inter, union, overlap in close_pairs:
        print(f"  [同厂商主轴极近分 {a['vendor']}] {a['key']}({a['tier']}) <-> {b['key']}({b['tier']}) | "
              f"Δ{ax}={delta:.3f} | 源重叠 {inter}/{union}={overlap:.0%} | "
              f"R {a['R'] or '—'}/{b['R'] or '—'} E {a['E'] or '—'}/{b['E'] or '—'}")
    print(f"  共 {len(close_pairs)} 组同厂商极近分（仅审计提示，未自动合并）")

if __name__ == "__main__":
    main()
