# -*- coding: utf-8 -*-
"""
Free LLM Channel Catalog Generator for llm-benchmark-plane (Schema v1.0)
- 上游公共数据生产端（零用户私钥、零本机延迟测速）
- Layer 1: 3 大每日/定时探活开源雷达（覆盖 80+ 家含免费账号制与免账号渠道）
    * mvalentsev/awesome-free-ai-coding/configs/opencode.json
    * open-free-llm-api/awesome-freellm-apis/status.json
    * ClawLabsAI/free-ai-models/data/models.json
- Layer 2: 12 家官方公开 /v1/models 直连拉取（NVIDIA, ModelScope, HuggingFace, Chutes, SambaNova, OpenRouter, Kilo, Requesty, OpenCode, Navy, OVH, RouteWay）
- 严格对齐 out/benchmark_re.json (M0-M4)，输出 out/free_channels.json（供 ATF Flow 导入）与 out/free_channels.csv
"""
import csv
import json
import re
import sys
import time
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "out"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(BASE / "scripts"))
import fetchlib
from pipeline_re import ALIAS as PLANE_ALIAS

TIMEOUT = 20
BANNED_PROVIDERS = {"groq", "groq-free"}
PROVIDER_ALIAS = {
    "nvidia-nim": "nvidia",
    "openrouter-free": "openrouter",
    "kilo-code": "kilo",
    "ovh-ai-endpoints": "ovh",
    "ovhcloud-ai-endpoints": "ovh",
    "google-gemini": "google-ai-studio",
    "siliconflow": "siliconflow-cn",
    "z-ai-zhipu-ai": "zai-glm",
    "chutes-ai": "chutes",
}
# 渠道级精确别名：(provider, 上游 model_id 小写) -> benchmark_re 规范键。
# 只在目标键真实存在时命中，绝不凭空造模型。
PROVIDER_MODEL_ALIASES = {
    ("opencode", "deepseek-v4.1-flash-free"): "deepseekv4.1flash1017",
}
# 免费渠道目录的正交元数据缺省值（供动态发现、未在 providers_meta.json 登记的渠道兜底）。
CHANNEL_FIELD_DEFAULTS = {
    "trust_tier": "L4",
    "access_mode": "api_key",
    "free_type": "rotating_free",
    "quota_scope": "per_channel",
}
NON_CHAT_KEYWORDS = (
    "embed", "rerank", "guard", "shield", "whisper", "tts", "flux", "sdxl",
    "bge-", "nv-embed", "cosmos-predict", "deplot", "paligemma", "parse",
    "transcribe", "moderation", "audio", "speech", "image-gen", "sora", "veo",
)

def canon_provider(pid):
    p = (pid or "").strip().lower()
    if p in BANNED_PROVIDERS:
        return None
    return PROVIDER_ALIAS.get(p, p)

def load_providers_meta():
    with open(BASE / "providers_meta.json", encoding="utf-8") as f:
        return json.load(f)

def http_get_json(url):
    t0 = time.monotonic()
    try:
        raw = fetchlib.get(url, timeout=TIMEOUT, tries=2, headers={"Accept": "application/json, text/plain, */*"})
        return 200, json.loads(raw), int((time.monotonic() - t0) * 1000), None
    except urllib.error.HTTPError as e:
        return e.code, None, int((time.monotonic() - t0) * 1000), f"HTTP {e.code}"
    except Exception as e:
        return 0, None, int((time.monotonic() - t0) * 1000), str(e)

def norm_key(s):
    if not s:
        return ""
    s = s.lower().strip()
    if "/" in s:
        s = s.split("/")[-1]
    # Normalize fireworks style "v4p1" -> "v4.1", "5p3" -> "5.3"
    s = re.sub(r"(\d)p(\d)", r"\1.\2", s)
    # Strip common provider prefixes like "coding-"
    s = re.sub(r"^coding-", "", s)
    s = re.sub(r":free$", "", s)
    s = re.sub(r"[-_\s]+(free|tee|fp8|bf16|highspeed|fast|uncensored)$", "", s)
    s = re.sub(r"\(free\)$", "", s).strip()
    return re.sub(r"[^a-z0-9.]+", "", s)

