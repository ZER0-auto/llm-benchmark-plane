# -*- coding: utf-8 -*-
"""
Source Reliability Calibration & Shadow-Mode Auditor (LOO-IRLS)
1. 独立在 R 池 / E 池内执行留一法（LOO）拟合反推各来源置信度：
   - LOO-RMSE / LOO-MAE / LOO-Bias（系统高估或压缩）
   - Spearman 秩相关 rho（区分“真噪声”与“高信号但尺度拉伸”）
   - 线性校准后残差（Post-Affine RMSE）与离群率（|res| > 0.35）
   - 综合数据置信度（0-100）
2. 阻尼 IRLS 反哺拟合 + 单源上限 (25%) + 同机构上限（防止 AA / Vals 同源抱团坍缩）
3. Shadow-Mode 零权重评估所有候选/未入池来源，给出是否适合耦合的客观判据
"""
import csv, json, math, statistics, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "out"
sys.path.insert(0, str(BASE / "scripts"))
import pipeline_re as pre

SINGLE_CAP = 0.25
FAMILY_CAP = {
    "R": {"aa": 0.45, "vals": 0.50, "zhizhi": 0.35},
    "E": {"vals": 0.55, "zhizhi": 0.35, "shishan": 0.30, "aa": 0.30},
}

def publisher_of(sid):
    if sid.startswith("aa_"): return "aa"
    if sid in ("logic", "code_v3"): return "zhizhi"
    if sid == "shishan": return "shishan"
    return "vals"

def spearman_rho(xs, ys):
    n = len(xs)
    if n < 4: return None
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

def affine_fit(xs, ys):
    """Fit y ≈ a*x + b (OLS) and return (a, b, post_rmse)."""
    n = len(xs)
    if n < 4: return 1.0, 0.0, None
    mx, my = sum(xs) / n, sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    if vx < 1e-12: return 1.0, 0.0, None
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    a = cov / vx
    b = my - a * mx
    post = math.sqrt(sum((a * x + b - y) ** 2 for x, y in zip(xs, ys)) / n)
    return a, b, post

def cap_weights_with_family(weights, pool, single_cap=SINGLE_CAP):
    fam_caps = FAMILY_CAP.get(pool, {})
    v = {k: max(1e-6, float(val)) for k, val in weights.items()}
    for _ in range(30):
        tot = sum(v.values())
        v = {k: val / tot for k, val in v.items()}
        changed = False
        # 1. Single source cap
        for k in list(v):
            if v[k] > single_cap + 1e-9:
                v[k] = single_cap
                changed = True
        # 2. Family cap
        fams = {}
        for k, val in v.items():
            fams.setdefault(publisher_of(k), []).append(k)
        for fam, members in fams.items():
            fcap = fam_caps.get(fam, 1.0)
            fsum = sum(v[k] for k in members)
            if fsum > fcap + 1e-9:
                scale = fcap / fsum
                for k in members:
                    v[k] *= scale
                changed = True
        # Renormalize uncapped
        tot = sum(v.values())
        if not changed and abs(tot - 1.0) < 1e-9:
            break
        if tot < 1.0 - 1e-9:
            # Distribute slack to sources below both single and family cap
            fsums = {fam: sum(v[k] for k in ms) for fam, ms in fams.items()}
            free = [k for k in v if v[k] < single_cap - 1e-9 and fsums[publisher_of(k)] < fam_caps.get(publisher_of(k), 1.0) - 1e-9]
            f_tot = sum(v[k] for k in free)
            if free and f_tot > 0:
                slack = 1.0 - tot
                for k in free:
                    v[k] += slack * (v[k] / f_tot)
            else:
                v = {k: val / tot for k, val in v.items()}
                break
    tot = sum(v.values())
    return {k: val / tot for k, val in v.items()}

