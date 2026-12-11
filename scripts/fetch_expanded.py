#!/usr/bin/env python3
"""Fetch expanded independent benchmark sources across all 4 quadrants (priv_R, priv_E, pub_R, pub_E).

Each source carries an explicit `org` (independent organization/maintainer).
Quadrant diversity counts unique `org`s (>= 10 per quadrant), while individual
sub-boards participate independently in LOO-IRLS weight fitting.
"""
from __future__ import annotations

import concurrent.futures
import csv
import io
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "expanded"

# v3.19: HuggingFace Hub orgs queried for model repo createdAt dates, plus a
# suffix filter that drops derivative/quantization repos (never a base release).
HF_RELEASE_ORGS = ("Qwen", "zai-org", "THUDM", "MiniMaxAI", "moonshotai", "deepseek-ai",
                   "stepfun-ai", "inclusionAI", "upstage", "mistralai", "nvidia",
                   "meta-llama", "google", "openai")
_HF_SKIP_RE = re.compile(r"(?:tokenizer|gguf|fp8|fp4|bf16|nvfp4|awq|gptq|int4|int8|bnb|mlx|exl2|onnx)$", re.I)


def _merge_earliest(merged, key, dt):
    """Keep the earliest well-formed date per key; later listings never win."""
    if not key or not dt or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(dt)):
        return False
    cur = merged.get(key)
    if cur is None or dt < cur:
        merged[key] = dt
        return True
    return False

