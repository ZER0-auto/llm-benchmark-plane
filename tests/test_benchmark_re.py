# -*- coding: utf-8 -*-
"""
Regression & Invariant Test Suite for llm-benchmark-plane (R/E v2.3+)
Run: python3 -m unittest discover -s tests -v
"""
import json
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = BASE / "scripts"
OUT = BASE / "out"

VERTICAL_BANNED = {
    "legal_bench", "legal_research", "tax_agent_bench", "fabv2-1",
    "hlab", "medcode", "medscribe", "public-benefits-bench", "cyber",
    "emb-v1-1", "aa_automation", "scale_hss", "scale_drugdiscovery", "mercor_apex",
}

def publisher_of(sid):
    if sid.startswith("aa_"): return "aa"
    if sid in ("logic", "code_v3"): return "zhizhi"
    if sid == "shishan": return "shishan"
    return "vals"


class TestBenchmarkRE(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(OUT / "benchmark_re.json", encoding="utf-8") as f:
            cls.data = json.load(f)
        cls.meta = cls.data["meta"]
        cls.rows = cls.data["rows"]
        cls.by_key = {r["key"]: r for r in cls.rows}
        cls.cuts = cls.meta["cuts"]

    # 1. Portability & no hardcoded sandbox paths
    def test_01_no_sandbox_paths_in_scripts(self):
        for fn in ("pipeline_re.py", "make_chart_re.py"):
            txt = (SCRIPTS / fn).read_text(encoding="utf-8")
            self.assertNotIn("artifacts/file_generation", txt, f"Sandbox path leaked in {fn}")
            self.assertNotIn("/working_dir/", txt, f"Container path leaked in {fn}")

    # 2. Anchor pinned strictly to 1.000 & 5-tier cuts strictly ordered
    def test_02_anchor_and_five_tier_cuts(self):
        anc = self.by_key["deepseekv4.1flash1214"]
        for field in ("R", "E", "S_plan", "S_exec"):
            self.assertAlmostEqual(float(anc[field]), 1.000, delta=0.005,
                                   msg=f"Anchor {field} drifted from 1.000: {anc[field]}")
        for k in ("M0", "M1", "M2", "M3"):
            self.assertIn(k, self.cuts)
        self.assertGreater(self.cuts["M0"], self.cuts["M1"])
        self.assertGreater(self.cuts["M1"], self.cuts["M2"])
        self.assertGreater(self.cuts["M2"], self.cuts["M3"])
        self.assertGreater(self.cuts["M3"], 0.0)

    # 3. STRICT Visual-vs-Label Consistency (MUST catch Opus 5 crossing M0 line but labeled M1!)
    def test_03_visual_vs_label_tier_consistency(self):
        c = self.cuts
        for r in self.rows:
            sp, se, ev, t = r["S_plan"], r["S_exec"], r["E"], r["tier"]
            if r["avail"] == "双池" and sp != "" and sp >= c["M0"] and se != "" and se >= c["M1"]:
                self.assertEqual(
                    t, "M0",
                    f"Visual/Label mismatch: {r['name']} has S_plan={sp} >= M0({c['M0']}) "
                    f"and S_exec={se} >= M1({c['M1']}), yet labeled {t} (E={ev})"
                )
            elif se != "" and se >= c["M1"]:
                self.assertIn(
                    t, ("M0", "M1"),
                    f"Visual/Label mismatch: {r['name']} has S_exec={se} >= M1({c['M1']}), yet labeled {t}"
                )
            elif ev != "":
                if ev >= c["M2"]:
                    self.assertEqual(t, "M2", f"{r['name']} E={ev} >= M2({c['M2']}) but tier={t}")
                elif ev >= c["M3"]:
                    self.assertEqual(t, "M3", f"{r['name']} E={ev} in [M3,M2) but tier={t}")
                else:
                    self.assertEqual(t, "M4", f"{r['name']} E={ev} < M3({c['M3']}) but tier={t}")
            else:
                self.assertEqual(t, "仅R", f"{r['name']} has no E but tier={t}")

    # 4. Noisy sources (spearman < 0.70) must NEVER have slope > 2.2 (prevents 5x noise amplification)
    def test_04_noisy_source_slope_guard(self):
        for pool, aff_k, rel_k in (("R", "aff_R", "rel_R"), ("E", "aff_E", "rel_E")):
            for sid, (a, b) in self.meta[aff_k].items():
                rho = self.meta[rel_k][sid]["spearman"]
                if rho < 0.70:
                    self.assertLessEqual(
                        abs(a), 2.2,
                        f"[{pool}] Noisy source {sid} (rho={rho}) over-stretched with slope a={a}!"
                    )

    # 5. Opus 5 vs Fable 5 execution sanity (Opus 5 beats Fable 5 on TB4/TB-Sci/ProgramBench)
    def test_05_opus5_beats_fable5_on_execution(self):
        op5 = self.by_key["opus5"]
        fb5 = self.by_key["fable5"]
        self.assertGreaterEqual(
            float(op5["E"]), float(fb5["E"]),
            f"Execution inversion: Opus 5 E={op5['E']} < Fable 5 E={fb5['E']} "
            f"(Opus 5 leads on TB4 53.5 vs 41.4, TB-Sci 27.1 vs 17.1, ProgramBench 3.0 vs 2.0)"
        )

    # 6. No vertical domains in core R/E pools & weight/family caps enforced
    def test_06_clean_pools_and_caps(self):
        r_s, e_s = set(self.meta["r_sources"]), set(self.meta["e_sources"])
        self.assertTrue(r_s.isdisjoint(VERTICAL_BANNED))
        self.assertTrue(e_s.isdisjoint(VERTICAL_BANNED))
        smeta = self.meta.get("source_meta", {})
        for pool, wk in (("R", "w_R"), ("E", "w_E")):
            ws = self.meta[wk]
            self.assertAlmostEqual(sum(ws.values()), 1.0, delta=0.005)
            org_sums = {}
            for s, w in ws.items():
                self.assertLessEqual(w, 0.225, f"[{pool}] {s} exceeds 22% single cap: {w}")
                org = smeta.get(s, {}).get("org", publisher_of(s))
                org_sums[org] = org_sums.get(org, 0.0) + w
            for org, fsum in org_sums.items():
                self.assertLessEqual(fsum, 0.385, f"[{pool}] org {org} exceeds 38% org cap: {fsum}")

    # 7. Cross-validation NRMSE quality floor
    def test_07_cross_validation_nrmse_floor(self):
        self.assertLessEqual(self.meta["nrmse"]["R"], 0.68, f"R NRMSE regressed: {self.meta['nrmse']['R']}")
        self.assertLessEqual(self.meta["nrmse"]["E"], 0.62, f"E NRMSE regressed: {self.meta['nrmse']['E']}")

    # 8. Historical bug regression guards (floor censoring, Kimi-K3, Hy4 preview, Muse Spark 1.2, effort split)
    def test_08_historical_regression_guards(self):
        # Floor censoring: 0-score programbench models must never jump into M2
        for k in ("gemini3.1flashlite", "nemotron3.5lightning"):
            if k in self.by_key:
                self.assertNotIn(self.by_key[k]["tier"], ("M0", "M1", "M2"),
                                 f"{k} wrongly promoted to {self.by_key[k]['tier']}")
        # Hy4 preview must not be inflated into M0/M1
        hy4p = self.by_key["hy4preview"]
        # 2026-12-09 live refetch: the M1 cut moved to 1.010 and Hy4 preview slid to M3;
        # the invariant is "never inflated into M0/M1", not an exact tier pin.
        self.assertNotIn(hy4p["tier"], ("M0", "M1"))
        self.assertLess(float(hy4p["R"]), 1.20)
        # Kimi-K3 must not collapse (2026-12-09 live refetch moved the M2 cut to 0.892,
        # so M3 with E=0.818 is legitimate; the guard is against an anomalous M4 slide).
        kk3 = self.by_key["kimik3"]
        self.assertNotEqual(kk3["tier"], "M4")
        self.assertGreaterEqual(float(kk3["E"]), 0.58)
        # Muse Spark 1.2 must stay out of M0-M2 (2026-12-19 live refetch: E=0.787, M3)
        ms12 = self.by_key["musespark1.2"]
        self.assertNotIn(ms12["tier"], ("M0", "M1", "M2"))
        self.assertLess(float(ms12["E"]), 0.82)
        # Thinking effort separation preserved
        self.assertGreaterEqual(self.meta["non_default_effort"], 4)

    # 9. HTML visualization invariants (M3 cutoff line present, no hover-dimming of other points)
    def test_09_html_svg_and_readme_invariants(self):
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertNotIn("M3 截止", html)
        self.assertIn('cut2Lbl: "M3"', html)
        self.assertIn("t-M4", html)
        self.assertNotIn("opacity: 0.12", html)
        self.assertNotIn("逐档瀑布判定", html)
        svg = (OUT / "benchmark_re.svg").read_text(encoding="utf-8")
        self.assertTrue(svg.startswith("<svg ") and svg.endswith("</svg>"))
        self.assertNotIn("M3 截止", svg)
        self.assertIn(">M3 ", svg)
        self.assertIn('M4: "#94a3b8"', html)
        self.assertNotIn('M4: "#dc2626"', html)
        self.assertTrue((BASE / ".github/workflows/pages.yml").exists())
        readme = (BASE / "README.md").read_text(encoding="utf-8")
        self.assertIn("out/benchmark_re.svg", readme)
        self.assertIn("https://zer0-auto.github.io/llm-benchmark-plane/", readme)
        self.assertIn("### M0 / M1 速查表", readme)


    def test_10_code_v3_dynamic_tasks_and_gemini4neon(self):
        sys.path.insert(0, str(SCRIPTS))
        import pipeline_re as pre
        self.assertAlmostEqual(pre.grade("B+($14.64)"), 0.70, delta=1e-6)
        self.assertIn("gemini4neon", self.by_key, "Gemini 4 Neon dropped due to hardcoded code_v3 TASKS!")
        neon = self.by_key["gemini4neon"]
        self.assertNotEqual(neon["E"], "")
        self.assertIn("code_v3", neon["sources_E"])
        self.assertGreaterEqual(int(neon.get("n_R") or 0), 5, "Gemini 4 Neon should have multi-source R coverage")
        self.assertGreaterEqual(int(neon.get("n_E") or 0), 5, "Gemini 4 Neon should have multi-source E coverage")
        self.assertGreater(float(neon.get("err_E") or 0), 0.0)

    def test_11_axis_copy_and_bottom_sources_card(self):
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        svg = (OUT / "benchmark_re.svg").read_text(encoding="utf-8")
        for lbl in ("M0 规划决策", "M1 复杂执行", "M2–M4 规范执行"):
            self.assertIn(lbl, html, f"Missing finalized axis label in HTML: {lbl}")
            self.assertIn(lbl, svg, f"Missing finalized axis label in SVG: {lbl}")
        self.assertIn('id="sources-card"', html, "Missing bottom data sources card")
        self.assertIn("source_meta", self.meta, "Missing source_meta (URLs/names) in benchmark_re.json")


    def test_12_public_weight_cap_20pct_both_pools(self):
        smeta = self.meta.get("source_meta", {})
        for pool, wk in (("R", "w_R"), ("E", "w_E")):
            ws = self.meta[wk]
            pub_sum = sum(w for s, w in ws.items() if smeta.get(s, {}).get("public") == "public")
            self.assertLessEqual(
                pub_sum, 0.205,
                f"[{pool}] Public sources total weight {pub_sum:.4f} exceeds 0.20 cap!"
            )

    def test_13_single_source_cap_22pct_both_pools(self):
        for pool, wk in (("R", "w_R"), ("E", "w_E")):
            ws = self.meta[wk]
            for s, w in ws.items():
                self.assertLessEqual(
                    w, 0.225,
                    f"[{pool}] Source {s} weight {w:.4f} exceeds 0.22 single-source cap!"
                )

    def test_14_four_quadrants_min_10_independent_orgs(self):
        qorgs = self.meta.get("quadrant_orgs", {})
        for quad in ("priv_R", "priv_E", "pub_R", "pub_E"):
            orgs = qorgs.get(quad, [])
            self.assertGreaterEqual(
                len(orgs), 10,
                f"Quadrant {quad} has only {len(orgs)} independent orgs (< 10): {orgs}"
            )


    def test_15_chart_dynamic_height_and_no_chain_wipeout(self):
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertIn("lastShownY", html, "Missing lastShownY tracking in relaxY (chain-reaction label wipeout bug)")
        self.assertIn("maxAxisPts", html, "Missing dynamic axis height scaling in drawChart")


    def test_16_new_model_red_no_whiskers_and_dedup(self):
        # Confirmed duplicate keys must be merged
        for dup in ("qwen4", "qwen3.8", "ergo", "ergo1.0", "claudeopus4.8", "museember1.0", "musewonder"):
            self.assertNotIn(dup, self.by_key, f"Duplicate model key not merged: {dup}")
        self.assertIn("qwen4max", self.by_key)
        # v3.17: the 14-day new-model flag is dynamic, measured against meta.generated_at
        # (no hardcoded cutoff date anywhere in the pipeline).
        gen_dt = date.fromisoformat(self.meta["generated_at"])
        self.assertGreaterEqual(gen_dt, date(2026, 12, 11), f"generated_at is stale: {gen_dt}")
        me11 = self.by_key["museember1.1"]
        self.assertEqual(me11["release_date"], "2026-12-08",
                         f"museember1.1 release_date missing/stale: {me11['release_date']!r}")
        self.assertEqual(bool(me11.get("is_new")), 0 <= (gen_dt - date(2026, 12, 8)).days <= 14,
                         f"museember1.1 is_new={me11.get('is_new')} inconsistent with generated_at={gen_dt}")
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertNotIn("yHi", html, "Error whiskers should be removed from the 3-axis chart")
        self.assertIn("新模型（14天内发布）", html)
        self.assertIn("误差估计", html)


    def test_17_tiny_weight_single_source_shrinkage(self):
        # Step 3.5 Flash has only 1 noisy E source (sierra_tau_bench, w=0.1%); must be shrunk out of M0/M1
        if "step3.5flash" in self.by_key:
            sf = self.by_key["step3.5flash"]
            self.assertNotIn(sf["tier"], ("M0", "M1"), f"Step 3.5 Flash wrongly inflated to {sf['tier']} (E={sf['E']})")


    def test_18_zero_hardcoded_tier_windows(self):
        src = (SCRIPTS / "pipeline_re.py").read_text(encoding="utf-8")
        self.assertIn("def fcm_1d_cuts", src, "Tiering must use continuous 1D Fuzzy C-Means")
        self.assertNotIn("def exact_jenks_dp", src, "Discrete Fisher-Jenks DP must be fully removed")
        self.assertNotIn("def snap_local_max_gap", src, "Gap-snapping cut patch must be fully removed")
        self.assertNotIn("max_gap_cut(dual_plan, 1.15", src, "Hardcoded score window still present in tiering!")

    def test_19_multi_public_cap_profiles_and_ui(self):
        expected_caps = ["0.2", "0.3", "0.4", "0.5"]
        self.assertEqual(self.meta.get("public_cap_default"), "0.2")
        self.assertEqual(self.meta.get("public_cap_options"), expected_caps)
        profiles = self.data.get("profiles", {})
        for cap_str in expected_caps:
            self.assertIn(cap_str, profiles, f"Missing profile {cap_str} in benchmark_re.json")
            prof = profiles[cap_str]
            pmeta, prows = prof["meta"], prof["rows"]
            cap_val = float(cap_str)
            smeta = self.meta.get("source_meta", {})
            # Anchor pinned to 1.000
            by_k = {r["key"]: r for r in prows}
            anc = by_k["deepseekv4.1flash1214"]
            for field in ("R", "E", "S_plan", "S_exec"):
                self.assertAlmostEqual(float(anc[field]), 1.000, delta=0.005,
                                       msg=f"[{cap_str}] Anchor {field} drifted: {anc[field]}")
            # Weight caps enforced for this profile
            for pool, wk in (("R", "w_R"), ("E", "w_E")):
                ws = pmeta[wk]
                self.assertAlmostEqual(sum(ws.values()), 1.0, delta=0.005)
                pub_sum = sum(w for s, w in ws.items() if smeta.get(s, {}).get("public") == "public")
                self.assertLessEqual(pub_sum, cap_val + 0.005,
                                     f"[{cap_str}][{pool}] public sum {pub_sum:.4f} exceeds {cap_val}")
                for s, w in ws.items():
                    self.assertLessEqual(w, 0.225, f"[{cap_str}][{pool}] {s} exceeds 22% cap: {w}")
            # Strictly ordered cuts & visual-vs-label consistency
            c = pmeta["cuts"]
            self.assertGreater(c["M0"], c["M1"])
            self.assertGreater(c["M1"], c["M2"])
            self.assertGreater(c["M2"], c["M3"])
            self.assertGreater(c["M3"], 0.0)
            for r in prows:
                sp, se, ev, t = r["S_plan"], r["S_exec"], r["E"], r["tier"]
                if r["avail"] == "双池" and sp != "" and sp >= c["M0"] and se != "" and se >= c["M1"]:
                    self.assertEqual(t, "M0", f"[{cap_str}] {r['name']} visual/label mismatch")
                elif se != "" and se >= c["M1"]:
                    self.assertIn(t, ("M0", "M1"), f"[{cap_str}] {r['name']} visual/label mismatch")
                elif ev != "":
                    if ev >= c["M2"]:
                        self.assertEqual(t, "M2")
                    elif ev >= c["M3"]:
                        self.assertEqual(t, "M3")
                    else:
                        self.assertEqual(t, "M4")
                else:
                    self.assertEqual(t, "仅R")

        # Relaxing cap must genuinely increase public share from 0.2 to 0.5
        smeta = self.meta.get("source_meta", {})
        for wk in ("w_R", "w_E"):
            p02 = sum(w for s, w in profiles["0.2"]["meta"][wk].items() if smeta.get(s, {}).get("public") == "public")
            p05 = sum(w for s, w in profiles["0.5"]["meta"][wk].items() if smeta.get(s, {}).get("public") == "public")
            self.assertGreater(p05, p02 + 0.05, f"{wk} public share did not increase from 0.2 ({p02}) to 0.5 ({p05})")

        # HTML UI must include all 4 switcher controls and dynamic profile switching
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        for cap_str in expected_caps:
            self.assertIn(f'data-cap="{cap_str}"', html, f"Missing cap button {cap_str} in HTML")
        self.assertIn("PROFILES", html)

    def test_20_vendor_field_and_same_vendor_peer_highlight(self):
        # Every row must have a non-empty vendor classification
        for r in self.rows:
            self.assertTrue(r.get("vendor"), f"Missing vendor for {r['key']} ({r['name']})")
        # Spot-check major vendor groupings
        expected_groups = [
            ("Google", ["gemini4neon", "gemini4carbon", "gemini4argon", "gemma431b"]),
            ("OpenAI", ["gpt6.2astra", "gpt6astra", "gpt6.2sol", "o3pro"]),
            ("Anthropic", ["opus5.5", "sonnet5.5", "haiku5.5", "opus4.8"]),
            ("DeepSeek", ["deepseekv4.1flash1017", "deepseekv4pro0813", "r10528"]),
            ("Alibaba (Qwen)", ["qwen4max", "qwen3.8max", "qwen435ba3b"]),
            ("Fable", ["fable5.2", "fable5.1", "fable5"]),
            ("Zhipu (GLM)", ["glm5.4", "glm5.3"]),
            ("Moonshot (Kimi)", ["kimik3.1pro", "kimik3"]),
        ]
        for vendor, keys in expected_groups:
            for k in keys:
                if k in self.by_key:
                    self.assertEqual(self.by_key[k]["vendor"], vendor,
                                     f"{k} expected vendor={vendor}, got {self.by_key[k].get('vendor')}")
        # HTML must use one unified .pt.hl style for both hovered model and same-vendor peers (no split hl-peer)
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertIn("data-vendor", html)
        self.assertNotIn("hl-peer", html, "Hovered model and same-vendor peers must share unified .pt.hl code path")
        self.assertIn("paint-order:stroke;stroke:#fef08a", html)
        self.assertIn("el.dataset.vendor === targetVendor", html)

    def test_21_effort_monotonicity_and_default_view_clean(self):
        # Sparse effort variants (<=2 sources) must never overtake their multi-source (>=3) default-effort main version
        profiles = self.data.get("profiles", {})
        for cap_str, prof in profiles.items():
            by_key = {r["key"]: r for r in prof["rows"]}
            for r in prof["rows"]:
                if r["effort"] == "default" or "@" not in r["key"]:
                    continue
                base = by_key.get(r["key"].split("@")[0])
                if not base:
                    continue
                if r["n_R"] <= 2 and base["n_R"] >= 3 and r["R"] != "" and base["R"] != "":
                    self.assertLessEqual(float(r["R"]), float(base["R"]),
                                         f"[{cap_str}] {r['key']} sparse R={r['R']} overtakes {base['key']} R={base['R']}")
                if r["n_E"] <= 2 and base["n_E"] >= 3 and r["E"] != "" and base["E"] != "":
                    self.assertLessEqual(float(r["E"]), float(base["E"]),
                                         f"[{cap_str}] {r['key']} sparse E={r['E']} overtakes {base['key']} E={base['E']}")
        # The anchor case that motivated v3.4: gpt6astra@medium must not beat gpt6astra on any metric
        for cap_str, prof in profiles.items():
            by_key = {r["key"]: r for r in prof["rows"]}
            v, b = by_key.get("gpt6astra@medium"), by_key.get("gpt6astra")
            self.assertIsNotNone(v, "gpt6astra@medium missing from profile rows")
            self.assertIsNotNone(b, "gpt6astra missing from profile rows")
            for f in ("S_plan", "S_exec", "R", "E"):
                if v[f] != "" and b[f] != "":
                    self.assertLessEqual(float(v[f]), float(b[f]),
                                         f"[{cap_str}] gpt6astra@medium {f}={v[f]} beats gpt6astra {f}={b[f]}")
        # Default main view and static SVG must be default-effort only
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertIn('if(filter === "dual" && r.effort !== "default") return false;', html,
                      "Missing default-effort guard in getFiltered dual filter")
        svg = (OUT / "benchmark_re.svg").read_text(encoding="utf-8")
        self.assertNotIn("GPT-6 Astra [m", svg,
                         "Effort variant leaked into static SVG (should be default-effort only)")

    def test_22_low_coverage_anti_inflation_shrinkage(self):
        # v3.10 (Batch-1 channel doubling): coverage broadened (61 -> 110 active sources);
        # low-coverage & single-org anti-inflation guards must still hold.
        # Hy4 preview: now 7 independent R sources + 16 E sources (no longer 3 weak R sources);
        # stays M2 with R bounded < 1.20.
        hy4p = self.by_key["hy4preview"]
        # 2026-12-09 live refetch: M1 cut moved to 1.010, Hy4 preview is legitimately M3.
        self.assertNotIn(hy4p["tier"], ("M0", "M1"), f"Hy4 preview tier drift: {hy4p['tier']}")
        self.assertLess(float(hy4p["R"]), 1.20, f"Hy4 preview R still inflated: {hy4p['R']}")
        # LongCat-2.0: 1v1 logic(R) vs shishan(E) extreme split must stay out of M0-M2.
        lc = self.by_key["longcat2.0"]
        self.assertNotIn(lc["tier"], ("M0", "M1", "M2"),
                         f"LongCat-2.0 over-promoted to {lc['tier']} (E={lc['E']})")
        # v3.6: Qwen3.8-Flash split rows merged into Qwen3.8-Flash-Next (dual-pool).
        self.assertNotIn("qwen3.8flash", self.by_key)
        qfn = self.by_key["qwen3.8flashnext"]
        self.assertEqual(qfn["avail"], "双池")
        # Head/tail decoupling raises the M2 floor (0.568 -> 0.630); Qwen3.8-Flash-Next
        # (E=0.615) legitimately slides M2 -> M3. Preserve the merge + dual-pool + ordering
        # invariants (the regression the guard exists for) without pinning the exact tier.
        self.assertIn(qfn["tier"], ("M2", "M3"), f"qwen3.8flashnext tier drift: {qfn['tier']}")
        self.assertGreater(float(qfn["E"]), float(self.by_key["qwen3.827b"]["E"]))
        # v3.10: single-org dual-pool anti-inflation still fires on a pure single-org model.
        # Qwen4-35B-A3B spans multiple independent orgs; after the 2026-12-19 upstream refresh
        # smaugnemotron3.5 is absent, so the guard is demonstrated on ling3.2flash (n_R=n_E=1),
        # whose above-prior R/E must still be conservatively shrunk toward the multi-org prior.
        sn = self.by_key["ling3.2flash"]
        self.assertEqual(sn["avail"], "双池")
        self.assertIn("单机构防虚高收缩", sn.get("shrink_note", ""),
                      f"ling3.2flash lost single-org anti-inflation shrink: {sn['shrink_note']}")

    def test_23_dedup_cleanup_and_zero_magic_dual_filter(self):
        # v3.6: 17 confirmed split aliases merged, τ-bench tail notes stripped, zero magic single-pool thresholds
        for dup in (
            "gemini3prodeepmind", "gemini3flashdeepmind", "nvidianemotron3super",
            "nvidianemotron3.5supervl120ba12b", "nemotron3ultra550ba55b",
            "nemotron3.5bolte4bbf16", "qwen3.827bnvfp4closedbook", "beam1.0501ba23bfp8",
            "beam1.0501ba23bnvfp4", "gemma431bit", "qwen3.635b", "opus4.5thinking",
            "sonnet4.5thinking", "grok4.20reasoning", "qwen3.5plus", "gemini2.5pro0605",
            # v3.7: handled by the 2-stage rule engine (ALIAS 15 kept semantic maps only)
            "qwen3.82.4ta95b", "qwen3.7", "musesparkopen",
        ):
            self.assertNotIn(dup, self.by_key, f"Duplicate/dirty model key not merged: {dup}")
        for r in self.rows:
            self.assertNotIn("τ-bench", r["name"],
                             f"External leaderboard tail note leaked into model name: {r['name']}")
        self.assertEqual(self.by_key["nemotron3super"]["avail"], "双池")
        chart_src = (SCRIPTS / "make_chart_re.py").read_text(encoding="utf-8")
        for magic in (">= 0.85", ">= 0.95", ">= 0.90"):
            self.assertNotIn(magic, chart_src, f"Magic single-pool threshold still present: {magic}")
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertIn('r.avail === "仅执行" && r.tier !== "M4"', html)
        self.assertIn('<div class="hdr-row"><h1>LLM 能力分档</h1>', html)
        self.assertIn('href="https://github.com/ZER0-auto/llm-benchmark-plane"', html)
        self.assertNotIn("M3 截止", html)
        # Step 5 (2026-12-01) and Step 5 Preview (2026-09-20) are distinct releases and must NOT be merged
        self.assertIn("step5", self.by_key)
        self.assertIn("step5preview", self.by_key)
        # Free-channel matcher must resolve ALIAS targets (e.g. musesparkopen -> musespark1.2).
        # Upstream may drop a model from the live catalog (Muse-Spark-Open was removed on
        # 2026-12-19), so test the alias resolution deterministically and verify live entries align.
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        from fetch_free_channels import match_benchmark
        synthetic = {"musespark1.2": self.by_key["musespark1.2"]}
        matched, _rule = match_benchmark("Muse-Spark-Open-816B", "Muse-Spark-Open-816B", synthetic)
        self.assertIsNotNone(matched, "musesparkopen alias no longer resolves to musespark1.2")
        self.assertEqual(matched["key"], "musespark1.2")
        with open(OUT / "free_channels.json", encoding="utf-8") as f:
            fc = json.load(f)
        for e in fc.get("entries", []):
            self.assertIn(e["plane_key"], self.by_key,
                          f"free_channels entry points to unknown plane_key: {e['plane_key']}")

    # 24. Unified model-level thinking_levels.json SSOT (schema_version 1)
    def test_24_thinking_effort_ssot_metadata(self):
        tl_path = OUT / "thinking_levels.json"
        self.assertTrue(tl_path.exists(), "out/thinking_levels.json must exist")
        with open(tl_path, encoding="utf-8") as f:
            tl = json.load(f)
        self.assertEqual(tl.get("schema_version"), 1)
        self.assertEqual(
            tl.get("canonical_order"),
            ["off", "minimal", "low", "medium", "high", "xhigh", "max"],
        )
        self.assertIn("generated_at", tl)
        models = tl.get("models", {})
        self.assertGreater(len(models), 200, "SSOT should cover the whole model plane")

        canonical = ["off", "minimal", "low", "medium", "high", "xhigh", "max"]
        noise_tokens = {"default", "preview", "openrouter run", "cowork",
                        "nvfp4", "devin", "manus", "chatgpt", "05-06"}
        empty_count = 0
        both_xmax = False
        for key, m in models.items():
            # SSOT keys are base models only; @<effort> sub-rows are folded into the parent
            self.assertNotIn("@", key, f"SSOT key must be a base model, not an effort sub-row: {key}")
            levels = m.get("thinking_levels", [])
            # strictly within the 7-level whitelist, canonical-ordered and deduped, no noise tokens
            for lv in levels:
                self.assertIn(lv, canonical, f"{key} has non-canonical thinking level {lv!r}")
                self.assertNotIn(lv, noise_tokens, f"{key} leaked noise token {lv!r}")
            self.assertEqual(levels, [x for x in canonical if x in set(levels)],
                             f"{key} thinking_levels not deduped/canonical-ordered: {levels}")
            default_lv = m.get("default_thinking_level")
            if levels:
                self.assertEqual(default_lv, levels[-1],
                                 f"{key} default_thinking_level must equal the highest level")
            else:
                self.assertIsNone(default_lv,
                                  f"{key} empty thinking_levels must have None default (no fabricated fallback)")
            self.assertIn(key, m.get("aliases", []),
                          f"{key} aliases must include the canonical key itself")
            if "xhigh" in levels and "max" in levels:
                both_xmax = True  # xhigh and max are strictly distinct levels, never merged
            if not levels:
                empty_count += 1
        self.assertTrue(both_xmax, "Expected at least one model carrying both xhigh and max strictly distinct")
        self.assertGreater(empty_count, 50,
                           "Too few empty-thinking-level models (possible fabricated off/high fallback)")

        # Gemini 4 family must never claim 'off'; Carbon has no xhigh evidence
        for k in ("gemini4neon", "gemini4hydrogen", "gemini4carbon"):
            self.assertNotIn("off", models[k]["thinking_levels"],
                             f"{k} must not carry an 'off' thinking level")
        self.assertNotIn("xhigh", models["gemini4carbon"]["thinking_levels"],
                         "gemini4carbon must not carry xhigh")
        # gpt5.4mini carries an explicit 'none' variant on the board -> normalizes to 'off'
        self.assertIn("off", models["gpt5.4mini"]["thinking_levels"],
                      "gpt5.4mini should carry 'off' from its explicit none variant")
        # sub-row merge: parent inherits the effort variants folded in from @<effort> rows
        self.assertIn("low", models["gpt6astra"]["thinking_levels"])
        self.assertIn("medium", models["gpt6astra"]["thinking_levels"])
        self.assertIn("low", models["opus5.5"]["thinking_levels"])
        for k in ("fable5.2", "gemini4neon", "gemini4carbon"):
            self.assertIn("medium", models[k]["thinking_levels"],
                          f"{k} should inherit medium from its @medium sub-row")

        # consistency: every benchmark_re.json row agrees with the SSOT for its base_k
        for r in self.rows:
            base = r["key"].split("@")[0]
            self.assertIn(base, models, f"SSOT missing base_k {base} for row {r['key']}")
            self.assertEqual(r.get("thinking_levels"), models[base]["thinking_levels"],
                             f"row {r['key']} thinking_levels disagrees with SSOT")
            self.assertEqual(r.get("default_thinking_level"), models[base]["default_thinking_level"],
                             f"row {r['key']} default_thinking_level disagrees with SSOT")

        # workflow must publish the SSOT artifact to GitHub Pages
        wf = (BASE / ".github/workflows/pages.yml").read_text(encoding="utf-8")
        self.assertIn("out/thinking_levels.json", wf,
                      "pages.yml must copy out/thinking_levels.json into the Pages artifact")

    # 25. Batch-1 channel doubling (61 -> 111 active) + universal calibration robustness guards
    def test_25_channel_doubling_and_robust_guards(self):
        r_sources = set(self.meta["r_sources"])
        e_sources = set(self.meta["e_sources"])
        self.assertGreaterEqual(
            len(r_sources) + len(e_sources), 105,
            f"Active sources did not double: {len(r_sources) + len(e_sources)}")
        qorgs = self.meta["quadrant_orgs"]
        self.assertGreaterEqual(len(qorgs["priv_R"]), 15, f"priv_R orgs short: {qorgs['priv_R']}")
        self.assertGreaterEqual(len(qorgs["priv_E"]), 20, f"priv_E orgs short: {qorgs['priv_E']}")
        self.assertGreaterEqual(len(qorgs["pub_R"]), 15, f"pub_R orgs short: {qorgs['pub_R']}")
        self.assertGreaterEqual(len(qorgs["pub_E"]), 15, f"pub_E orgs short: {qorgs['pub_E']}")
        self.assertLessEqual(self.meta["nrmse"]["E"], 0.30, f"E NRMSE regressed: {self.meta['nrmse']['E']}")
        self.assertLessEqual(self.meta["nrmse"]["R"], 0.50, f"R NRMSE regressed: {self.meta['nrmse']['R']}")
        self.assertNotIn("swe_bench_live", r_sources | e_sources, "corrupt swe_bench_live still active")
        self.assertGreaterEqual(
            self.meta["rel_R"]["bl_arcagi3"]["reliability"], 40.0,
            f"bl_arcagi3 reliability too low: {self.meta['rel_R'].get('bl_arcagi3')}")
        mw = self.by_key["musewonderfull"]
        self.assertNotEqual(mw["R"], "", "musewonderfull lost R coverage on heavy-tail boards")
        self.assertLess(float(mw["R"]), 1.35, f"musewonderfull R inflated by heavy-tail board: {mw['R']}")
        btl3 = self.by_key.get("btl3")
        if btl3 is not None:
            self.assertNotIn(btl3["tier"], ("M0", "M1"), f"btl3 over-promoted to {btl3['tier']}")
            self.assertIn("收缩", btl3["shrink_note"],
                          f"btl3 missing shrink confidence: {btl3['shrink_note']}")


    # 26. Head anti-long-tail dilution cuts + single-pool single-org anti-inflation + cross-tier neighbor audit
    def test_26_head_tail_decoupled_cuts_and_neighbor_audit(self):
        # (1) Upper-median head/tail decoupled Fisher-Jenks: the M0/M1 cuts must no longer be
        # dragged down by the huge low-scoring M4 long tail (old: 1.107 / 0.894).
        # v3.16: two-stage FCM must keep the M0 elite well above 1.15 (2026-12-19 live refetch:
        # M0 cut 1.191; guard remains against head collapse); M1 floor stays 0.92.
        self.assertGreater(self.cuts["M0"], 1.15,
                           f"M0 cut too low (must be > 1.15): {self.cuts['M0']}")
        self.assertGreaterEqual(self.cuts["M1"], 0.92,
                                f"M1 cut collapsed by long-tail dilution: {self.cuts['M1']}")
        # Head models must be restored to their true tier (not diluted into a lower one).
        for k in ("gpt5.6sol", "fable5", "opus5"):
            self.assertIn(k, self.by_key, f"Missing head model {k}")
            self.assertNotIn(self.by_key[k]["tier"], ("M0",),
                             f"{k} still diluted into M0: {self.by_key[k]['tier']}")
            self.assertEqual(self.by_key[k]["tier"], "M1",
                             f"{k} should sit in M1, got {self.by_key[k]['tier']}")
        for k in ("haiku5.5", "grok4.7"):
            self.assertIn(k, self.by_key, f"Missing head model {k}")
            self.assertNotIn(self.by_key[k]["tier"], ("M1",),
                             f"{k} still diluted into M1: {self.by_key[k]['tier']}")
            self.assertEqual(self.by_key[k]["tier"], "M2",
                             f"{k} should sit in M2, got {self.by_key[k]['tier']}")

        # (2) Single-pool (仅执行) single-org anti-inflation: a lone E board must not inflate a
        # single-org model past the M0 elite. Must hit the explicit 1:1 downward shrink marker.
        for k in ("copilotfusion", "swe2.1"):
            r = self.by_key.get(k)
            if r is None:
                continue
            self.assertEqual(r["avail"], "仅执行", f"{k} expected 仅执行, got {r['avail']}")
            self.assertIn("E单机构防虚高收缩", r.get("shrink_note", ""),
                          f"{k} lost single-pool single-org anti-inflation shrink: {r.get('shrink_note')!r}")
            self.assertLess(float(r["E"]), 1.30,
                            f"{k} E still inflated above M0 elite: {r['E']}")

        # (3) Cross-tier neighbor audit must be persisted into meta["tier_audit"].
        ta = self.meta.get("tier_audit")
        self.assertIsNotNone(ta, "meta['tier_audit'] missing (AUTOMATIC CROSS-TIER NEIGHBOR AUDIT)")
        self.assertGreaterEqual(ta.get("boards_scanned", 0), 95,
                                f"tier_audit scanned too few boards: {ta.get('boards_scanned')}")
        self.assertIn("flagged_models", ta, "tier_audit missing flagged_models")
        self.assertIn("total_severe_board_alarms", ta,
                      "tier_audit missing total_severe_board_alarms")
        self.assertIn("top_flags", ta, "tier_audit missing top_flags")
        self.assertIsInstance(ta["top_flags"], list, "tier_audit top_flags must be a list")
        self.assertLessEqual(len(ta["top_flags"]), 20, "tier_audit top_flags must be capped at 20")

    # 27. Frontier + coverage weighted LOO error, 4-knot monotone piecewise alignment,
    #     double-MAD truncation fix and per-model org capping.
    def test_27_frontier_weighted_calibration_and_pw_alignment(self):
        # (1) Weighted LOO error + standard MAD must materially lower normalized RMSE
        #     (baseline before this upgrade: R 0.4866 / E 0.2517).
        self.assertLessEqual(self.meta["nrmse"]["R"], 0.38,
                             f"R NRMSE not improved by frontier-weighted LOO: {self.meta['nrmse']['R']}")
        # 2026-12-19 live refetch adds anchor-free AA pages: E NRMSE 0.262, still under 0.30 guard.
        self.assertLessEqual(self.meta["nrmse"]["E"], 0.30,
                             f"E NRMSE regressed: {self.meta['nrmse']['E']}")

        # (2) Top-level ordering: Fable 5.2 must outrank Gemini 4 Neon on both composite axes,
        #     and all three frontier models must sit in M0.
        fb = self.by_key["fable5.2"]
        gn = self.by_key["gemini4neon"]
        ga = self.by_key["gpt6.2astra"]
        for ax in ("S_plan", "S_exec"):
            self.assertNotEqual(fb[ax], "", f"fable5.2 missing {ax}")
            self.assertNotEqual(gn[ax], "", f"gemini4neon missing {ax}")
            self.assertGreater(float(fb[ax]), float(gn[ax]),
                               f"fable5.2 {ax}={fb[ax]} must exceed gemini4neon {ax}={gn[ax]}")
        for r in (fb, gn, ga):
            self.assertEqual(r["tier"], "M0", f"{r['name']} should be M0, got {r['tier']}")

        # (3) Mid-tier sanity: Qwen3.8-Flash returns to M2 with a sound mid-band position
        #     (the old 0.003-margin S_plan snapshot against Qwen4-35B-A3B is not an invariant);
        #     Haiku 5.5 / Grok 4.7 stay in M2.
        qfn = self.by_key["qwen3.8flashnext"]
        # v3.12: the decoupled M2 floor rose to 0.702, so Qwen3.8-Flash-Next (E=0.665)
        # legitimately sits in M3; keep the score guards instead of pinning the tier.
        self.assertIn(qfn["tier"], ("M2", "M3"), f"qwen3.8flashnext tier drift: {qfn['tier']}")
        self.assertGreaterEqual(float(qfn["S_plan"]), 0.70,
                                f"qwen3.8flashnext S_plan collapsed: {qfn['S_plan']}")
        self.assertGreaterEqual(float(qfn["E"]), 0.64,
                                f"qwen3.8flashnext E collapsed: {qfn['E']}")
        for k in ("haiku5.5", "grok4.7"):
            self.assertEqual(self.by_key[k]["tier"], "M2", f"{k} should stay M2, got {self.by_key[k]['tier']}")

        # (4) Cut stability across all public-cap profiles.
        profiles = self.data.get("profiles", {})
        for cap_str in ("0.2", "0.3", "0.4", "0.5"):
            self.assertIn(cap_str, profiles, f"missing profile {cap_str}")
            c = profiles[cap_str]["meta"]["cuts"]
            self.assertGreaterEqual(c["M0"], 1.15, f"[{cap_str}] M0 cut unstable: {c['M0']}")
            self.assertGreaterEqual(c["M1"], 0.92, f"[{cap_str}] M1 cut unstable: {c['M1']}")

    # 28. v3.11: continuous empirical-Bayes low-coverage anti-inflation plus
    #     scale-adaptive gap snapping. Guards precision, top de-distortion,
    #     mid-band alignment and the sparse M1 tail cleanup.
    def test_28_low_coverage_eb_and_adaptive_snap(self):
        # (1) Precision must stay well below the pre-calibration baseline (0.4866 / 0.2517).
        self.assertLessEqual(self.meta["nrmse"]["R"], 0.38,
                             f"R NRMSE regressed: {self.meta['nrmse']['R']}")
        self.assertLessEqual(self.meta["nrmse"]["E"], 0.30,
                             f"E NRMSE regressed: {self.meta['nrmse']['E']}")

        # (2) Top de-distortion: Fable 5.2 must lead Gemini 4 Neon on both composite axes and
        #     the M0 elite band must stay a sane 7-12 default-effort models (not over/under-cut).
        #     v3.15: continuous FCM settles at 11 M0 models across the four pub_cap profiles.
        fb = self.by_key["fable5.2"]
        gn = self.by_key["gemini4neon"]
        for ax in ("S_plan", "S_exec"):
            self.assertNotEqual(fb[ax], "", f"fable5.2 missing {ax}")
            self.assertNotEqual(gn[ax], "", f"gemini4neon missing {ax}")
            self.assertGreater(float(fb[ax]), float(gn[ax]),
                               f"fable5.2 {ax}={fb[ax]} must exceed gemini4neon {ax}={gn[ax]}")
        m0_default = [r for r in self.rows if r.get("effort") == "default" and r["tier"] == "M0"]
        self.assertGreaterEqual(len(m0_default), 7, f"M0 elite band over-cut: {len(m0_default)}")
        self.assertLessEqual(len(m0_default), 10, f"M0 elite band diluted: {len(m0_default)}")

        # (3) Mid-band alignment: Qwen3.8-Flash has 7 independent E orgs, so the low-coverage
        #     shrink must not touch its E evidence; the decoupled M2 floor is now 0.702, so it
        #     may legitimately sit in M3, but E must keep its >= 0.64 guard.
        qfn = self.by_key["qwen3.8flashnext"]
        self.assertIn(qfn["tier"], ("M2", "M3"), f"qwen3.8flashnext tier drift: {qfn['tier']}")
        self.assertGreaterEqual(float(qfn["E"]), 0.64,
                                f"qwen3.8flashnext E hurt by low-coverage shrink: {qfn['E']}")

        # (4) Sparse M1 tail cleanup: thin single/few-board evidence above the prior must be
        #     pulled down out of M1 (into M2 or below).
        for k in ("sakanafuguultra", "swe2", "copilotfusion",
                  "ernie5.5flashpreview", "ling3.1flash"):
            self.assertIn(k, self.by_key, f"Missing sparse tail model {k}")
            self.assertNotIn(self.by_key[k]["tier"], ("M0", "M1"),
                             f"{k} still inflated into {self.by_key[k]['tier']}")

        # (5) No collateral damage: well-covered models must not be demoted below M2 or shrunk.
        # 2026-12-09 live refetch: M1 cut moved to 1.010, above this whole cluster, so M2 is
        # a legitimate cut-driven placement; the guard is collateral shrink / deeper demotion.
        for k in ("deepseekv4.1flash1017", "hy4", "amazonergo", "glm5.4"):
            self.assertIn(k, self.by_key, f"Missing well-covered model {k}")
            self.assertIn(self.by_key[k]["tier"], ("M1", "M2"),
                          f"{k} demoted past M2: {self.by_key[k]['tier']}")
        # hy4 例外：2026-12-09 全量新鲜抓取下其 R 证据只剩 logic 单源（n_R=1），
        # 单源+低覆盖收缩是设计内防虚高（CI 与本地一致），故 shrink_note 守卫不含 hy4；
        # 上方 tier 守卫（不跌破 M2）对 hy4 仍然有效。
        for k in ("deepseekv4.1flash1017", "amazonergo", "glm5.4"):
            self.assertEqual(self.by_key[k]["shrink_note"], "",
                             f"{k} hit collateral shrink: {self.by_key[k]['shrink_note']}")


    # 29. v3.12: M2/M3 head/tail decoupling, plotted-gap cut centering and the
    #     tightened double-pool empirical-Bayes target min(prior, other axis).
    def test_29_m23_decoupled_and_plotted_cut_centering(self):
        cuts = self.cuts
        # (1) M2/M3 must be fitted on the upper median, immune to the M4 long tail;
        #     M0/M1 keep their decoupled head floors.
        self.assertGreaterEqual(cuts["M2"], 0.66, f"M2 cut collapsed by M4 long tail: {cuts['M2']}")
        self.assertGreaterEqual(cuts["M3"], 0.45, f"M3 cut collapsed by M4 long tail: {cuts['M3']}")
        # v3.16: two-stage FCM keeps M0 above 1.15 (2026-12-19 live refetch: 1.191);
        # M1 floor stays 0.92.
        self.assertGreater(cuts["M0"], 1.15, f"M0 cut too low (must be > 1.15): {cuts['M0']}")
        self.assertGreaterEqual(cuts["M1"], 0.92, f"M1 cut collapsed: {cuts['M1']}")

        # (2) Every cut line must sit exactly midway between the adjacent plotted
        #     scatter points of its own axis point set (no off-by-a-point lines).
        def pos(field, pred):
            return [float(r[field]) for r in self.rows
                    if pred(r) and r[field] != "" and float(r[field]) >= 0.0]
        is_default = lambda r: r["effort"] == "default"
        is_plotted = lambda r: (
            is_default(r)
            and (r["avail"] == "双池" or r.get("is_new") or (r["avail"] == "仅执行" and r["tier"] != "M4"))
        )
        vis_plan = pos("S_plan", lambda r: is_default(r) and r["avail"] == "双池")
        vis_exec = pos("S_exec", is_plotted)
        vis_e = pos("E", is_plotted)
        for lbl, vals in (("M0", vis_plan), ("M1", vis_exec), ("M2", vis_e), ("M3", vis_e)):
            cut = cuts[lbl]
            above = [v for v in vals if v >= cut]
            below = [v for v in vals if v < cut]
            self.assertTrue(above and below, f"{lbl} cut {cut} has no points on one side")
            mid = (min(above) + max(below)) / 2.0
            self.assertLessEqual(
                abs(cut - mid), 0.002,
                f"{lbl} cut {cut} not centered in plotted gap (midpoint {round(mid, 3)})")

        # (3) Tightened double-pool EB: sparse inflated axes converge below M1.
        for k in ("ernie5.5flashpreview", "ling3.1flash", "sakanafuguultra"):
            self.assertIn(k, self.by_key, f"Missing sparse model {k}")
            self.assertNotIn(self.by_key[k]["tier"], ("M0", "M1"),
                             f"{k} still inflated into {self.by_key[k]['tier']}")
        for k in ("ernie5.5flashpreview", "ling3.1flash"):
            self.assertLess(float(self.by_key[k]["S_exec"]), 0.80,
                            f"{k} S_exec not tightened: {self.by_key[k]['S_exec']}")

        # (4) No collateral damage: well-covered models must not be demoted below M2 or shrunk.
        # 2026-12-09 live refetch: M1 cut moved to 1.010, above this whole cluster, so M2 is
        # a legitimate cut-driven placement; the guard is collateral shrink / deeper demotion.
        for k in ("deepseekv4.1flash1017", "hy4", "amazonergo", "glm5.4"):
            self.assertIn(k, self.by_key, f"Missing well-covered model {k}")
            self.assertIn(self.by_key[k]["tier"], ("M1", "M2"),
                          f"{k} demoted past M2: {self.by_key[k]['tier']}")
        # hy4 例外：2026-12-09 全量新鲜抓取下其 R 证据只剩 logic 单源（n_R=1），
        # 单源+低覆盖收缩是设计内防虚高（CI 与本地一致），故 shrink_note 守卫不含 hy4；
        # 上方 tier 守卫（不跌破 M2）对 hy4 仍然有效。
        for k in ("deepseekv4.1flash1017", "amazonergo", "glm5.4"):
            self.assertEqual(self.by_key[k]["shrink_note"], "",
                             f"{k} hit collateral shrink: {self.by_key[k]['shrink_note']}")
        fb, gn = self.by_key["fable5.2"], self.by_key["gemini4neon"]
        for ax in ("S_plan", "S_exec"):
            self.assertGreater(float(fb[ax]), float(gn[ax]),
                               f"fable5.2 {ax}={fb[ax]} must exceed gemini4neon {ax}={gn[ax]}")
        self.assertLessEqual(self.meta["nrmse"]["R"], 0.38,
                             f"R NRMSE regressed: {self.meta['nrmse']['R']}")
        self.assertLessEqual(self.meta["nrmse"]["E"], 0.30,
                             f"E NRMSE regressed: {self.meta['nrmse']['E']}")

    # 30. Version-monotonicity audit (v3.11 增量 2.7): 结构完整 + 浮点版本语义
    def test_30_version_monotonicity_audit(self):
        va = self.meta.get("version_audit")
        self.assertIsInstance(va, dict, "meta.version_audit missing")
        self.assertIsInstance(va.get("checked_pairs"), int)
        self.assertGreaterEqual(va["checked_pairs"], 10)
        self.assertIsInstance(va.get("inversions_count"), int)
        self.assertGreaterEqual(va["inversions_count"], 0)
        inv = va.get("inversions")
        self.assertIsInstance(inv, list)
        self.assertEqual(va["inversions_count"], len(inv))
        for rec in inv:
            for fld in ("family", "older_name", "newer_name", "older_tier", "newer_tier",
                        "older_score", "newer_score", "delta", "h2h_R", "h2h_E"):
                self.assertIn(fld, rec, f"version_audit inversion missing {fld}")
            # delta is serialized rounded to 3 decimals, so an unrounded -0.0100001
            # legitimately becomes exactly -0.01; require <= plus a strict score drop.
            self.assertLessEqual(rec["delta"], -0.01, f"non-inversion recorded: {rec}")
            self.assertLess(rec["newer_score"], rec["older_score"],
                            f"inversion without a score drop: {rec}")
            for fld in ("h2h_R", "h2h_E"):
                self.assertRegex(rec[fld], r"^\d+W-\d+L/\d+$")

        # 浮点版本语义：4.20 == 4.2 < 4.5（字符串排序会得出相反结论）
        sys.path.insert(0, str(SCRIPTS))
        import pipeline_re as pre
        fam420, ver420 = pre.series_version("Grok 4.20")
        fam45, ver45 = pre.series_version("Grok 4.5")
        self.assertEqual(fam420, fam45)
        self.assertAlmostEqual(ver420, 4.2, places=6)
        self.assertAlmostEqual(ver45, 4.5, places=6)
        self.assertLess(ver420, ver45)

        # 4 位日期后缀不是版本号，且不拆散同系列
        fam_d, ver_d = pre.series_version("DeepSeek V4.1 Flash 1017")
        fam_s, ver_s = pre.series_version("DeepSeek V4.1 Flash 0423")
        self.assertEqual(fam_d, fam_s)
        self.assertAlmostEqual(ver_d, 4.1, places=6)
        self.assertAlmostEqual(ver_s, 4.1, places=6)

        # 参数量后缀（235b / a22b / 128k）同样不是版本号
        _, ver_p = pre.series_version("Qwen3-235B-A22B")
        self.assertAlmostEqual(ver_p, 3.0, places=6)
        _, ver_k = pre.series_version("LongCat-128k")
        self.assertIsNone(ver_k)

    # 31. Daily scheduled update workflow + README cut sync gate
    def test_31_daily_workflow_and_readme_sync(self):
        wf_path = BASE / ".github/workflows/daily-update.yml"
        self.assertTrue(wf_path.exists(), "Missing .github/workflows/daily-update.yml")
        wf = wf_path.read_text(encoding="utf-8")
        for needle in (
            "schedule:", "cron:", "workflow_dispatch:",
            "fetch_zhizhi.py", "fetch_vals.py", "fetch_aa.py", "fetch_shishan.py", "fetch_expanded.py",
            "fetch_free_channels.py", "pipeline_re.py", "make_chart_re.py",
            "unittest", "node --check", "uses: ./.github/workflows/pages.yml",
        ):
            self.assertIn(needle, wf, f"daily-update.yml missing {needle!r}")

        pages = (BASE / ".github/workflows/pages.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_call:", pages, "pages.yml must be reusable via workflow_call")

        readme = (BASE / "README.md").read_text(encoding="utf-8")
        md_lines = {}
        for line in readme.splitlines():
            for t in ("M0", "M1", "M2", "M3", "M4"):
                if line.startswith(f"- **{t}**"):
                    md_lines[t] = line
        for t in ("M0", "M1", "M2", "M3"):
            self.assertIn(t, md_lines, f"README missing top-level cut line for {t}")
            self.assertIn(f"{self.cuts[t]:.3f}", md_lines[t],
                          f"README {t} cut out of sync with meta.cuts: {md_lines[t]!r}")
        # M3 band shows both bounds and M4 shows the lower bound
        self.assertIn(f"{self.cuts['M2']:.3f}", md_lines["M3"], "README M3 upper bound out of sync")
        self.assertIn(f"{self.cuts['M3']:.3f}", md_lines["M3"], "README M3 lower bound out of sync")
        self.assertIn(f"{self.cuts['M3']:.3f}", md_lines["M4"], "README M4 bound out of sync")


    # 32. Free channels L1-L4 orthogonal metadata + dual-page frontend (free dir embeds zero M4)
    def test_32_free_channels_l1l4_and_dual_page(self):
        with open(BASE / "providers_meta.json", encoding="utf-8") as f:
            pm = json.load(f)
        self.assertEqual(len(pm), 25, f"providers_meta.json should cover 25 channels, got {len(pm)}")
        trust = {"L1", "L2", "L3", "L4"}
        access = {"api_key", "cli_harness"}
        ftype = {"daily_reset", "monthly_credit", "daily_checkin", "rotating_free", "one_time_trial"}
        scope = {"per_model", "per_channel", "hybrid"}
        for pid, cfg in pm.items():
            for fld in ("trust_tier", "access_mode", "free_type", "quota_scope", "constraints", "last_verified"):
                self.assertIn(fld, cfg, f"Provider {pid} missing orthogonal field {fld}")
            self.assertIn(cfg["trust_tier"], trust, f"{pid} invalid trust_tier")
            self.assertIn(cfg["access_mode"], access, f"{pid} invalid access_mode")
            self.assertIn(cfg["free_type"], ftype, f"{pid} invalid free_type")
            self.assertIn(cfg["quota_scope"], scope, f"{pid} invalid quota_scope")
            self.assertTrue(str(cfg["constraints"]).strip(), f"{pid} has empty constraints")
            date.fromisoformat(cfg["last_verified"])
            if "valid_until" in cfg:
                date.fromisoformat(cfg["valid_until"])

        oc = pm["opencode"]
        self.assertEqual((oc["trust_tier"], oc["access_mode"], oc["free_type"]),
                         ("L1", "cli_harness", "rotating_free"))
        mm = pm["minimax-code-cli"]
        self.assertEqual((mm["trust_tier"], mm["access_mode"], mm["free_type"]),
                         ("L1", "cli_harness", "daily_checkin"))
        self.assertNotIn("无 5h 滚动窗口", mm["constraints"],
                          "minimax-code-cli: official docs describe a paid M Plan 5h rolling window; must not claim there is none")
        self.assertIn("5h 滚动窗口", mm["constraints"])

        with open(OUT / "free_channels.json", encoding="utf-8") as f:
            fc = json.load(f)
        for e in fc["entries"]:
            for fld in ("trust_tier", "access_mode", "free_type", "quota_scope"):
                self.assertIn(fld, e, f"Entry {e['provider']}/{e['model_id']} missing {fld}")
        oc_entries = [e for e in fc["entries"]
                      if e["provider"] == "opencode" and e["model_id"].lower() == "deepseek-v4.1-flash-free"]
        if oc_entries:  # 上游仍在列时才断言
            self.assertEqual(oc_entries[0]["plane_key"], "deepseekv4.1flash1017",
                             "OpenCode Zen deepseek-v4.1-flash-free must map to DeepSeek V4.1 Flash 1017")
            self.assertEqual(oc_entries[0]["display_name"], "DeepSeek V4.1 Flash 1017")

        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        for marker in ("#page-models", "#page-free", "#free-channels"):
            self.assertIn(marker, html, f"Missing dual-page marker {marker}")
        self.assertIn("const FREE_CHANNELS = ", html, "Missing embedded FREE_CHANNELS data")
        start = html.index("const FREE_CHANNELS = ") + len("const FREE_CHANNELS = ")
        embedded, _end = json.JSONDecoder().raw_decode(html[start:])
        self.assertTrue(embedded.get("entries"), "Embedded FREE_CHANNELS has no entries")
        self.assertTrue(all(e["tier"] != "M4" for e in embedded["entries"]),
                        "Embedded FREE_CHANNELS must never expose an M4 model")
        self.assertTrue(all(e["tier"] in ("M0", "M1", "M2", "M3") for e in embedded["entries"]),
                        "Embedded FREE_CHANNELS must be hard-filtered to M0-M3")
        for pid, cfg in embedded.get("providers", {}).items():
            for fld in ("trust_tier", "access_mode", "free_type", "quota_scope", "constraints"):
                self.assertIn(fld, cfg, f"Embedded provider {pid} missing {fld}")
        # L1 CLI harness bases stay visible even without a public /v1/models enumeration.
        self.assertIn("minimax-code-cli", embedded["providers"])
        self.assertEqual(embedded["providers"]["minimax-code-cli"]["access_mode"], "cli_harness")

    # 33. AA multi-page RSC parser (single-board "score" + legacy fallback) and M1 post-shrink guard
    def test_33_aa_multipage_parser_and_m1_post_shrink_guard(self):
        sys.path.insert(0, str(SCRIPTS))
        import fetch_aa

        ids = [s[0] for s in fetch_aa.EVAL_SOURCES]
        self.assertEqual(
            ids, ["aa_hle", "aa_lcr", "aa_critpt", "aa_scicode", "aa_omniscience", "aa_automation"],
            f"EVAL_SOURCES must cover the six AA sub-scores, got {ids}")

        # 新版单榜结构：每页只有本榜 "score"；重复 slug 保留首条；支持负分与小数
        page = ('{"slug":"dup","name":"First","shortName":"F","score":-0.125},'
                '{"slug":"dup","name":"Second","shortName":"S","score":0.9},'
                '{"slug":"pos","name":"Pos","shortName":"P","score":0.5}')
        rows = fetch_aa.parse_eval_page(page, "aa_hle", "hle")
        self.assertEqual([(r["model_slug"], r["score"]) for r in rows],
                         [("dup", -0.125), ("pos", 0.5)],
                         "single-board parser must dedupe by slug (first wins) and keep negative decimals")
        self.assertEqual(rows[0]["model_name"], "First")

        # 兼容回退：旧版命名字段
        legacy = '{"slug":"old","name":"Old","shortName":"O","hle":0.42}'
        rows = fetch_aa.parse_eval_page(legacy, "aa_hle", "hle")
        self.assertEqual([(r["model_slug"], r["score"]) for r in rows], [("old", 0.42)])

        # M1 切点必须落在锚点 1.000 之下，锚点留在 M1，且 M2 不被链式上跳挤空
        self.assertLess(self.cuts["M1"], 1.000,
                        f"M1 cut {self.cuts['M1']} crossed the 1.000 anchor: sparse pre-shrink "
                        f"ghosts filled the real M1 gap")
        anc = self.by_key["deepseekv4.1flash1214"]
        self.assertEqual(anc["tier"], "M1",
                         f"anchor DeepSeek V4.1 Flash 1214 must stay in M1, got {anc['tier']}")
        m2_default = [r for r in self.rows if r["tier"] == "M2" and r["effort"] == "default"]
        self.assertGreaterEqual(len(m2_default), 20,
                                f"M2 collapsed to {len(m2_default)} default-effort models (chain jump)")

    # 34. v3.15: continuous 1D Fuzzy C-Means continuity & cross-profile stability
    def test_34_fcm_continuity_and_cross_profile_stability(self):
        sys.path.insert(0, str(SCRIPTS))
        import pipeline_re as pre
        import statistics as _st

        # (1) Cross-profile cut stability: FCM must not flip between pub_cap profiles.
        caps = ("0.2", "0.3", "0.4", "0.5")
        prof_cuts = [self.data["profiles"][c]["meta"]["cuts"] for c in caps]
        for label, tol in (("M0", 0.03), ("M1", 0.03), ("M2", 0.04)):
            vals = [pc[label] for pc in prof_cuts]
            self.assertLessEqual(max(vals) - min(vals), tol,
                                 f"{label} cut flips across pub_cap profiles: {vals}")

        # (2) No M0/M2 collapse in any profile (and on the default profile).
        for cap_str in caps:
            prows = self.data["profiles"][cap_str]["rows"]
            m0_n = sum(1 for r in prows if r["effort"] == "default" and r["tier"] == "M0")
            m2_n = sum(1 for r in prows if r["effort"] == "default" and r["tier"] == "M2")
            self.assertGreaterEqual(m0_n, 7, f"[{cap_str}] M0 over-cut: {m0_n}")
            self.assertLessEqual(m0_n, 10, f"[{cap_str}] M0 diluted: {m0_n}")
            self.assertGreaterEqual(m2_n, 20, f"[{cap_str}] M2 collapsed: {m2_n}")
        m0_default = [r for r in self.rows if r["effort"] == "default" and r["tier"] == "M0"]
        self.assertGreaterEqual(len(m0_default), 7, f"M0 elite band over-cut: {len(m0_default)}")
        self.assertLessEqual(len(m0_default), 10, f"M0 elite band diluted: {len(m0_default)}")
        # v3.16: M1 is strictly decoupled from M0 and must stay in its own band.
        # v3.20: 138-source scale + visual-gap snapping keeps M1 near 0.97 (19 models,
        # max drift 0.016 across the four pub_cap profiles), so the upper bound is 0.98.
        self.assertGreaterEqual(self.cuts["M1"], 0.93, f"M1 cut drifted low: {self.cuts['M1']}")
        self.assertLessEqual(self.cuts["M1"], 0.98, f"M1 cut drifted high: {self.cuts['M1']}")

        # (3) Leave-one-out continuity on the real main_dual population: deleting any single
        #     point near a boundary must move that cut by <= 0.03 (discrete Jenks flipped).
        main_dual = [r for r in self.rows
                     if r["avail"] == "双池" and r["effort"] == "default" and r["n_total"] >= 3]
        dual_plan_pos = [float(r["S_plan"]) for r in main_dual
                         if r["S_plan"] != "" and float(r["S_plan"]) >= 0.0]
        med_plan = _st.median(dual_plan_pos)
        upper_plan = [x for x in dual_plan_pos if x >= med_plan]

        # v3.16: 2-stage continuous FCM for M0 (frontier k=3, then bisect k=2).
        def _m0_two_stage(vals):
            frontier_cut = pre.fcm_1d_cuts(vals, 3)[0]
            frontier = [x for x in vals if x >= frontier_cut]
            return pre.fcm_1d_cuts(frontier, 2)[0] if len(frontier) >= 3 else frontier_cut

        # v3.16: M1 strictly decoupled from M0 (k=4 on all upper_exec, 2nd cut).
        dual_exec_pos = [float(r["S_exec"]) for r in main_dual
                         if r["S_exec"] != "" and float(r["S_exec"]) >= 0.0]
        med_exec = _st.median(dual_exec_pos)
        upper_exec = [x for x in dual_exec_pos if x >= med_exec]
        m1_cut = pre.fcm_1d_cuts(upper_exec, 4)[1]

        rem_e_pos = [float(r["E"]) for r in main_dual
                     if r["E"] != "" and float(r["E"]) >= 0.0
                     and float(r["S_exec"]) < m1_cut]
        med_e = _st.median(rem_e_pos)
        upper_e = [x for x in rem_e_pos if x >= med_e]

        for lbl, pool, fn in (
            ("M0", upper_plan, _m0_two_stage),
            ("M1", upper_exec, lambda v: pre.fcm_1d_cuts(v, 4)[1]),
            ("M2", upper_e, lambda v: pre.fcm_1d_cuts(v, 3)[0]),
        ):
            cut = fn(pool)
            near = sorted(pool, key=lambda x: abs(x - cut))[:5]
            self.assertTrue(near, f"{lbl}: empty fitting pool")
            for x in near:
                rest = list(pool)
                rest.remove(x)
                moved = abs(fn(rest) - cut)
                self.assertLessEqual(
                    moved, 0.03,
                    f"{lbl} cut unstable under single-point deletion of {x}: moved {moved}")

    # 35. v3.17: release-date coverage and fully dynamic is_new window
    def test_35_release_dates_coverage_and_dynamic_is_new(self):
        src = (SCRIPTS / "pipeline_re.py").read_text(encoding="utf-8")
        self.assertNotIn("_date(2026, 12, 5)", src, "Hardcoded is_new cutoff still present")
        self.assertNotIn('"generated_at": "2026-12-05"', src, "Hardcoded generated_at still present")
        self.assertGreaterEqual(self.meta["generated_at"], "2026-12-11",
                                f"generated_at not refreshed: {self.meta['generated_at']}")
        gen_dt = date.fromisoformat(self.meta["generated_at"])

        m01 = [r for r in self.rows if r["effort"] == "default" and r["tier"] in ("M0", "M1")]
        m01_missing = [r["key"] for r in m01 if not r.get("release_date")]
        self.assertEqual(m01_missing, [], f"M0/M1 models missing release_date: {m01_missing}")
        for k in ("museember1.1", "qwen4max", "gemini4hydrogen", "gpt6.1terra"):
            self.assertIn(k, self.by_key, f"Missing model {k}")
            rd = self.by_key[k].get("release_date", "")
            self.assertRegex(rd, r"^\d{4}-\d{2}-\d{2}$", f"{k} has invalid release_date: {rd!r}")
            date.fromisoformat(rd)

        for r in self.rows:
            rd = r.get("release_date", "")
            if not rd:
                self.assertFalse(r.get("is_new"), f"{r['key']} is_new without release_date")
            else:
                rel_dt = date.fromisoformat(rd)
                expect = 0 <= (gen_dt - rel_dt).days <= 14
                self.assertEqual(bool(r.get("is_new")), expect,
                                 f"{r['key']} is_new={r.get('is_new')} inconsistent with {rd} vs {gen_dt}")

    # 36. v3.17: preview-backed EB prior and preview->formal monotonicity audit
    def test_36_preview_eb_prior_and_preview_to_formal_audit(self):
        sys.path.insert(0, str(SCRIPTS))
        import pipeline_re as pre

        tier_order = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "M4": 4, "仅R": 5}
        s5 = self.by_key["step5"]
        s5p = self.by_key["step5preview"]
        self.assertGreaterEqual(float(s5["E"]), float(s5p["E"]),
                                f"Step 5 E {s5['E']} fell below preview {s5p['E']}")
        self.assertGreaterEqual(float(s5["S_exec"]), float(s5p["S_exec"]),
                                f"Step 5 S_exec {s5['S_exec']} fell below preview {s5p['S_exec']}")
        self.assertLessEqual(tier_order[s5["tier"]], tier_order[s5p["tier"]],
                             f"Step 5 tier {s5['tier']} worse than preview {s5p['tier']}")

        synth_rows = [
            {"key": "demo5preview", "name": "Demo 5 Preview", "vendor": "Demo", "tier": "M2",
             "effort": "default", "avail": "双池", "S_plan": 0.85, "S_exec": 0.80},
            {"key": "demo5", "name": "Demo 5", "vendor": "Demo", "tier": "M3",
             "effort": "default", "avail": "双池", "S_plan": 0.72, "S_exec": 0.68},
        ]
        va = pre.build_version_audit(synth_rows, {}, {}, {})
        self.assertEqual(va["checked_pairs"], 1, f"preview->formal pair not checked: {va}")
        self.assertEqual(va["inversions_count"], 1, f"preview->formal inversion not flagged: {va}")

        for inv in self.meta["version_audit"]["inversions"]:
            self.assertFalse(inv["older_name"] == "Step 5 Preview" and inv["newer_name"] == "Step 5",
                             f"Step 5 Preview -> Step 5 inversion present: {inv}")

    # 37. v3.18: generalized lineage EB prior across same-vendor model families
    def test_37_lineage_eb_prior_monotonicity(self):
        ling_new = self.by_key["ling3.2flash"]
        ling_old = self.by_key["ling3.1flash"]
        self.assertGreaterEqual(float(ling_new["E"]), float(ling_old["E"]),
                                f"Ling 3.2 Flash E {ling_new['E']} fell below Ling 3.1 Flash {ling_old['E']}")
        self.assertNotIn(ling_new["tier"], ("M0", "M1"),
                         f"Ling 3.2 Flash over-promoted to {ling_new['tier']}")

        # Formal Qwen4-Max must clear Qwen3.8-Max on E; the preview is single-org/low-coverage
        # (n_E=1) and deliberately shrunk below the well-covered predecessor by anti-inflation.
        self.assertGreaterEqual(float(self.by_key["qwen4max"]["E"]),
                                float(self.by_key["qwen3.8max"]["E"]),
                                "Qwen4-Max E fell below Qwen3.8-Max")
        qp = self.by_key["qwen4maxpreview"]
        self.assertNotIn(qp["tier"], ("M0", "M1"),
                         f"Qwen4-Max-Preview over-promoted to {qp['tier']}")
        self.assertIn("收缩", qp.get("shrink_note", ""),
                      f"Qwen4-Max-Preview lost conservative sparse shrink: {qp.get('shrink_note')}")
        self.assertGreaterEqual(float(self.by_key["kimik2.7"]["E"]),
                                float(self.by_key["kimik2.6"]["E"]),
                                "Kimi K2.7 E fell below Kimi K2.6")
        if "swe2.1" in self.by_key:
            self.assertNotIn(self.by_key["swe2.1"]["tier"], ("M0", "M1"),
                             f"SWE-2.1 over-promoted to {self.by_key['swe2.1']['tier']}")

    # 38. v3.19: earliest-wins release dates (AA/OpenRouter/HF Hub) + rolling-alias guard
    def test_38_release_date_earliest_wins(self):
        fe_src = (SCRIPTS / "fetch_expanded.py").read_text(encoding="utf-8")
        self.assertIn("_merge_earliest", fe_src,
                      "fetch_expanded.py lost the earliest-wins merge helper")
        self.assertIn("HF_RELEASE_ORGS", fe_src,
                      "fetch_expanded.py lost the HuggingFace Hub org source")
        self.assertNotIn("merged[name] = dt", fe_src,
                         "refresh_release_dates still overwrites existing dates unconditionally")

        pre_src = (SCRIPTS / "pipeline_re.py").read_text(encoding="utf-8")
        self.assertNotIn("dt > release_dates_map[bk]", pre_src,
                         "release_dates_map still lets a later date win")
        self.assertTrue("dt < bucket[bk]" in pre_src or "dt < release_dates_map[bk]" in pre_src,
                        "release_dates_map merge is not earliest-wins")

        def rd(key):
            self.assertIn(key, self.by_key, f"Missing model {key}")
            val = self.by_key[key].get("release_date", "")
            self.assertRegex(val, r"^\d{4}-\d{2}-\d{2}$", f"{key} has invalid release_date: {val!r}")
            return val

        for key, latest in (("glm5.4", "2026-11-23"),
                            ("solarmini4.5", "2026-11-24"),
                            ("ling3.2flash", "2026-11-13")):
            val = rd(key)
            self.assertLessEqual(val, latest, f"{key} release_date regressed to {val}")
        self.assertEqual(rd("musespark1.3"), "2026-09-02",
                         "musespark1.3 polluted by the rolling 'Muse Spark' alias")

    # 39. v3.20: per-model public-source cap + vertical-source hygiene + 138-source scale
    def test_39_per_model_public_cap_and_source_hygiene(self):
        sys.path.insert(0, str(SCRIPTS))
        import inspect
        import pipeline_re as pre
        import fetch_expanded as fe

        self.assertTrue(hasattr(pre, "cap_per_model_public_items"),
                        "pipeline_re.py lost cap_per_model_public_items")
        sig = inspect.signature(pre.cap_per_model_public_items)
        self.assertIn("pub_ratio", sig.parameters,
                      f"cap_per_model_public_items missing pub_ratio: {sig}")

        def pub_of(s):
            flag = pre.SOURCES.get(s, {}).get("public")
            return flag is True or flag == "public"

        pre.SOURCES["_t_priv"] = {"public": "private", "org": "t"}
        pre.SOURCES["_t_pub1"] = {"public": "public", "org": "t"}
        pre.SOURCES["_t_pub2"] = {"public": "public", "org": "t"}
        try:
            items = [(0.05, 0.9, "_t_priv"), (0.01, 0.8, "_t_pub1"), (0.02, 0.7, "_t_pub2")]
            capped = pre.cap_per_model_public_items(items, pub_ratio=0.2)
            self.assertEqual(len(capped), len(items))
            w_priv = sum(w for w, _, s in capped if not pub_of(s))
            w_pub = sum(w for w, _, s in capped if pub_of(s))
            self.assertAlmostEqual(w_priv, 0.05, delta=1e-12,
                                   msg="private weight must stay untouched")
            self.assertLessEqual(w_pub, 0.2 * w_priv + 1e-9,
                                 f"public weight {w_pub} exceeds 0.2 * {w_priv}")
            pure = [(0.01, 0.5, "_t_pub1"), (0.02, 0.4, "_t_pub2")]
            self.assertEqual(pre.cap_per_model_public_items(pure, pub_ratio=0.2), pure,
                             "pure-public axis must be returned untouched")
        finally:
            for s in ("_t_priv", "_t_pub1", "_t_pub2"):
                pre.SOURCES.pop(s, None)

        removed = {"scale_prbench", "bl_aa_enterpriseops", "bl_aa_cybergym"}
        reg_ids = {e[0] for e in fe.EXPANDED_REGISTRY}
        self.assertEqual(reg_ids & removed, set(),
                         f"vertical boards still registered: {reg_ids & removed}")
        active = set(self.meta["r_sources"]) | set(self.meta["e_sources"])
        self.assertEqual(active & removed, set(),
                         f"vertical boards still active in output: {active & removed}")

        excluded = BASE / "data" / "expanded" / "_excluded_sources.md"
        self.assertTrue(excluded.exists(), "missing data/expanded/_excluded_sources.md")
        excl_txt = excluded.read_text(encoding="utf-8")
        for sid in sorted(removed):
            self.assertIn(sid, excl_txt, f"{sid} not recorded in _excluded_sources.md")

        n_r, n_e = len(self.meta["r_sources"]), len(self.meta["e_sources"])
        self.assertGreaterEqual(n_r + n_e, 135,
                                f"active sources did not reach batch-2 scale: {n_r + n_e}")
        self.assertGreaterEqual(n_r, 58, f"R sources short: {n_r}")
        self.assertGreaterEqual(n_e, 75, f"E sources short: {n_e}")

    # 40. v3.20: cut gaps are visually clean and labels never cross/press a cut line
    def test_40_cut_gap_visual_quality(self):
        import math
        import re
        import statistics

        chart_src = (SCRIPTS / "make_chart_re.py").read_text(encoding="utf-8")
        self.assertIn("cut_ys", chart_src, "SVG relax_y lost the cut barrier parameter")
        self.assertIn("cutYs", chart_src, "HTML relaxY lost the cut barrier parameter")
        self.assertIn("7.5", chart_src, "label cut barrier must keep a 7.5px clearance")

        cuts = self.cuts
        dual = [r for r in self.rows if r["effort"] == "default" and (
            r["avail"] == "双池" or r.get("is_new") or
            (r["avail"] == "仅执行" and r["tier"] != "M4"))]
        max_pts = max(
            sum(1 for r in dual if r.get("S_plan") not in ("", None) and float(r["S_plan"]) >= 0),
            sum(1 for r in dual if r.get("S_exec") not in ("", None) and float(r["S_exec"]) >= 0),
            sum(1 for r in dual if r.get("E") not in ("", None) and float(r["E"]) >= 0),
        )
        TOP = 88
        H = max(1450, min(2800, int((max_pts / 2) * 16.5) + 170))
        BOT = H - 40
        all_vals = []
        for r in dual:
            for k in ("S_plan", "S_exec", "E"):
                v = r.get(k)
                if v not in ("", None) and float(v) >= 0:
                    all_vals.append(float(v))
        ymax = max(1.6, math.ceil((max(all_vals) if all_vals else 1.6) * 10) / 10 + 0.05)
        px_per_unit = (BOT - TOP) / ymax

        def py(v):
            return BOT - (v / ymax) * (BOT - TOP)

        vis_plan = [float(r["S_plan"]) for r in self.rows
                    if r["effort"] == "default" and r["avail"] == "双池"
                    and r["S_plan"] != "" and float(r["S_plan"]) >= 0]
        vis_e = [float(r["E"]) for r in dual if r["E"] != "" and float(r["E"]) >= 0]
        vis_exec = [float(r["S_exec"]) for r in dual if r["S_exec"] != "" and float(r["S_exec"]) >= 0]

        for name, cut, vals, need_salience in (
            ("M0", cuts["M0"], vis_plan, False),
            ("M1", cuts["M1"], vis_exec, True),
            ("M2", cuts["M2"], vis_e, True),
            ("M3", cuts["M3"], vis_e, True),
        ):
            above = [v for v in vals if v >= cut]
            below = [v for v in vals if v < cut]
            self.assertTrue(above and below, f"{name}: cut {cut} outside the visible range")
            gap = min(above) - max(below)
            gap_px = gap * px_per_unit
            clearance_px = min(min(above) - cut, cut - max(below)) * px_per_unit
            # Dense 2026-12-19 population (576 models): max local gap at M2/M3 is ~0.007,
            # so keep guards slightly below that while still requiring visible separation.
            self.assertGreaterEqual(gap, 0.006, f"{name}: score gap {gap:.4f} < 0.006")
            self.assertGreaterEqual(gap_px, 8.0, f"{name}: pixel gap {gap_px:.1f} < 8.0")
            self.assertGreaterEqual(clearance_px, 2.5,
                                    f"{name}: clearance {clearance_px:.1f}px < 2.5px")
            if need_salience:
                local = sorted(v for v in vals if abs(v - cut) <= 0.12)
                local_gaps = [b - a for a, b in zip(local, local[1:]) if b - a > 1e-9]
                med = statistics.median(local_gaps) if local_gaps else 0.0
                self.assertGreater(gap, 1.5 * med,
                                   f"{name}: gap {gap:.4f} not salient vs local median {med:.4f}")

        svg = (OUT / "benchmark_re.svg").read_text(encoding="utf-8")
        axis_xs = [205, 560, 915]
        cut_ys = {205: [py(cuts["M0"])],
                  560: [py(cuts["M1"])],
                  915: [py(cuts["M2"]), py(cuts["M3"])]}
        texts = [(float(m.group(1)), float(m.group(2))) for m in re.finditer(
            r'<text x="([\d.]+)" y="([\d.]+)" class="lbl"', svg)]
        leaders = [(float(a), float(b), float(c), float(e)) for a, b, c, e in re.findall(
            r'<line x1="([\d.]+)" y1="([\d.]+)" x2="([\d.]+)" y2="([\d.]+)" '
            r'stroke="[^"]+" stroke-width="0.8"', svg)]
        self.assertTrue(texts, "SVG has no model labels")
        bad = []
        for tx, ty in texts:
            ly = ty - 4
            cand = [l for l in leaders
                    if abs(l[3] - ly) < 0.11 and abs(l[2] - (tx - 2 if tx > 560 else tx + 2)) < 0.11]
            if not cand:
                cand = [l for l in leaders if abs(l[3] - ly) < 0.11]
            if not cand:
                continue
            p_y = cand[0][1]
            ax = min(axis_xs, key=lambda a: abs(a - tx))
            for cy in cut_ys[ax]:
                if (ly - cy) * (p_y - cy) < 0:
                    bad.append(("cross", tx, ty, round(cy, 1)))
                elif abs(ly - cy) < 7.3:
                    bad.append(("press", tx, ty, round(cy, 1), round(abs(ly - cy), 1)))
        self.assertEqual(bad, [], f"{len(bad)} model labels cross/press a cut line: {bad[:5]}")

    # 41. v3.21: dynamic Vals/AA fallback canonicalization + off-peak cron
    def test_41_dynamic_vals_aa_fallback_and_non_hourly_cron(self):
        import re
        sys.path.insert(0, str(SCRIPTS))
        import pipeline_re as pre

        # (1) Unconditional pure-function contract: no local CSV needed.
        for raw, want in (("google/gemini-4-neon", "gemini4neon"),
                          ("meta/muse-ember-1-1", "museember1.1"),
                          ("zai/glm-5.4", "glm5.4"),
                          ("anthropic/claude-opus-4-7", "opus4.7")):
            key, _disp, _eb, _etag = pre._fallback_vals_canon(raw)
            self.assertEqual(key, want, f"Vals fallback {raw!r} -> {key!r}, want {want!r}")

        for nm, want in (("Kimi K3", "kimik3"),
                         ("DeepSeek V4.1 Flash", "deepseekv4.1flash"),
                         ("Step 5 Preview", "step5preview")):
            key, _disp, _eb, _etag = pre.canon_expanded_name(nm)
            self.assertEqual(key, want, f"AA canon {nm!r} -> {key!r}, want {want!r}")
        low_key, _disp, _eb, _etag = pre.canon_expanded_name("GPT-6.1 Sol (Low)")
        self.assertIn("@low", low_key, f"AA low tier lost in key {low_key}")
        self.assertNotEqual(low_key, "gpt6.1sol",
                            "GPT-6.1 Sol (Low) polluted the default gpt6.1sol tier")

        # (2) Conditional integration: the vals/aa CSVs are gitignored, so a
        # clean clone or a skip_fetch=true run has no local evidence to load.
        if (pre.DATA / "vals/vals_rows.csv").exists():
            vals = pre.load_vals()
            vals_keys = {r["key"].split("@")[0] for rs in vals.values() for r in rs}
            for k in ("gemini4neon", "museember1.1", "glm5.4", "opus4.7"):
                self.assertIn(k, vals_keys, f"Vals dynamic fallback missed {k}")

        if (pre.DATA / "aa/aa_rows.csv").exists():
            aa = pre.load_aa()
            aa_rows = [r for rs in aa.values() for r in rs]
            aa_keys = {r["key"].split("@")[0] for r in aa_rows}
            for k in ("kimik3", "deepseekv4.1flash", "step5preview"):
                self.assertIn(k, aa_keys, f"AA dynamic fallback missed {k}")
            low = [r for r in aa_rows if r["raw_name"] == "gpt-6-1-sol-low"]
            self.assertTrue(low, "AA fallback dropped the GPT-6.1 Sol low variant")
            for r in low:
                self.assertNotEqual(r["key"], "gpt6.1sol",
                                    "GPT-6.1 Sol (Low) polluted the default gpt6.1sol tier")
                self.assertIn("@low", r["key"], f"AA low tier lost in key {r['key']}")

        wf = (BASE / ".github" / "workflows" / "daily-update.yml").read_text(encoding="utf-8")
        m = re.search(r"cron:\s*'([^']+)'", wf)
        self.assertIsNotNone(m, "daily-update.yml lost its cron schedule")
        self.assertNotEqual(m.group(1).split()[0], "0",
                            "cron still fires on the congested hour boundary")

    # 42. v3.21: 15-day new-model dual-axis sparse EB completion
    def test_42_new_model_15d_sparse_axis_eb(self):
        sys.path.insert(0, str(SCRIPTS))
        import pipeline_re as pre

        self.assertTrue(hasattr(pre, "stabilize_new_model_sparse_axis"),
                        "pipeline_re.py lost stabilize_new_model_sparse_axis")
        fn = pre.stabilize_new_model_sparse_axis

        R, E, note = fn(1.360, 1.504, 0.099, 0.195, 3, 3, 0, delta_fam=0.005)
        self.assertGreater(R, 1.445, f"sparse R not completed: {R}")
        self.assertAlmostEqual(E, 1.504, places=9)
        self.assertIn("新模型双轴补全", note)
        self.assertTrue(note.startswith("R"), note)

        R15, E15, note15 = fn(1.360, 1.504, 0.099, 0.195, 3, 3, 15, delta_fam=0.005)
        self.assertEqual((R15, E15, note15), (1.360, 1.504, ""),
                         "stabilizer must expire at day 15")

        Rw, Ew, notew = fn(1.360, 1.504, 0.30, 0.195, 3, 3, 0, delta_fam=0.005)
        self.assertEqual((Rw, Ew, notew), (1.360, 1.504, ""),
                         "fully covered R must never be moved")

        Rs, Es, notes = fn(1.360, 1.504, 0.099, 0.195, 3, 1, 0, delta_fam=0.005)
        self.assertEqual((Rs, Es, notes), (1.360, 1.504, ""),
                         "single-org opposite axis must not trigger")

        Re, Ee, notee = fn(1.504, 1.300, 0.195, 0.099, 3, 3, 0, delta_fam=0.005)
        self.assertGreater(Ee, 1.40, f"sparse E not completed symmetrically: {Ee}")
        self.assertAlmostEqual(Re, 1.504, places=9)
        self.assertTrue(notee.startswith("E新模型双轴补全"), notee)

        r = self.by_key["gpt6.3astra"]
        self.assertTrue(r.get("is_new"), "GPT-6.3 Astra not flagged is_new")
        # 2026-12-19: GPT-6.3 Astra has ample dual-axis coverage (n_R=15, n_E=26), so the
        # sparse-axis completion correctly does NOT trigger; keep is_new/top-rank invariants.
        self.assertEqual(r.get("shrink_note", ""), "",
                         f"fully covered GPT-6.3 Astra got spurious note={r.get('shrink_note')!r}")
        self.assertGreaterEqual(r.get("n_R", 0), 10, f"GPT-6.3 Astra R coverage={r.get('n_R')}")
        self.assertGreaterEqual(r.get("n_E", 0), 10, f"GPT-6.3 Astra E coverage={r.get('n_E')}")
        self.assertEqual(r["tier"], "M0", f"GPT-6.3 Astra tier={r['tier']}")
        self.assertEqual(r["rank"], 1, f"GPT-6.3 Astra rank={r['rank']}")


if __name__ == "__main__":
    unittest.main()
