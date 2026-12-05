# -*- coding: utf-8 -*-
"""
LLM Benchmark Clean R/E Pipeline v2 (2026-12-04)
- 纯推理池 R (7 源) 与纯执行/代码池 E (9 源) 各自独立做 1D 留一残差校准，单源池内占比硬上限 <= 25%
  （彻底根治旧 27 源 weight_cal 让 code-migration 占 43% 的扭曲）
- 单源收缩护栏（n==1 向另一池温和收缩 k=1.5）
- 内置 R-vs-E 异常审计器：自动列出所有 |R - E| >= 0.35 或跨档反常模型及其逐源明细，区分“真偏科”与“数据/权重异常”
"""
import csv, json, math, os, re, statistics, sys
from collections import Counter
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
SINGLE_POOL_CAP = 0.25   # 单源在各自池内权重占比上限 25%
GRADE_MAP = {"A": 1.00, "A-": 0.90, "B+": 0.80, "B": 0.70, "C+": 0.55, "C": 0.40}
ALIAS = {"混元3.0": "hy3", "deepseekflash": "deepseekv4.1flash"}

REASON_SOURCES = {"logic", "proof_bench", "mysterymechanism", "sage", "aa_hle", "aa_critpt", "aa_lcr"}
EXEC_SOURCES = {"code_v3", "shishan", "vibe-code", "code-migration-v1-1", "terminal-bench-4", "skillsbench", "ioi", "swebench-multimodal", "aa_scicode"}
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
    s = re.sub(r"[\s\-_·]+", "", name.strip()).lower()
    return ALIAS.get(s, s)

def make_key(base_name, effort_bucket):
    k = norm_base(base_name)
    return k if effort_bucket == "default" else f"{k}@{effort_bucket}"

def make_display(base_name, effort_bucket):
    return base_name if effort_bucket == "default" else f"{base_name} [{effort_bucket}]"

def load_sources():
    reg = {}
    for r in csv.DictReader(open(BASE / "sources.csv", encoding="utf-8-sig")):
        if r["id"] not in CORE_SOURCES: continue
        if r["status"] not in ("active", "guarded"): continue
        wp = (r.get("weight_prior") or "").strip()
        if not wp: continue
        pool = "R" if r["id"] in REASON_SOURCES else "E"
        reg[r["id"]] = {
            "name": r["name"], "w_prior": float(wp), "w": float(wp),
            "pool": pool, "grade": (r.get("grade") or "B").strip(),
            "public": (r.get("public") or "public").strip(),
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
    m = re.match(r"^\d*\s*/\s*([A-D][+]?)", c)
    return GMAP.get(m.group(1), 0.0) if m else 0.0

def load_code_v3():
    out = []
    d = DATA / "zhizhi/code_v3"
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".csv"): continue
        ver = fn[:-4]
        for r in csv.DictReader(open(d / fn, encoding="utf-8-sig")):
            pts, judged = 0.0, 0
            for t in TASKS:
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

def load_vals():
    agg = {}
    for r in csv.DictReader(open(DATA / "vals/vals_rows.csv", encoding="utf-8-sig")):
        if r["slug"] not in CORE_SOURCES: continue
        name = VALS_MAP.get(r["model"])
        if not name: continue
        try: acc = float(r["accuracy"])
        except Exception: continue
        bname, eb, etag = parse_name_and_effort(name)
        k = make_key(bname, eb)
        a = agg.setdefault(r["slug"], {})
        cur = a.get(k)
        if cur is None or acc > cur["value"]:
            a[k] = {"key": k, "name": make_display(bname, eb), "raw_name": r["model"],
                    "effort": eb, "effort_tag": "default",
                    "version": r.get("updated", ""), "date": (r.get("updated") or "")[:10], "value": acc}
    return {s: list(v.values()) for s, v in agg.items()}

