# -*- coding: utf-8 -*-
"""
Regression & Invariant Test Suite for llm-benchmark-plane (R/E v2.3+)
Run: python3 -m unittest discover -s tests -v
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = BASE / "scripts"
OUT = BASE / "out"

VERTICAL_BANNED = {
    "legal_bench", "legal_research", "tax_agent_bench", "fabv2-1",
    "hlab", "medcode", "medscribe", "public-benefits-bench", "cyber",
    "emb-v1-1", "aa_automation",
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
        anc = self.by_key["deepseekv4.1flash1017"]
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
        for pool, wk, fam_lim in (("R", "w_R", {"aa": 0.455}), ("E", "w_E", {"vals": 0.725, "aa": 0.155})):
            ws = self.meta[wk]
            self.assertAlmostEqual(sum(ws.values()), 1.0, delta=0.005)
            for s, w in ws.items():
                self.assertLessEqual(w, 0.255, f"[{pool}] {s} exceeds 25% single cap: {w}")
            for fam, lim in fam_lim.items():
                fsum = sum(w for s, w in ws.items() if publisher_of(s) == fam)
                self.assertLessEqual(fsum, lim, f"[{pool}] family {fam} exceeds cap {lim}: {fsum}")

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
        self.assertEqual(hy4p["tier"], "M2")
        self.assertLess(float(hy4p["R"]), 1.15)
        # Kimi-K3 must stay M2 (not anomalously M3/M4)
        kk3 = self.by_key["kimik3"]
        self.assertEqual(kk3["tier"], "M2")
        self.assertGreaterEqual(float(kk3["E"]), 0.58)
        # Muse Spark 1.2 must be M4
        ms12 = self.by_key["musespark1.2"]
        self.assertEqual(ms12["tier"], "M4")
        # Thinking effort separation preserved
        self.assertGreaterEqual(self.meta["non_default_effort"], 4)

    # 9. HTML visualization invariants (M3 cutoff line present, no hover-dimming of other points)
    def test_09_html_svg_and_readme_invariants(self):
        html = (OUT / "benchmark_re.html").read_text(encoding="utf-8")
        self.assertIn("M3 截止", html)
        self.assertIn("t-M4", html)
        self.assertNotIn("opacity: 0.12", html)
        self.assertNotIn("逐档瀑布判定", html)
        svg = (OUT / "benchmark_re.svg").read_text(encoding="utf-8")
        self.assertTrue(svg.startswith("<svg ") and svg.endswith("</svg>"))
        self.assertIn("M3 截止", svg)
        self.assertIn('M4: "#94a3b8"', html)
        self.assertNotIn('M4: "#dc2626"', html)
        self.assertTrue((BASE / ".github/workflows/pages.yml").exists())
        readme = (BASE / "README.md").read_text(encoding="utf-8")
        self.assertIn("out/benchmark_re.svg", readme)
        self.assertIn("https://zer0-auto.github.io/llm-benchmark-plane/", readme)
        self.assertIn("### M0 / M1 速查表", readme)


if __name__ == "__main__":
    unittest.main()