# (source_id, org, pool, is_public, kind, target, note)
EXPANDED_REGISTRY = [
    # --- LiveBench 2.0 (Abacus.AI, private contamination-free rolling sets) ---
    ("lb2_reasoning", "livebench", "R", False, "livebench", "Reasoning", "LiveBench 2.0 Reasoning"),
    ("lb2_research", "livebench", "R", False, "livebench", "Research", "LiveBench 2.0 Research"),
    ("lb2_data_analysis", "livebench", "R", False, "livebench", "Data Analysis", "LiveBench 2.0 Data Analysis"),
    ("lb2_coding", "livebench", "E", False, "livebench", "Coding", "LiveBench 2.0 Coding"),
    ("lb2_agentic", "livebench", "E", False, "livebench", "Agentic", "LiveBench 2.0 Agentic"),
    ("lb2_design", "livebench", "E", False, "livebench", "Design", "LiveBench 2.0 Design"),

    # --- Scale Labs (private hidden-test & public pro) ---
    ("scale_hle_diamond", "scale", "R", False, "scale", "hle-diamond", "Scale HLE Diamond"),
    ("scale_rsi_bench", "scale", "E", False, "scale", "rsi-bench", "Scale RSI Bench"),
    ("scale_cooperation", "scale", "E", False, "scale", "cooperation-bench", "Scale Cooperation Bench"),
    ("scale_mcp_atlas", "scale", "E", False, "scale", "mcp_atlas", "Scale MCP Atlas"),
    ("scale_hil", "scale", "E", False, "scale", "hil", "Scale HiL-Bench"),
    ("scale_rli", "scale", "E", False, "scale", "rli", "Scale Remote Labor Index"),
    ("scale_swe_pro_v2", "swe_pro", "E", True, "scale", "swe_bench_pro_public_v2", "SWE-Bench Pro V2 Public"),

    # --- Pydantic AI Model Registry (clean Markdown tables of independent orgs) ---
    ("epoch_frontiermath", "epoch", "R", False, "pydantic", "frontiermath", "Epoch FrontierMath T1-3"),
    ("epoch_frontiermath_t4", "epoch", "R", False, "pydantic", "frontiermath_t4", "Epoch FrontierMath T4"),
    ("simplebench", "simplebench", "R", False, "pydantic", "simplebench", "SimpleBench Private"),
    ("arc_agi_2", "arcprize", "R", False, "pydantic", "arc_agi_2", "ARC-AGI-2"),
    ("lmarena_text", "lmarena", "R", False, "pydantic", "lmarena", "LMArena Text Elo"),
    ("kaggle_chess", "kaggle_game", "R", False, "pydantic", "chess", "Kaggle Chess Puzzles"),
    ("kaggle_mystery", "kaggle_game", "R", False, "pydantic", "mystery_game", "Mystery Game Puzzles"),
    ("pydantic_decision", "pydantic_evals", "R", False, "pydantic", "pydantic_ai_decision", "Pydantic AI Decision"),
    ("pydantic_research", "pydantic_evals", "R", False, "pydantic", "research_deck", "Pydantic Research Deck"),
    ("pydantic_sql", "pydantic_evals", "E", False, "pydantic", "sql_data_analysis", "Pydantic SQL Data Analysis"),
    ("pydantic_ui", "pydantic_evals", "E", False, "pydantic", "ui_compose", "Pydantic UI Compose"),
    ("pydantic_browser", "pydantic_evals", "E", False, "pydantic", "browser_use", "Browser Use Bench"),
    ("gpqa_diamond", "gpqa", "R", True, "pydantic", "gpqa", "GPQA Diamond"),
    ("aime_pub", "aime", "R", True, "pydantic", "aime", "AIME"),
    ("sakana_ale_bench", "sakana", "E", True, "pydantic", "ale_bench", "Sakana ALE-Bench"),

    # --- Direct Primary JSON/JSONL/HTML Feeds ---
    ("matharena", "matharena", "R", False, "matharena", "https://matharena.ai/models", "ETH MathArena"),
    ("lisanbench", "lisanbench", "R", True, "lisanbench", "https://lisanbench.com/data/core.json", "LisanBench"),
    # swe_bench_live REMOVED (Batch-1): upstream swe-bench-live reports-0605.jsonl carries
    # corrupted negative scores (e.g. -5707.67, -9761.67) that poison the scale; the negative-
    # raw guard in pipeline_re.load_expanded() also drops them, so the board is no longer active.
    ("sierra_tau_bench", "sierra", "E", True, "steel_table", "https://leaderboard.steel.dev/leaderboards/tau-bench/", "Sierra tau-bench"),
    ("designarena_webdev", "designarena", "E", False, "designarena", "https://www.designarena.ai/leaderboard", "Design Arena Overall"),

    # --- BenchLM __NEXT_DATA__ JSON (independent org boards) ---
    ("andon_vending2", "andon", "E", False, "benchlm", "vendingbench2", "Andon Labs Vending-Bench 2"),
    ("nebius_swe_rebench", "nebius", "E", False, "benchlm", "swe-rebench", "Nebius SWE-rebench"),
    ("lmarena_agent", "lmarena", "E", False, "benchlm", "arena-agent", "LMArena Agent"),
    ("ppbench", "ppbench", "R", True, "benchlm", "ppbench", "Pencil Puzzle Bench"),
    ("thudm_longbench_v2", "thudm", "R", True, "benchlm", "longbench-v2", "THUDM LongBench v2"),
    ("openai_mrcr_v2", "openai_eval", "R", True, "benchlm", "mrcrv2", "OpenAI MRCR v2"),
    ("supergpqa", "supergpqa", "R", True, "benchlm", "supergpqa", "SuperGPQA"),
    ("stembench", "stembench", "R", True, "benchlm", "stembench", "STEMBench"),
    ("hku_osworld", "osworld", "E", True, "benchlm", "osworld-verified", "HKU OSWorld Verified"),
    ("berkeley_bfcl_v4", "berkeley_bfcl", "E", True, "benchlm", "bfcl-v4", "UC Berkeley BFCL v4"),
    ("toolathlon", "toolathlon", "E", True, "benchlm", "toolathlonverified", "ToolAthlon Verified"),

    # --- BenchLM Batch-1 Channel Doubling (50 pure R/E independent boards) ---
    ("bl_aa_automation", "aa", "E", False, "benchlm", "aaautomationbench", "AA AutomationBench"),
    ("bl_aa_cwebench", "aa", "E", False, "benchlm", "aacwebench", "AA CWE-Bench"),
    ("bl_aalivecodebench", "livecodebench", "E", True, "benchlm", "aalivecodebench", "AA LiveCodeBench"),
    ("bl_agenticrl", "agenticrl", "E", True, "benchlm", "agenticrl-bench", "AgenticRL Bench"),
    ("bl_agentslastexam", "agentslastexam", "E", True, "benchlm", "agentslastexam", "Agents Last Exam"),
    ("bl_aliencode", "explorationbench", "E", False, "benchlm", "explorationbench-aliencode", "ExplorationBench AlienCode"),
    ("bl_alienlogic", "explorationbench", "R", False, "benchlm", "explorationbench-alienlogic", "ExplorationBench AlienLogic"),
    ("bl_arcagi3", "arcprize", "R", False, "benchlm", "arcagi3", "ARC-AGI-3"),
    ("bl_browsecomp", "openai_browsecomp", "R", True, "benchlm", "browsecomp", "OpenAI BrowseComp"),
    ("bl_bughunt", "bughunt", "E", False, "benchlm", "bug-hunt-bench", "Bug Hunt Bench"),
    ("bl_cursorbench", "cursor", "E", False, "benchlm", "cursorbench", "CursorBench"),
    ("bl_cwebench", "cwe_bench", "E", True, "benchlm", "cwe-bench", "CWE-Bench"),
    ("bl_cybergym", "cybergym", "E", True, "benchlm", "cybergym", "CyberGym"),
    ("bl_deepsearchqa", "deepsearchqa", "R", False, "benchlm", "deepsearchqa", "DeepSearchQA"),
    ("bl_deepswe11", "deepswe", "E", False, "benchlm", "mercordeepswe11", "DeepSWE 1.1"),
    ("bl_draco", "perplexity", "R", False, "benchlm", "draco", "Perplexity DRACO"),
    ("bl_facts_search", "google_facts", "R", False, "benchlm", "facts-search", "Google FACTS Search"),
    ("bl_frontiercode", "frontiercode", "E", False, "benchlm", "frontiercode", "FrontierCode"),
    ("bl_frontiercode2", "frontiercode", "E", False, "benchlm", "frontiercode-2", "FrontierCode 2"),
    ("bl_frontiercs2", "frontiercs", "E", False, "benchlm", "frontiercs-2", "FrontierCS 2"),
    ("bl_frontiermemory", "frontiermemory", "R", False, "benchlm", "frontiermemory", "FrontierMemory"),
    ("bl_frontierphysics", "frontierphysics", "R", False, "benchlm", "frontierphysics", "FrontierPhysics"),
    ("bl_frontierrsi", "frontierrsi", "E", False, "benchlm", "frontierrsi", "FrontierRSI"),
    ("bl_frontierswe", "frontierswe", "E", False, "benchlm", "frontierswe", "FrontierSWE"),
    ("bl_frontierswev2", "frontierswe", "E", False, "benchlm", "frontierswev2", "FrontierSWE v2"),
    ("bl_hmmtfeb2026", "hmmt", "R", True, "benchlm", "hmmtfeb2026", "HMMT Feb 2026"),
    ("bl_ifbench", "allenai_ifbench", "R", True, "benchlm", "ifbench", "AllenAI IFBench"),
    ("bl_ifeval", "google_ifeval", "R", True, "benchlm", "ifeval", "Google IFEval"),
    ("bl_jobbench", "jobbench", "E", False, "benchlm", "jobbench", "JobBench"),
    ("bl_lisanbench", "lisanbench", "R", True, "benchlm", "lisanbench", "LisanBench"),
    ("bl_livecodebench_pro", "livecodebench", "E", True, "benchlm", "livecodebench-pro", "LiveCodeBench Pro"),
    ("bl_matharena_apex", "matharena", "R", False, "benchlm", "apex", "MathArena Apex"),
    ("bl_nl2repo", "nl2repo", "E", False, "benchlm", "nl2repo", "NL2Repo"),
    ("bl_officeqapro", "officeqa", "E", False, "benchlm", "officeqapro", "OfficeQA Pro"),
    ("bl_posttrainbench", "posttrainbench", "E", True, "benchlm", "posttrainbench", "PostTrainBench"),
    ("bl_reactnative", "reactnative", "E", True, "benchlm", "reactnativeevals", "React Native Evals"),
    ("bl_researchclaw", "researchclaw", "R", False, "benchlm", "researchclawbench", "ResearchClaw Bench"),
    ("bl_scale_multichallenge", "scale", "R", False, "benchlm", "scale-multichallenge", "Scale MultiChallenge"),
    ("bl_scale_swe_atlas", "scale", "E", False, "benchlm", "scale-swe-atlas-overall", "Scale SWE-Atlas Overall"),
    ("bl_scale_tool_enterprise", "scale", "E", False, "benchlm", "scale-tool-use-enterprise", "Scale Tool Use Enterprise"),
    ("bl_seniorswebench", "seniorswebench", "E", False, "benchlm", "seniorswebench", "Senior SWE-Bench"),
    ("bl_swebench_multilingual", "swebench", "E", True, "benchlm", "swe-bench-multilingual", "SWE-bench Multilingual"),
    ("bl_swebench_pro", "swe_pro", "E", True, "benchlm", "swe-bench-pro", "SWE-bench Pro"),
    ("bl_swebench_verified", "swebench", "E", True, "benchlm", "swe-bench-verified", "SWE-bench Verified"),
    ("bl_swemarathon", "swemarathon", "E", False, "benchlm", "swemarathon", "SWE-Marathon"),
    ("bl_terminal_bench", "tbench", "E", True, "benchlm", "terminal-bench", "Terminal-Bench 2.1"),
    ("bl_vulcanbench", "vulcanbench", "E", False, "benchlm", "vulcanbench", "VulcanBench"),
    ("bl_wideresearch", "wideresearch", "R", False, "benchlm", "wideresearch", "WideResearch"),

    # --- Batch-2 pure R/E expansion (vertical boards permanently excluded, see
    # data/expanded/_excluded_sources.md). 24 private + 7 public, net +28 active. ---
    # Private E (13)
    ("bl_mirrorcode", "epoch", "E", False, "benchlm", "mirrorcode", "MirrorCode"),
    ("bl_openhandsindex", "openhands", "E", False, "benchlm", "openhandsindex", "OpenHands Index"),
    ("bl_valsreverseeng", "vals", "E", False, "benchlm", "valsreverseengbench", "Vals Reverse Engineering Bench"),
    ("bl_compilebench", "compilebench", "E", False, "benchlm", "compilebench", "CompileBench"),
    ("bl_mercor_apex_swe", "mercor", "E", False, "benchlm", "mercorapexsweinspect", "Mercor APEX SWE Inspect"),
    ("bl_designarena_website", "designarena", "E", False, "benchlm", "designarenawebsite", "Design Arena Website"),
    ("pydantic_structured_output", "pydantic_evals", "E", False, "pydantic", "structured_output", "Pydantic Structured Output"),
    ("bl_yc_bench", "yc_bench", "E", False, "benchlm", "yc-bench", "YC Bench"),
    ("bl_pinchbench", "pinchbench", "E", False, "benchlm", "pinchbench", "PinchBench"),
    ("steel_osworld_2", "osworld", "E", False, "steel_table", "https://leaderboard.steel.dev/leaderboards/osworld-2/", "OSWorld 2"),
    ("bl_exploitgym", "exploitgym", "E", False, "benchlm", "exploitgym", "ExploitGym"),
    ("bl_secbenchpro", "secbenchpro", "E", False, "benchlm", "secbenchpro", "SecBench Pro"),
    ("bl_aa_itbench", "aa", "E", False, "benchlm", "aaitbench", "AA ITBench"),
    # Private R (11)
    ("bl_game_arena", "kaggle_game", "R", False, "benchlm", "game-arena", "Game Arena"),
    ("bl_ebr_bench", "epoch", "R", False, "benchlm", "ebr-bench", "EBR Bench"),
    ("bl_babaisbench", "babaisbench", "R", False, "benchlm", "babaisbench", "Baba Is Bench"),
    ("bl_weirdml", "weirdml", "R", False, "benchlm", "weirdml", "WeirdML"),
    ("bl_aa_omniscience", "aa", "R", False, "benchlm", "aaomniscienceindex", "AA Omniscience Index"),
    ("bl_facts_grounding", "google_facts", "R", False, "benchlm", "facts-grounding", "Google FACTS Grounding"),
    ("bl_facts", "google_facts", "R", False, "benchlm", "facts", "Google FACTS"),
    ("bl_mercor_deepresearch2", "mercor", "R", False, "benchlm", "mercordeepresearchbench2", "Mercor DeepResearch Bench 2"),
    ("bl_mercor_superchem", "mercor", "R", False, "benchlm", "mercor-superchem", "Mercor SuperChem"),
    ("bl_frontierbioml", "frontierbioml", "R", False, "benchlm", "frontierbioml", "Frontier BioML"),
    ("bl_pokeragent", "vals", "R", False, "benchlm", "pokeragent", "Poker Agent Bench"),
    # Public E (2)
    ("bl_tau2_bench", "sierra", "E", True, "benchlm", "tau2-bench", "Tau2 Bench"),
    ("bl_livecodebench_v6", "livecodebench", "E", True, "benchlm", "livecodebench-v6", "LiveCodeBench v6"),
    # Public R (5)
    ("pydantic_simpleqa", "simpleqa", "R", True, "pydantic", "simpleqa", "SimpleQA"),
    ("bl_mmlu_pro", "mmlu_pro", "R", True, "benchlm", "mmlu-pro", "MMLU Pro"),
    ("bl_math_500", "math500", "R", True, "benchlm", "math-500", "MATH-500"),
    ("bl_global_mmlu_lite", "mmlu", "R", True, "benchlm", "global-mmlu-lite", "Global MMLU Lite"),
    ("bl_imoanswerbench", "imo", "R", True, "benchlm", "imoanswerbench", "IMO Answer Bench"),
]