def eval_source_metrics(pool_parts, weights, active_sids):
    """For each source s, compute LOO residuals against weighted robust fit excluding s."""
    pairs = {s: [] for s in active_sids}  # (r_src, y_loo, model_key)
    for mk, items in pool_parts.items():
        if len(items) < 3: continue
        for i, (r_i, s_i) in enumerate(items):
            if s_i not in pairs: continue
            rest = [(weights[s_j], r_j) for j, (r_j, s_j) in enumerate(items) if j != i and s_j in weights]
            if len(rest) < 2: continue
            pred = pre.fit_1d_robust(rest)
            if pred is not None:
                pairs[s_i].append((r_i, pred, mk))
    metrics = {}
    for s in active_sids:
        ps = pairs[s]
        n = len(ps)
        if n == 0:
            metrics[s] = {"n_eval": 0, "loo_rmse": 0.35, "loo_mae": 0.30, "loo_bias": 0.0,
                          "spearman": 0.0, "affine_a": 1.0, "affine_b": 0.0, "post_affine_rmse": 0.35,
                          "outlier_rate": 0.0, "reliability": 0.0}
            continue
        xs = [p[0] for p in ps]
        ys = [p[1] for p in ps]
        res = [x - y for x, y in zip(xs, ys)]
        rmse = math.sqrt(sum(r * r for r in res) / n)
        mae = sum(abs(r) for r in res) / n
        bias = sum(res) / n
        rho = spearman_rho(xs, ys) or 0.0
        a, b, post_rmse = affine_fit(xs, ys)
        out_rate = sum(1 for r in res if abs(r) > 0.35) / n
        # Composite empirical reliability score (0 - 100)
        cov_factor = math.sqrt(n / (n + 6.0))
        rank_factor = max(0.0, rho) ** 2
        prec_factor = 1.0 / (1.0 + rmse / 0.25)
        out_factor = max(0.2, 1.0 - 0.5 * out_rate)
        rel = 100.0 * cov_factor * (0.50 * prec_factor + 0.50 * rank_factor) * out_factor
        metrics[s] = {
            "n_eval": n,
            "loo_rmse": round(rmse, 4),
            "loo_mae": round(mae, 4),
            "loo_bias": round(bias, 4),
            "spearman": round(rho, 4),
            "affine_a": round(a, 3),
            "affine_b": round(b, 3),
            "post_affine_rmse": round(post_rmse, 4) if post_rmse is not None else None,
            "outlier_rate": round(out_rate, 4),
            "reliability": round(rel, 1),
        }
    return metrics

def calibrate_irls(pool_parts, pool_sids, pool_name, damping=0.5):
    by_src = {s: [] for s in pool_sids}
    for mk, items in pool_parts.items():
        for r, s in items:
            by_src[s].append(r)
    active = [s for s in pool_sids if len(by_src[s]) >= 3]
    # Initial weights from prior
    w = cap_weights_with_family({s: pre.SOURCES[s]["w_prior"] for s in active}, pool_name)
    history = []
    for it in range(1, 16):
        m = eval_source_metrics(pool_parts, w, active)
        # Weighted average LOO-RMSE across pool (diagnostic objective)
        pool_rmse = sum(w[s] * m[s]["loo_rmse"] for s in active)
        history.append({"iter": it, "pool_loo_rmse": round(pool_rmse, 4)})
        # Reliability-driven target weight: combines empirical reliability + gentle grade prior
        cand = {}
        for s in active:
            g = pre.GRADE_MAP.get(pre.SOURCES[s]["grade"], 0.70)
            rel = max(5.0, m[s]["reliability"]) / 100.0
            # Blend 80% data-driven reliability with 20% editorial grade prior
            cand[s] = (0.80 * rel + 0.20 * g) / (m[s]["loo_rmse"] + 0.08)
        w_target = cap_weights_with_family(cand, pool_name)
        w_next = {s: damping * w_target[s] + (1.0 - damping) * w[s] for s in active}
        w_next = cap_weights_with_family(w_next, pool_name)
        delta = max(abs(w_next[s] - w[s]) for s in active)
        w = w_next
        if delta < 1e-4:
            break
    final_metrics = eval_source_metrics(pool_parts, w, active)
    return w, final_metrics, history