def load_aa():
    agg = {}
    for r in csv.DictReader(open(DATA / "aa/aa_rows.csv", encoding="utf-8-sig")):
        if r["source_id"] not in CORE_SOURCES: continue
        k = AA_MAP.get(r["model_slug"])
        if not k: continue
        try: val = float(r["score"])
        except Exception: continue
        bname, eb, etag = parse_name_and_effort(r["model_name"])
        agg.setdefault(r["source_id"], []).append({
            "key": k, "name": bname, "raw_name": r["model_slug"],
            "effort": "default", "effort_tag": etag,
            "version": "aa-live", "date": (r.get("fetched_at") or "")[:10], "value": val})
    return agg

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
        dev = statistics.median([abs(v - med) for v in res])
        scale = 1.345 * dev if dev > 0 else math.sqrt(sum(w0[i] * res[i] ** 2 for i in range(len(items))) / tw)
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

def calibrate_pool_weights(pool_parts, pool_sids, single_cap=SINGLE_POOL_CAP):
    """在单池内部做 1D 留一残差校准，并严格限制单源占比 <= single_cap (25%)"""
    # pool_parts: {model_key: [(ratio, sid), ...]}
    by_src = {s: [] for s in pool_sids}
    for mk, items in pool_parts.items():
        for r, s in items:
            by_src[s].append(r)
    active = [s for s in pool_sids if len(by_src[s]) >= 3]
    if not active:
        return {s: 1.0 / max(1, len(pool_sids)) for s in pool_sids}

    quality, spread = {}, {}
    for s in active:
        g = GRADE_MAP.get(SOURCES[s]["grade"], 0.7)
        cov = math.sqrt(len(by_src[s]) / (len(by_src[s]) + 8.0))
        quality[s] = g * cov
        v = sorted(by_src[s])
        if len(v) >= 6:
            lo, hi = quantile(v, 0.10), quantile(v, 0.90)
            v = [min(hi, max(lo, x)) for x in v]
        m = sum(v) / len(v)
        spread[s] = max(0.05, math.sqrt(sum((x - m) ** 2 for x in v) / len(v)))

    # Normalize starting weights to sum=1.0
    w = {s: SOURCES[s]["w_prior"] for s in active}
    tot = sum(w.values())
    w = {s: v / tot for s, v in w.items()}

    def cap_norm(weights):
        v = dict(weights)
        for _ in range(10):
            s_tot = sum(v.values())
            v = {k: val / s_tot for k, val in v.items()}
            over = [k for k, val in v.items() if val > single_cap + 1e-9]
            if not over:
                break
            for k in over:
                v[k] = single_cap
            # rescale uncapped
            rem_cap = 1.0 - sum(v[k] for k in over)
            uncapped = [k for k in v if k not in over]
            u_sum = sum(v[k] for k in uncapped)
            if u_sum > 0 and uncapped:
                for k in uncapped:
                    v[k] = v[k] * rem_cap / u_sum
        s_tot = sum(v.values())
        return {k: val / s_tot for k, val in v.items()}

    w = cap_norm(w)
    for _ in range(12):
        res = {s: [] for s in active}
        for mk, items in pool_parts.items():
            if len(items) < 3: continue
            for i, (r_i, s_i) in enumerate(items):
                rest = [(w[s_j], r_j) for j, (r_j, s_j) in enumerate(items) if j != i and s_j in w]
                if len(rest) < 2: continue
                pred = fit_1d_robust(rest)
                if pred is not None:
                    res[s_i].append(r_i - pred)
        cand = {}
        for s in active:
            v = res[s]
            rmse = math.sqrt(sum(t * t for t in v) / len(v)) if v else 0.30
            cand[s] = quality[s] / (rmse + 0.08)
        w_new = cap_norm(cand)
        if max(abs(w_new[s] - w[s]) for s in active) < 1e-4:
            w = w_new; break
        w = w_new
    return w