def http_get(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def parse_float(s: str) -> float | None:
    if s is None:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(s).replace(",", ""))
    return float(m.group(0)) if m else None


def fetch_livebench_all() -> dict[str, dict[str, float]]:
    rel = "20261106"
    try:
        html = http_get("https://livebench.ai/")
        m = re.search(r'src="(\./static/js/main\.[^"]+\.js)"', html)
        if m:
            js = http_get("https://livebench.ai/" + m.group(1).lstrip("./"))
            ym = re.search(r'Yt=\[([^\]]+)\]', js)
            if ym:
                rels = re.findall(r'["\'](\d{8})["\']', ym.group(1))
                if rels:
                    rel = rels[-1]
    except Exception:
        pass

    csv_txt = http_get(f"https://livebench.ai/data/{rel}/table.csv")
    cat_txt = http_get(f"https://livebench.ai/data/{rel}/categories.json")
    cats = json.loads(cat_txt)
    rows = list(csv.DictReader(io.StringIO(csv_txt)))

    cat_tasks: dict[str, list[str]] = {}
    for k, v in cats.items():
        if isinstance(v, list):
            cat_tasks[k] = v
        elif isinstance(v, dict):
            for sk, sv in v.items():
                if isinstance(sv, list):
                    cat_tasks[sk] = sv

    out: dict[str, dict[str, float]] = {}
    for cat_name, tasks in cat_tasks.items():
        scores: dict[str, float] = {}
        for r in rows:
            model = (r.get("model") or r.get("Model") or "").strip()
            if not model:
                continue
            vals = []
            for t in tasks:
                if t in r and r[t] not in ("", None, "None", "nan"):
                    fv = parse_float(r[t])
                    if fv is not None:
                        vals.append(fv)
            if vals:
                scores[model] = round(sum(vals) / len(vals), 4)
        if scores:
            out[cat_name] = scores
    return out