def match_benchmark(raw_model_id, raw_name, plane_by_key, provider=None):
    # 渠道级精确别名优先：OpenCode Zen 的 deepseek-v4.1-flash-free 是 M1 级 1017 快照。
    if provider:
        for raw in (raw_model_id, raw_name):
            target = PROVIDER_MODEL_ALIASES.get((provider, (raw or "").strip().lower()))
            if target and target in plane_by_key:
                return plane_by_key[target], f"provider_alias:{target}"

    candidates = []
    for raw in (raw_model_id, raw_name):
        k = norm_key(raw)
        if not k:
            continue
        candidates.append(k)
        k_no_inst = re.sub(r"(instruct|it|thinking|chat|preview|tee|free)$", "", k)
        if k_no_inst and k_no_inst != k:
            candidates.append(k_no_inst)
        k_no_size = re.sub(r"\d+[tb](a\d+b)?$", "", k_no_inst)
        if k_no_size and k_no_size != k_no_inst:
            candidates.append(k_no_size)

    # v3.9: 别名感知——把 Stage-1 归一化后的键再按 pipeline_re 的 ALIAS 映射到规范键，
    # 使 qwen3.8-2.4t-a95b 命中 qwen3.8max、Muse-Spark-Open-816B 命中 musespark1.2。
    expanded = []
    for c in candidates:
        expanded.append(c)
        ali = PLANE_ALIAS.get(c)
        if ali and ali not in expanded:
            expanded.append(ali)
    candidates = expanded

    for c in candidates:
        if c in plane_by_key:
            return plane_by_key[c], f"exact:{c}"

    sorted_keys = sorted(plane_by_key.keys(), key=len, reverse=True)
    for c in candidates:
        for pk in sorted_keys:
            if len(pk) >= 6 and c.startswith(pk):
                rest = c[len(pk):]
                if re.match(r"^(\d+[tb](a\d+b)?|instruct|it|thinking|fast|preview|xhigh|high|medium|low|free|tee|latest|20\d{2}\d{2}|0\d{3}|1\d{3})*$", rest):
                    return plane_by_key[pk], f"prefix:{pk}"
    return None, None

def classify_capacity(provider, ctx, providers_meta):
    """区分 task（可扛 0→200k-300k 长上下文多轮任务，约 2M-4.5M 累计输入）vs burst（仅适合少量单次调用）。"""
    p = provider.lower()
    q = (providers_meta.get(p) or {}).get("quota") or {}
    tpd, rpd, rph, rpm = q.get("tpd"), q.get("rpd"), q.get("rph"), q.get("rpm")

    if ctx is not None and ctx > 0 and ctx < 128000:
        return "burst", f"ctx={ctx // 1000}k (<128k)"
    ctx_note = (f"ctx={ctx // 1000}k(需压缩)" if (ctx and 128000 <= ctx < 200000)
                else f"ctx={ctx // 1000}k" if (ctx and ctx >= 200000)
                else "ctx=unknown")

    if tpd is not None and tpd < 2_000_000:
        return "burst", f"{ctx_note}; TPD={tpd // 1000}K (<2M长任务门槛)"
    if rpd is not None and rpd < 100:
        return "burst", f"{ctx_note}; RPD={rpd} (<100安全线)"
    if p == "ovh":
        return "burst", f"{ctx_note}; 2RPM+2MB payload上限"
    if p == "huggingface":
        return "burst", f"{ctx_note}; 月度免费额度(适合突发/轻任务)"
    if (rpm and rpm >= 15 and not tpd and (rpd is None or rpd >= 200)) or (rph and rph >= 100):
        return "task", f"{ctx_note}; 可持续配额({q.get('note', '')[:38]})"
    if rpd is not None and rpd >= 200:
        return "task", f"{ctx_note}; RPD={rpd}"
    return "burst", f"{ctx_note}; 限额未知/保守归burst"