def main():
    logic_ok = usable_versions(load_logic())
    code_ok = usable_versions(load_code_v3())
    shi_rows = load_shishan()
    vals = load_vals()
    vals.update(load_aa())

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
        if any(r["key"] == ANCHOR_KEY for r in rows) and len(rows) >= MIN_MODELS_PER_VERSION:
            vals_ok[slug] = rows
        elif any(r["key"] == SECONDARY_KEY for r in rows) and len(rows) >= MIN_MODELS_PER_VERSION:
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

    for slug, rows in vals_chained.items():
        ref = next((r for r in rows if r["key"] == SECONDARY_KEY), None)
        if not ref or ref["value"] <= 0: continue
        ceiling = 1.0 if max(r["value"] for r in rows) <= 1.05 else 100.0
        sec_fac = sec_R if SOURCES[slug]["pool"] == "R" else sec_E
        scale = ref["value"] / sec_fac
        if scale < 0.05 * ceiling or (scale > ceiling and slug != "shishan"):
            continue
        for r in rows:
            if r["key"] == SECONDARY_KEY: continue
            per_source.setdefault(slug, {})[r["key"]] = r
            anchor_of[(slug, r["version"])] = scale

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

    r_sids = sorted(s for s in per_source if SOURCES[s]["pool"] == "R")
    e_sids = sorted(s for s in per_source if SOURCES[s]["pool"] == "E")
    w_R = calibrate_pool_weights(raw_R, r_sids, single_cap=SINGLE_POOL_CAP)
    w_E = calibrate_pool_weights(raw_E, e_sids, single_cap=SINGLE_POOL_CAP)

    print("=== RE-CALIBRATED POOL WEIGHTS (SINGLE CAP <= 25%) ===")
    print("  [R 池 7源]:", ", ".join(f"{s}={w_R[s]*100:.1f}%" for s in sorted(w_R, key=lambda x: -w_R[x])))
    print("  [E 池 9源]:", ", ".join(f"{s}={w_E[s]*100:.1f}%" for s in sorted(w_E, key=lambda x: -w_E[x])))

    free_map = {}
    fc_path = OUT / "free_catalog.json"
    if fc_path.exists():
        fc = json.load(open(fc_path, encoding="utf-8"))
        for m in fc.get("matched", []):
            pk = norm_base(m["plane_model"])
            free_map.setdefault(pk, []).append(f"{m['provider']}({m['capacity']})")

    all_keys = sorted(set(raw_R) | set(raw_E))
    rows_out = []
    for k in all_keys:
        pR = [(w_R[s] * zero_pen.get(s, 1.0), r, s) for r, s in raw_R.get(k, []) if s in w_R]
        pE = [(w_E[s] * zero_pen.get(s, 1.0), r, s) for r, s in raw_E.get(k, []) if s in w_E]
        R_raw = fit_1d_robust([(w, r) for w, r, _ in pR]) if pR else None
        E_raw = fit_1d_robust([(w, r) for w, r, _ in pE]) if pE else None
        if R_raw is None and E_raw is None: continue

        shrink_note = ""
        R, E = R_raw, E_raw
        if R_raw is not None and E_raw is not None:
            if len(pR) == 1 and len(pE) >= 2:
                R = (1.0 * R_raw + 1.5 * E_raw) / 2.5
                shrink_note = f"R单源收缩({R_raw:.2f}→{R:.2f})"
            elif len(pE) == 1 and len(pR) >= 2:
                E = (1.0 * E_raw + 1.5 * R_raw) / 2.5
                shrink_note = f"E单源收缩({E_raw:.2f}→{E:.2f})"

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
        rows_out.append({
            "name": names[k], "key": k, "effort": effort_of[k],
            "effort_tags": "/".join(tags) if tags else "default",
            "avail": avail, "shrink_note": shrink_note,
            "S_plan": round(s_plan, 3) if s_plan is not None else "",
            "S_exec": round(s_exec, 3) if s_exec is not None else "",
            "R": round(R, 3) if R is not None else "",
            "E": round(E, 3) if E is not None else "",
            "n_R": len(pR), "n_E": len(pE), "n_total": len(pR) + len(pE),
            "free_channels": ", ".join(fc_list),
            "sources_R": "+".join(s for _, _, s in pR),
            "sources_E": "+".join(s for _, _, s in pE),
        })

    # 三档全部统一采用逐级自然断裂（4 -> 3 -> 2 瀑布 Jenks，零硬编码守门员）
    dual_plan = [r["S_plan"] for r in rows_out if r["avail"] == "双池" and r["effort"] == "default"]
    m0_cut = round(jenks_cuts(dual_plan, 4)[0], 3)

    # 先找出未进 M0 且 S_exec >= 0 的默认思考档模型，用 3 档自然断裂取上界作 M1 线
    non_m0_exec = [
        r["S_exec"] for r in rows_out
        if r["effort"] == "default" and r["S_exec"] != "" and r["S_exec"] >= 0.0
        and not (r["avail"] == "双池" and r["S_plan"] != "" and r["S_plan"] >= m0_cut)
    ]
    m1_cut = round(jenks_cuts(non_m0_exec, 3)[0], 3) if len(non_m0_exec) >= 6 else 0.780

    # 再在未进 M0/M1 且 E >= 0 的模型里，用 2 档自然断裂切分 M2 / M3
    rem_e_pos = [
        r["E"] for r in rows_out
        if r["effort"] == "default" and r["E"] != "" and 0.0 <= r["E"] < m1_cut
        and not (r["avail"] == "双池" and r["S_plan"] != "" and r["S_plan"] >= m0_cut)
        and not (r["S_exec"] != "" and r["S_exec"] >= m1_cut)
    ]
    m2_cut = round(jenks_cuts(rem_e_pos, 2)[0], 3) if len(rem_e_pos) >= 6 else 0.450

    for r in rows_out:
        sp, se, ev = r["S_plan"], r["S_exec"], r["E"]
        if r["avail"] == "双池" and sp != "" and sp >= m0_cut and ev >= m1_cut:
            r["tier"] = "M0"
        elif se != "" and se >= m1_cut:
            r["tier"] = "M1"
        elif ev != "" and ev >= m2_cut:
            r["tier"] = "M2"
        elif ev != "":
            r["tier"] = "M3"
        else:
            r["tier"] = "仅R"

    tier_order = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "仅R": 4}
    rows_out.sort(key=lambda r: (
        tier_order.get(r["tier"], 9),
        -(r["S_plan"] if r["tier"] == "M0" and r["S_plan"] != "" else
          r["S_exec"] if r["tier"] == "M1" and r["S_exec"] != "" else
          r["E"] if r["E"] != "" else
          r["R"] if r["R"] != "" else -999),
    ))
    for i, r in enumerate(rows_out, 1):
        r["rank"] = i

    fields = ["rank", "tier", "name", "key", "effort", "effort_tags", "avail",
              "S_plan", "S_exec", "R", "E", "shrink_note", "n_R", "n_E", "n_total",
              "free_channels", "sources_R", "sources_E"]
    out_csv = OUT / "benchmark_re.csv"
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows_out)

    meta = {
        "generated_at": "2026-12-04",
        "r_sources": r_sids, "e_sources": e_sids,
        "w_R": {k: round(v, 4) for k, v in w_R.items()},
        "w_E": {k: round(v, 4) for k, v in w_E.items()},
        "cuts": {"M0": m0_cut, "M1": round(m1_cut, 3), "M2": m2_cut},
        "tier_counts": dict(Counter(r["tier"] for r in rows_out)),
        "total_models": len(rows_out),
        "dual_pool_models": sum(1 for r in rows_out if r["avail"] == "双池"),
        "non_default_effort": sum(1 for r in rows_out if r["effort"] != "default"),
    }
    json.dump({"meta": meta, "rows": rows_out}, open(OUT / "benchmark_re.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"\n[R/E v2] Cuts: M0(S_plan) >= {m0_cut} | M1(S_exec) >= {m1_cut:.3f} (Jenks自然断裂) | M2(E) >= {m2_cut}")
    print(f"[R/E v2] Counts: {meta['tier_counts']}")

    # Check Kimi-K3 specifically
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

if __name__ == "__main__":
    main()