def fetch_scale_board(slug: str) -> dict[str, float]:
    html = http_get(f"https://labs.scale.com/leaderboard/{slug}")
    scores: dict[str, float] = {}
    unesc = html.replace('\\"', '"')
    # Prefer RSC JSON objects ("model": "...", ... "score": ...) to avoid metadata tables
    for m in re.finditer(r'"model"\s*:\s*"([^"]{3,80})"[^}]{0,300}"score"\s*:\s*(-?\d+(?:\.\d+)?)', unesc):
        mod, sc = m.group(1).strip(), float(m.group(2))
        if mod not in scores:
            scores[mod] = sc
    if len(scores) >= 5:
        return scores
    # Fallback to HTML table filtering out obvious metadata labels
    BAD = ("total", "subset", "samples", "tasks", "blockers", "infra", "category", "domain", "metric")
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        tds = [re.sub(r"<[^>]+>", "", td).strip() for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) >= 2:
            model, val = None, None
            for cell in tds:
                if not cell or re.fullmatch(r"\d+\.?|NEW", cell, re.I):
                    continue
                if model is None:
                    if any(b in cell.lower() for b in BAD):
                        break
                    model = re.sub(r"\s+", " ", cell)
                else:
                    if "%" in cell or "±" in cell or re.fullmatch(r"\d+(?:\.\d+)?", cell):
                        v = parse_float(cell)
                        if v is not None:
                            val = v
                            break
            if model and val is not None and model not in scores:
                scores[model] = val
    return scores