def is_free_model(provider, item):
    mid = item.get("id", "")
    low = mid.lower()
    if any(kw in low for kw in NON_CHAT_KEYWORDS):
        return False
    if provider == "openrouter":
        pr = item.get("pricing") or {}
        try:
            return float(pr.get("prompt", "1") or "1") == 0.0 and float(pr.get("completion", "1") or "1") == 0.0
        except Exception:
            return False
    if provider == "kilo":
        pr = item.get("pricing") or {}
        return bool(item.get("isFree")) or mid.endswith(":free") or str(pr.get("prompt", "")) in ("0", "0.0")
    if provider == "requesty":
        return item.get("input_price") in (0, "0", 0.0) or mid.endswith(":free")
    if provider == "navy":
        return item.get("premium") is False
    if provider == "routeway":
        return mid.endswith(":free") or bool(item.get("is_free"))
    if provider == "opencode":
        return ("free" in low) or bool(item.get("isFree"))
    if provider in ("nvidia", "ovh", "modelscope", "chutes", "sambanova", "huggingface"):
        return True
    return False

def main():
    bm_path = OUT / "benchmark_re.json"
    if not bm_path.exists():
        raise FileNotFoundError(f"{bm_path} not found. Run scripts/pipeline_re.py first.")
    with open(bm_path, encoding="utf-8") as f:
        bm = json.load(f)
    plane_by_key = {r["key"]: r for r in bm["rows"] if r["effort"] == "default"}
    providers_meta = load_providers_meta()

    source_status = []
    merged = {}  # (provider, model_id.lower()) -> record

    def ensure_provider(pid, base_url="", display_name=None):
        if pid in providers_meta:
            return
        env_hint = re.sub(r"[^A-Z0-9]+", "_", pid.upper()) + "_API_KEY"
        providers_meta[pid] = {
            "display_name": display_name or pid,
            "base_url": base_url or "",
            "models_url": None,
            "api_format": "openai-compat",
            "auth_type": "free_account",
            "auth_env_hint": env_hint,
            "probe_policy": "allow_on_demand",
            "signup_url": "",
            "quota": {"rpm": None, "rph": None, "rpd": None, "tpd": None, "note": "Discovered via community radar"},
        }

    def add_item(provider, model_id, name, ctx, source_tag, upstream_status):
        pid = canon_provider(provider)
        if not pid or not model_id:
            return
        if any(kw in model_id.lower() for kw in NON_CHAT_KEYWORDS):
            return
        k = (pid, model_id.lower())
        cur = merged.get(k)
        if cur is None:
            merged[k] = {
                "provider": pid,
                "model_id": model_id,
                "raw_name": name or model_id,
                "context_window": int(ctx) if isinstance(ctx, (int, float)) and ctx > 0 else None,
                "upstream_sources": [source_tag],
                "upstream_status": upstream_status,
            }
        else:
            if source_tag not in cur["upstream_sources"]:
                cur["upstream_sources"].append(source_tag)
            if cur["context_window"] is None and isinstance(ctx, (int, float)) and ctx > 0:
                cur["context_window"] = int(ctx)
            if upstream_status == "live":
                cur["upstream_status"] = "live"

    # --- Layer 1A: awesome-free-ai-coding/configs/opencode.json (80+ probe-verified free-account & keyless providers) ---
    oc_url = "https://raw.githubusercontent.com/mvalentsev/awesome-free-ai-coding/main/configs/opencode.json"
    st, data, ms, err = http_get_json(oc_url)
    cnt = 0
    if st == 200 and isinstance(data, dict):
        provs = data.get("provider", data.get("providers", {}))
        for raw_pid, cfg in provs.items():
            pid = canon_provider(raw_pid)
            if not pid or not isinstance(cfg, dict):
                continue
            base_url = (cfg.get("options") or {}).get("baseURL", "")
            models = cfg.get("models") or {}
            if not models:
                continue
            ensure_provider(pid, base_url=base_url, display_name=cfg.get("name") or pid)
            for mid, mcfg in models.items():
                mname = (mcfg.get("name") if isinstance(mcfg, dict) else None) or mid
                ctx = None
                if isinstance(mcfg, dict):
                    lim = mcfg.get("limit") or {}
                    ctx = lim.get("context") or mcfg.get("context_length")
                add_item(pid, mid, mname, ctx, "radar:awesome-free-ai-coding", "radar_verified")
                cnt += 1
    source_status.append({"source": "radar:awesome-free-ai-coding", "url": oc_url, "status": st, "ms": ms, "free_count": cnt, "error": err})

    # --- Layer 1B: awesome-freellm-apis/status.json (23 operational providers status enrichment) ---
    st_url = "https://raw.githubusercontent.com/open-free-llm-api/awesome-freellm-apis/main/status.json"
    st, data, ms, err = http_get_json(st_url)
    cnt = 0
    if st == 200 and isinstance(data, dict):
        for p in data.get("providers", []):
            pid = canon_provider(p.get("slug", ""))
            if not pid:
                continue
            if pid in providers_meta:
                providers_meta[pid]["radar_operational"] = p.get("status")
                if p.get("tagline") and not providers_meta[pid]["quota"].get("note"):
                    providers_meta[pid]["quota"]["note"] = p["tagline"][:100]
            cnt += 1
    source_status.append({"source": "radar:awesome-freellm-apis", "url": st_url, "status": st, "ms": ms, "providers_enriched": cnt, "error": err})

    # --- Layer 1C: ClawLabsAI/free-ai-models (OpenRouter :free real-time radar) ---
    cl_url = "https://raw.githubusercontent.com/ClawLabsAI/free-ai-models/main/data/models.json"
    st, data, ms, err = http_get_json(cl_url)
    cnt = 0
    if st == 200 and data is not None:
        items = data if isinstance(data, list) else data.get("models", data.get("data", []))
        for it in items:
            if not isinstance(it, dict):
                continue
            mid = it.get("id") or it.get("model_id") or it.get("slug") or ""
            ctx = it.get("context_length") or it.get("context") or it.get("contextWindow")
            add_item("openrouter", mid, it.get("name") or mid, ctx, "radar:ClawLabsAI/free-ai-models", "radar_only")
            cnt += 1
    source_status.append({"source": "radar:ClawLabsAI/free-ai-models", "url": cl_url, "status": st, "ms": ms, "free_count": cnt, "error": err})

    # --- Layer 2: 12 Direct Official Public /v1/models Pulls ---
    for pid, cfg in list(providers_meta.items()):
        url = cfg.get("models_url")
        if not url:
            continue
        st, data, ms, err = http_get_json(url)
        cnt = 0
        if st == 200 and data is not None:
            items = data.get("data", data if isinstance(data, list) else [])
            for it in items:
                if not isinstance(it, dict) or not is_free_model(pid, it):
                    continue
                mid = it.get("id", "")
                ctx = it.get("context_length") or it.get("context_window")
                add_item(pid, mid, it.get("name") or mid, ctx, f"official:{pid}", "live")
                cnt += 1
        source_status.append({"source": f"official:{pid}", "url": url, "status": st, "ms": ms, "free_count": cnt, "error": err})

    # --- Join with benchmark_re.json ---
    entries, unrated = [], []
    for rec in merged.values():
        brow, rule = match_benchmark(rec["model_id"], rec["raw_name"], plane_by_key, rec["provider"])
        cap, cap_reason = classify_capacity(rec["provider"], rec["context_window"], providers_meta)
        pmeta = providers_meta.get(rec["provider"], {})
        if brow:
            entries.append({
                "provider": rec["provider"],
                "auth_type": pmeta.get("auth_type", "free_account"),
                "model_id": rec["model_id"],
                "plane_key": brow["key"],
                "display_name": brow["name"],
                "tier": brow["tier"],
                "trust_tier": pmeta.get("trust_tier", "L4"),
                "access_mode": pmeta.get("access_mode", "api_key"),
                "free_type": pmeta.get("free_type", "rotating_free"),
                "quota_scope": pmeta.get("quota_scope", "per_channel"),
                "S_plan": brow["S_plan"],
                "S_exec": brow["S_exec"],
                "R": brow["R"],
                "E": brow["E"],
                "capacity": cap,
                "capacity_reason": cap_reason,
                "context_window": rec["context_window"],
                "latency": None,  # Strictly delegated to ATF local on-demand probe
                "upstream_sources": rec["upstream_sources"],
                "upstream_status": rec["upstream_status"],
                "match_rule": rule,
            })
        else:
            unrated.append({
                "provider": rec["provider"],
                "auth_type": pmeta.get("auth_type", "free_account"),
                "model_id": rec["model_id"],
                "raw_name": rec["raw_name"],
                "tier": "UNRATED",
                "capacity": cap,
                "capacity_reason": cap_reason,
                "context_window": rec["context_window"],
                "upstream_sources": rec["upstream_sources"],
                "upstream_status": rec["upstream_status"],
            })

    tier_rank = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "M4": 4, "仅R": 5}
    entries.sort(key=lambda r: (
        tier_rank.get(r["tier"], 9),
        0 if r["capacity"] == "task" else 1,
        -(float(r["S_exec"]) if r["S_exec"] != "" else float(r["E"]) if r["E"] != "" else -99.0),
        r["provider"],
    ))
    unrated.sort(key=lambda r: (0 if r["capacity"] == "task" else 1, r["provider"], r["model_id"]))

    # --- 输出前补齐渠道正交元数据：静态 25 家与社区雷达动态发现的渠道一视同仁 ---
    for pid, cfg in providers_meta.items():
        for fld, default in CHANNEL_FIELD_DEFAULTS.items():
            cfg.setdefault(fld, default)
        if not (cfg.get("constraints") or "").strip():
            note = ((cfg.get("quota") or {}).get("note") or "").strip()
            cfg["constraints"] = (f"社区雷达发现，配额以官方页面为准（{note[:60]}）" if note
                                  else "社区雷达发现，配额与稳定性以官方页面为准，适合轻量任务")

    summary = {
        "providers_total": len(providers_meta),
        "providers_with_matched_models": len({e["provider"] for e in entries}),
        "total_discovered_unique": len(merged),
        "matched_count": len(entries),
        "unrated_count": len(unrated),
        "by_tier": {t: sum(1 for r in entries if r["tier"] == t) for t in ("M0", "M1", "M2", "M3", "M4", "仅R")},
        "task_capable_by_tier": {
            t: sum(1 for r in entries if r["tier"] == t and r["capacity"] == "task")
            for t in ("M0", "M1", "M2", "M3", "M4")
        },
    }

    payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "benchmark_ref": {
            "generated_at": bm["meta"].get("generated_at"),
            "cuts": bm["meta"]["cuts"],
            "nrmse": bm["meta"].get("nrmse"),
        },
        "providers": providers_meta,
        "source_status": source_status,
        "summary": summary,
        "entries": entries,
        "unrated_watchlist": unrated,
    }
    with open(OUT / "free_channels.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    csv_fields = ["tier", "display_name", "plane_key", "S_plan", "S_exec", "E",
                  "provider", "auth_type", "model_id", "capacity", "context_window",
                  "capacity_reason", "upstream_status", "match_rule"]
    with open(OUT / "free_channels.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(entries)

    print(f"[free_channels v1.1] Providers={summary['providers_total']} (matched={summary['providers_with_matched_models']}) | Discovered={summary['total_discovered_unique']} | Matched={summary['matched_count']} | Unrated={summary['unrated_count']}")
    print(f"[free_channels v1.1] By tier: {summary['by_tier']} | task-capable: {summary['task_capable_by_tier']}")
    print("\n=== M1 FREE CHANNELS ===")
    for e in entries:
        if e["tier"] == "M1":
            print(f"  [M1] {e['display_name']:24s} (M1={e['S_exec']}) | {e['provider']:20s} | {e['model_id']:40s} | {e['capacity']} | {e['upstream_status']}")
    print("\n=== M2 TASK-CAPABLE FREE CHANNELS ===")
    for e in entries:
        if e["tier"] == "M2" and e["capacity"] == "task":
            print(f"  [M2] {e['display_name']:24s} (E={e['E']}) | {e['provider']:20s} | {e['model_id']:40s} | {e['capacity']} | {e['upstream_status']}")

if __name__ == "__main__":
    main()