def build_pool_data():
    """Rebuild normalized ratios for ALL sources (core + candidate) using pipeline_re loaders."""
    logic_ok = pre.usable_versions(pre.load_logic())
    code_ok = pre.usable_versions(pre.load_code_v3())
    shi_rows = pre.load_shishan()
    vals = pre.load_vals()
    vals.update(pre.load_aa())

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
            a = [r["value"] for r in rs if r["key"] == pre.ANCHOR_KEY]
            if a: anchor_of[(s, ver)] = max(a)

    # Load ALL sources from sources.csv (not just CORE) so we can shadow-evaluate candidates!
    all_meta = {}
    for r in csv.DictReader(open(BASE / "sources.csv", encoding="utf-8-sig")):
        all_meta[r["id"]] = r

    vals_ok, vals_chained = {}, {}
    for slug, rows in vals.items():
        if slug not in all_meta: continue
        if all_meta[slug]["status"] == "excluded": continue
        if any(r["key"] == pre.ANCHOR_KEY for r in rows) and len(rows) >= pre.MIN_MODELS_PER_VERSION:
            vals_ok[slug] = rows
        elif any(r["key"] == pre.SECONDARY_KEY for r in rows) and len(rows) >= pre.MIN_MODELS_PER_VERSION:
            vals_chained[slug] = rows
    if any(r["key"] == pre.SECONDARY_KEY for r in shi_rows):
        vals_chained["shishan"] = shi_rows

    for slug, rows in vals_ok.items():
        per_source[slug] = {r["key"]: r for r in rows}
        for ver in {r["version"] for r in rows}:
            a = [r["value"] for r in rows if r["version"] == ver and r["key"] == pre.ANCHOR_KEY]
            if a: anchor_of[(slug, ver)] = a[0]

    # Secondary anchor scale from core primary sources
    sec_r = []
    for s in ("logic", "code_v3", *vals_ok.keys()):
        if s not in pre.CORE_SOURCES: continue
        r = per_source[s].get(pre.SECONDARY_KEY)
        if r and (s, r["version"]) in anchor_of and anchor_of[(s, r["version"])] > 0:
            sec_r.append(r["value"] / anchor_of[(s, r["version"])])
    sec_scale = statistics.median(sec_r)

    for slug, rows in vals_chained.items():
        by_m = {r["key"]: r for r in rows}
        if pre.SECONDARY_KEY not in by_m or by_m[pre.SECONDARY_KEY]["value"] <= 0: continue
        eq_a = by_m[pre.SECONDARY_KEY]["value"] / sec_scale
        if eq_a < 5.0 or eq_a > 99.5: continue
        per_source[slug] = by_m
        for ver in {r["version"] for r in rows}:
            anchor_of[(slug, ver)] = eq_a

    # Zero-point normalization
    zero_of = {}
    for s, by_m in per_source.items():
        for ver in {r["version"] for r in by_m.values()}:
            a = anchor_of.get((s, ver))
            if not a: continue
            zm = [r["value"] for r in by_m.values() if r["version"] == ver and r["key"] == pre.ZERO_KEY]
            if zm and zm[0] / a <= pre.ZERO_OK_MAX:
                zero_of[(s, ver)] = zm[0]
            else:
                zero_of[(s, ver)] = 0.0

    # Compute normalized ratio per (source, model)
    ratios = {}
    for s, by_m in per_source.items():
        rmap = {}
        for mk, r in by_m.items():
            a = anchor_of.get((s, r["version"]))
            if not a or a <= 0: continue
            z = zero_of.get((s, r["version"]), 0.0)
            denom = a - z
            if denom <= 1e-6: continue
            rmap[mk] = (r["value"] - z) / denom
        if rmap:
            ratios[s] = rmap
    return ratios, all_meta