def fetch_pydantic_board(slug: str) -> dict[str, float]:
    txt = http_get(f"https://pydantic.dev/models/benchmarks/{slug}/")
    scores: dict[str, float] = {}
    for line in txt.splitlines():
        if not line.strip().startswith("|"):
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) < 4 or not re.fullmatch(r"\d+", parts[0]):
            continue
        m_name = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", parts[1]).strip()
        val, effort = None, ""
        if len(parts) >= 4 and ("%" in parts[3] or re.fullmatch(r"[\d,.]+%?", parts[3])):
            effort = parts[2].strip()
            val = parse_float(parts[3])
        if val is None:
            val = parse_float(parts[2])
        if m_name and val is not None:
            key = f"{m_name} ({effort})" if effort and effort not in ("–", "-", "—", "") else m_name
            if key not in scores:
                scores[key] = val
    return scores


def fetch_benchlm_board(slug: str) -> dict[str, float]:
    html = http_get(f"https://benchlm.ai/benchmarks/{slug}")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return {}
    data = json.loads(m.group(1))
    rows = data.get("props", {}).get("pageProps", {}).get("leaderboard") or []
    scores: dict[str, float] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        model = (r.get("model") or r.get("name") or "").strip()
        sc = r.get("score") if r.get("score") is not None else r.get("value")
        if model and sc is not None:
            fv = parse_float(str(sc))
            if fv is not None and model not in scores:
                scores[model] = fv
    return scores


def fetch_matharena(url: str) -> dict[str, float]:
    scores: dict[str, float] = {}
    for u in (url, "https://matharena.ai/"):
        try:
            html = http_get(u)
        except Exception:
            continue
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
            cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            if len(cells) >= 4 and cells[0].lower() not in ("rank", "recommendation", "model"):
                # find model cell and % cell
                model = re.sub(r"\s*⚠️\s*", "", cells[1]).strip() if re.search(r"#?\d+", cells[0]) else cells[0]
                pct_cells = [c for c in cells[1:] if "%" in c]
                if model and pct_cells:
                    v = parse_float(pct_cells[0])
                    if v is not None and model not in scores:
                        scores[model] = v
        if len(scores) >= 10:
            break
    return scores


def fetch_lisanbench(url: str) -> dict[str, float]:
    d = json.loads(http_get(url))
    id_to_label = {m["id"]: (m.get("label") or m["id"]) for m in d.get("models", []) if "id" in m}
    scores: dict[str, float] = {}
    for row in d.get("aggregated", []):
        if not isinstance(row, dict):
            continue
        mid = row.get("model_id") or row.get("id") or row.get("model")
        name = id_to_label.get(mid, str(mid or "")).strip()
        val = None
        for k in ("difficulty_weighted_mean", "difficulty_weighted", "weighted_mean", "mean_length", "path_length_mean", "score"):
            if k in row and row[k] is not None:
                val = parse_float(str(row[k]))
                break
        if val is None:
            for k, v in row.items():
                if isinstance(v, (int, float)) and any(t in k.lower() for t in ("weight", "length", "score")):
                    val = float(v)
                    break
        if name and val is not None and name not in scores:
            scores[name] = val
    return scores


def fetch_swebench_live(url: str) -> dict[str, float]:
    txt = http_get(url)
    scores: dict[str, float] = {}
    for line in txt.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("set") not in ("verified", "lite", "full"):
            continue
        name = (r.get("name") or "").strip()
        total = parse_float(str(r.get("total", 0))) or 0.0
        resolved = parse_float(str(r.get("resolved", 0))) or 0.0
        if name and total > 0:
            pct = round(100.0 * resolved / total, 2)
            if name not in scores or pct > scores[name]:
                scores[name] = pct
    return scores


def fetch_steel_table(url: str) -> dict[str, float]:
    html = http_get(url)
    scores: dict[str, float] = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) >= 2:
            model = cells[0].split(" New")[0].strip()
            pct_cells = [c for c in cells[1:] if "%" in c]
            if model and pct_cells:
                v = parse_float(pct_cells[0])
                if v is not None and model not in scores:
                    scores[model] = v
    return scores


def fetch_designarena(url: str) -> dict[str, float]:
    html = http_get(url)
    unesc = html.replace('\\"', '"')
    # Map id -> displayName from registry
    id_map = dict(re.findall(r'"id":"([^"]+)","displayName":"([^"]+)"', unesc))
    scores: dict[str, float] = {}
    for m in re.finditer(r'"(?:modelId|model_id|id)":"([^"]+)"[^}]{0,220}"(?:elo|rating|score|winRate)":(-?\d+(?:\.\d+)?)', unesc):
        mid, val = m.group(1), float(m.group(2))
        name = id_map.get(mid, mid)
        if name in id_map.values() and name not in scores:
            scores[name] = val
    return scores