def main():
    ratios, all_meta = build_pool_data()
    pool_R, pool_E = {}, {}
    for s, rmap in ratios.items():
        if s in pre.REASON_SOURCES and s in pre.SOURCES:
            for mk, r in rmap.items():
                pool_R.setdefault(mk, []).append((r, s))
        elif s in pre.EXEC_SOURCES and s in pre.SOURCES:
            for mk, r in rmap.items():
                pool_E.setdefault(mk, []).append((r, s))

    # Baseline (current pipeline_re.py weights)
    w_R_old = pre.calibrate_pool_weights(pool_R, list(pre.REASON_SOURCES))[0]
    w_E_old = pre.calibrate_pool_weights(pool_E, list(pre.EXEC_SOURCES))[0]
    m_R_old = eval_source_metrics(pool_R, w_R_old, list(w_R_old.keys()))
    m_E_old = eval_source_metrics(pool_E, w_E_old, list(w_E_old.keys()))

    # New IRLS + Family-Cap reliability calibration
    w_R_new, m_R_new, h_R = calibrate_irls(pool_R, list(pre.REASON_SOURCES), "R")
    w_E_new, m_E_new, h_E = calibrate_irls(pool_E, list(pre.EXEC_SOURCES), "E")

    print("=== [R 池] 来源置信度评估与 IRLS 权重对比 (单源<=25%, AA族<=45%) ===")
    print(f"{'Source':22s} {'Fam':6s} {'n':>3s} {'LOO-RMSE':>8s} {'Bias':>7s} {'Rho':>6s} {'PostAff':>7s} {'Out%':>5s} {'Rel':>5s} | {'OldW':>6s} -> {'NewW':>6s}")
    for s in sorted(w_R_new, key=lambda x: -m_R_new[x]["reliability"]):
        m = m_R_new[s]
        print(f"{s:22s} {publisher_of(s):6s} {m['n_eval']:3d} {m['loo_rmse']:8.4f} {m['loo_bias']:+7.3f} {m['spearman']:6.3f} {str(m['post_affine_rmse']):>7s} {m['outlier_rate']*100:4.0f}% {m['reliability']:5.1f} | {w_R_old[s]*100:5.1f}% -> {w_R_new[s]*100:5.1f}%")
    old_r_obj = sum(w_R_old[s] * m_R_old[s]["loo_rmse"] for s in w_R_old)
    new_r_obj = sum(w_R_new[s] * m_R_new[s]["loo_rmse"] for s in w_R_new)
    print(f"R 池加权 LOO-RMSE: {old_r_obj:.4f} -> {new_r_obj:.4f} (收敛轮数 {len(h_R)})\n")

    print("=== [E 池] 来源置信度评估与 IRLS 权重对比 (单源<=25%, Vals族<=55%) ===")
    print(f"{'Source':22s} {'Fam':6s} {'n':>3s} {'LOO-RMSE':>8s} {'Bias':>7s} {'Rho':>6s} {'PostAff':>7s} {'Out%':>5s} {'Rel':>5s} | {'OldW':>6s} -> {'NewW':>6s}")
    for s in sorted(w_E_new, key=lambda x: -m_E_new[x]["reliability"]):
        m = m_E_new[s]
        print(f"{s:22s} {publisher_of(s):6s} {m['n_eval']:3d} {m['loo_rmse']:8.4f} {m['loo_bias']:+7.3f} {m['spearman']:6.3f} {str(m['post_affine_rmse']):>7s} {m['outlier_rate']*100:4.0f}% {m['reliability']:5.1f} | {w_E_old[s]*100:5.1f}% -> {w_E_new[s]*100:5.1f}%")
    old_e_obj = sum(w_E_old[s] * m_E_old[s]["loo_rmse"] for s in w_E_old)
    new_e_obj = sum(w_E_new[s] * m_E_new[s]["loo_rmse"] for s in w_E_new)
    print(f"E 池加权 LOO-RMSE: {old_e_obj:.4f} -> {new_e_obj:.4f} (收敛轮数 {len(h_E)})\n")

    # Compute consensus R and E fits under new IRLS weights for Shadow-Mode evaluation
    fit_R = {mk: pre.fit_1d_robust([(w_R_new[s], r) for r, s in items if s in w_R_new]) for mk, items in pool_R.items() if len(items) >= 2}
    fit_E = {mk: pre.fit_1d_robust([(w_E_new[s], r) for r, s in items if s in w_E_new]) for mk, items in pool_E.items() if len(items) >= 2}

    print("=== [SHADOW MODE] 未入池/候选来源零权重置信度体检 ===")
    print(f"{'Candidate':24s} {'Ind':10s} | {'vs R: n/Rho/RMSE/Rel':24s} | {'vs E: n/Rho/RMSE/Rel':24s} | Verdict")
    shadow_out = []
    for s in sorted(ratios):
        if s in pre.CORE_SOURCES: continue
        rmap = ratios[s]
        def shadow_eval(target_fit):
            ps = [(r, target_fit[mk]) for mk, r in rmap.items() if mk in target_fit and target_fit[mk] is not None]
            n = len(ps)
            if n < 5: return None
            xs, ys = [p[0] for p in ps], [p[1] for p in ps]
            res = [x - y for x, y in zip(xs, ys)]
            rmse = math.sqrt(sum(r * r for r in res) / n)
            bias = sum(res) / n
            rho = spearman_rho(xs, ys) or 0.0
            a, b, post = affine_fit(xs, ys)
            out_r = sum(1 for r in res if abs(r) > 0.35) / n
            rel = 100.0 * math.sqrt(n / (n + 6.0)) * (0.50 / (1.0 + rmse / 0.25) + 0.50 * max(0.0, rho) ** 2) * max(0.2, 1.0 - 0.5 * out_r)
            return {"n": n, "rho": round(rho, 3), "rmse": round(rmse, 3), "bias": round(bias, 3), "post_rmse": round(post, 3) if post else None, "rel": round(rel, 1)}
        sr = shadow_eval(fit_R)
        se = shadow_eval(fit_E)
        if not sr and not se: continue
        ind = all_meta.get(s, {}).get("industry", "?")
        def fmt(d):
            return f"{d['n']:2d}/{d['rho']:+.2f}/{d['rmse']:.2f}/{d['rel']:4.1f}" if d else "       (n<5)       "
        # Verdict rule
        best_pool, best_d = (("R", sr) if (sr and (not se or sr["rel"] >= se["rel"])) else ("E", se))
        if s == "aa_omniscience":
            verdict = "AUX-HALLUCINATION (正交幻觉维度)"
        elif best_d["rho"] >= 0.78 and best_d["rmse"] <= 0.28 and ind in ("general", "coding", "math", "science", "office"):
            verdict = f"PASS-{best_pool} (可耦合)"
        elif best_d["rho"] >= 0.75 and best_d["post_rmse"] and best_d["post_rmse"] <= 0.22:
            verdict = f"SCALE-DISTORTED-{best_pool} (秩准但需尺度校准)"
        elif ind in ("legal", "medical", "finance", "gov", "enterprise"):
            verdict = "VERTICAL-SKIP (垂类不入通用池)"
        else:
            verdict = "REJECT (噪声高/区分度弱)"
        print(f"{s:24s} {ind:10s} | {fmt(sr):24s} | {fmt(se):24s} | {verdict}")
        shadow_out.append({"source": s, "industry": ind, "vs_R": sr, "vs_E": se, "verdict": verdict})

    # Save structured reliability scorecard
    report = {
        "R_pool": {"weights_old": {k: round(v, 4) for k, v in w_R_old.items()},
                   "weights_new": {k: round(v, 4) for k, v in w_R_new.items()},
                   "metrics": m_R_new, "pool_loo_rmse_old": round(old_r_obj, 4), "pool_loo_rmse_new": round(new_r_obj, 4)},
        "E_pool": {"weights_old": {k: round(v, 4) for k, v in w_E_old.items()},
                   "weights_new": {k: round(v, 4) for k, v in w_E_new.items()},
                   "metrics": m_E_new, "pool_loo_rmse_old": round(old_e_obj, 4), "pool_loo_rmse_new": round(new_e_obj, 4)},
        "shadow_candidates": shadow_out,
    }
    json.dump(report, open(OUT / "source_reliability.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT / 'source_reliability.json'}")

if __name__ == "__main__":
    main()