def refresh_release_dates(out_dir=OUT_DIR):
    """Fail-soft incremental refresh of data/expanded/_release_dates.json.

    v3.19: every source merges earliest-wins (``_merge_earliest``), because a
    third-party listing can only appear after the real release, never before.
    Source 1: Artificial Analysis HLE page embeds the official releaseDate.
    Source 2: OpenRouter catalog, earliest UTC created date per model.
    Source 3: HuggingFace Hub model repo createdAt across HF_RELEASE_ORGS.
    Existing entries are preserved unless a strictly earlier date is found;
    network errors never destroy the cache.
    """
    rd_path = out_dir / "_release_dates.json"
    merged = {}
    if rd_path.exists():
        try:
            with open(rd_path, encoding="utf-8") as f:
                merged = dict(json.load(f))
        except Exception as e:  # noqa: BLE001 - unreadable cache must stay untouched
            print(f"release dates: existing cache unreadable ({e}), keeping it untouched")
            return
    before = len(merged)

    # Source 1: AA HLE page -> official releaseDate (highest priority).
    try:
        req = urllib.request.Request(
            "https://artificialanalysis.ai/evaluations/humanitys-last-exam",
            headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as resp:
            page = resp.read().decode("utf-8", "replace")
        page = page.replace('\\"', '"')
        pat = re.compile(
            r'"slug":"([^"]+)","name":"([^"]+)","deprecated":(?:true|false),"releaseDate":"(\d{4}-\d{2}-\d{2})"')
        n1 = 0
        for _slug, name, dt in pat.findall(page):
            if _merge_earliest(merged, name, dt):
                n1 += 1
        print(f"release dates: AA HLE official {n1} entries merged")
    except Exception as e:  # noqa: BLE001 - fail soft, keep existing cache
        print(f"release dates: AA HLE fetch failed, keeping existing ({e})")

    # Source 2: OpenRouter catalog -> earliest date per model, earliest-wins merge.
    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/models", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as resp:
            catalog = json.load(resp)

        earliest = {}
        for item in catalog.get("data", []):
            mid = item.get("id") or ""
            if mid.startswith("openrouter/") or mid.endswith("-latest") or ":extended" in mid:
                continue
            short_id = mid.split("/")[-1].split(":")[0]
            created = item.get("created")
            if not short_id or not isinstance(created, (int, float)):
                continue
            dt = datetime.fromtimestamp(created, timezone.utc).strftime("%Y-%m-%d")
            if short_id not in earliest or dt < earliest[short_id]:
                earliest[short_id] = dt
        n2 = 0
        for short_id, dt in sorted(earliest.items()):
            if _merge_earliest(merged, short_id, dt):
                n2 += 1
        print(f"release dates: OpenRouter merged {n2} entries")
    except Exception as e:  # noqa: BLE001 - fail soft, keep existing cache
        print(f"release dates: OpenRouter fetch failed, keeping existing ({e})")

    # Source 3: HuggingFace Hub repo createdAt (single-org failure stays fail-soft).
    n3 = 0
    for org in HF_RELEASE_ORGS:
        try:
            req = urllib.request.Request(
                f"https://huggingface.co/api/models?author={org}&sort=createdAt&direction=-1&limit=25",
                headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=12) as resp:
                items = json.load(resp)
        except Exception as e:  # noqa: BLE001 - one org outage must not abort the rest
            print(f"release dates: HF Hub {org} fetch failed, skipping ({e})")
            continue
        for item in items if isinstance(items, list) else []:
            mid = (item.get("id") or "").split("/")[-1]
            dt = (item.get("createdAt") or "")[:10]
            if _HF_SKIP_RE.search(mid):
                continue
            if _merge_earliest(merged, mid, dt):
                n3 += 1
    print(f"release dates: HF Hub merged {n3} entries")

    with open(rd_path, "w", encoding="utf-8") as f:
        json.dump({k: merged[k] for k in sorted(merged)}, f, indent=2, ensure_ascii=False)
    print(f"release dates: {before} -> {len(merged)} entries -> {rd_path}")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    lb_cache = {}
    try:
        lb_cache = fetch_livebench_all()
        print(f"LiveBench categories loaded: {list(lb_cache.keys())}")
    except Exception as e:
        print(f"LiveBench ERR: {e}")

    def run_one(entry):
        sid, org, pool, is_pub, kind, target, note = entry
        try:
            if kind == "livebench":
                sc = next((v for k, v in lb_cache.items() if k.lower() == target.lower() or target.lower() in k.lower()), {})
            elif kind == "scale":
                sc = fetch_scale_board(target)
            elif kind == "pydantic":
                sc = fetch_pydantic_board(target)
            elif kind == "benchlm":
                sc = fetch_benchlm_board(target)
            elif kind == "matharena":
                sc = fetch_matharena(target)
            elif kind == "lisanbench":
                sc = fetch_lisanbench(target)
            elif kind == "swebench_live":
                sc = fetch_swebench_live(target)
            elif kind == "steel_table":
                sc = fetch_steel_table(target)
            elif kind == "designarena":
                sc = fetch_designarena(target)
            else:
                sc = {}
            return (sid, org, pool, is_pub, note, sc, None)
        except Exception as e:
            return (sid, org, pool, is_pub, note, {}, str(e)[:80])

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(run_one, EXPANDED_REGISTRY))

    manifest = []
    quad_orgs = {
        ("R", False): {"zhizhi", "vals"},
        ("E", False): {"shishan", "zhizhi", "vals"},
        ("R", True): {"cais", "critpt", "aa", "biomystery"},
        ("E", True): {"tbench", "ioi", "swebench", "scicode", "skillsbench", "programbench"},
    }

    print(f"\n{'SOURCE_ID':<24} | {'ORG':<16} | {'QUAD':<6} | {'N':>4} | {'SAMPLE_TOP'}")
    print("-" * 95)
    fresh_ok = 0
    for sid, org, pool, is_pub, note, sc, err in results:
        q = f"{'pub' if is_pub else 'priv'}_{pool}"
        out_path = OUT_DIR / f"{sid}.json"
        if len(sc) >= 5:
            fresh_ok += 1
            with open(out_path, "w") as f:
                json.dump({"id": sid, "org": org, "pool": pool, "public": is_pub, "note": note, "scores": sc}, f, indent=2, ensure_ascii=False)
            quad_orgs[(pool, is_pub)].add(org)
            top = sorted(sc.items(), key=lambda x: -x[1])[:2]
            top_s = ", ".join(f"{k}:{v}" for k, v in top)
            print(f"{sid:<24} | {org:<16} | {q:<6} | {len(sc):>4} | {top_s[:50]}")
            manifest.append({"id": sid, "org": org, "pool": pool, "public": is_pub, "note": note, "count": len(sc)})
            continue
        # Unattended-run tolerance: a transient single-board outage must not drop a
        # source that already has a usable on-disk cache. Never rewrite the cached file.
        cached_n = 0
        if out_path.exists():
            try:
                with open(out_path, encoding="utf-8") as f:
                    old_doc = json.load(f)
                old_scores = old_doc.get("scores") or {}
                cached_n = len(old_scores) if isinstance(old_scores, dict) else 0
            except Exception as e:
                print(f"{sid}: cached file unreadable ({e})")
        if cached_n >= 5:
            quad_orgs[(pool, is_pub)].add(org)
            manifest.append({"id": sid, "org": org, "pool": pool, "public": is_pub, "note": note,
                             "count": cached_n, "status": "KEEP-CACHED"})
            print(f"{sid:<24} | {org:<16} | {q:<6} | {cached_n:>4} | KEEP-CACHED (fresh {len(sc)}; err: {err})")
        else:
            print(f"{sid:<24} | {org:<16} | {q:<6} | {len(sc):>4} | SKIP/ERR: {err}")

    # Circuit breaker: mass upstream failure must abort loudly instead of silently
    # shrinking the board. Cached-only sources do not count as fresh.
    if fresh_ok < int(len(EXPANDED_REGISTRY) * 0.80):
        raise SystemExit(
            f"CIRCUIT BREAKER: only {fresh_ok}/{len(EXPANDED_REGISTRY)} expanded sources fetched fresh "
            f"(< 80%); upstream outage suspected, aborting without rewriting _manifest.json"
        )

    with open(OUT_DIR / "_manifest.json", "w") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print("\n=== INDEPENDENT ORG COUNTS PER QUADRANT (existing + fetched >=5 models) ===")
    for (pool, is_pub), orgs in quad_orgs.items():
        label = f"{'公开' if is_pub else '私有'} {pool}"
        print(f"  {label}: {len(orgs)} 家独立机构 -> {sorted(orgs)}")

    refresh_release_dates(OUT_DIR)


if __name__ == "__main__":
    if "--dates-only" in sys.argv:
        refresh_release_dates(OUT_DIR)
    else:
        main()
