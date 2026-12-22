# -*- coding: utf-8 -*-
"""
TDD Contract & Alignment Test Suite for llm-benchmark-plane Free Channel Generator
Run: python3 -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = BASE / "scripts"
OUT = BASE / "out"
sys.path.insert(0, str(SCRIPTS))


class TestFreeChannels(unittest.TestCase):
    def test_01_providers_meta_valid(self):
        meta_path = BASE / "providers_meta.json"
        self.assertTrue(meta_path.exists(), "providers_meta.json missing")
        with open(meta_path, encoding="utf-8") as f:
            pm = json.load(f)
        self.assertGreaterEqual(len(pm), 6)
        self.assertNotIn("groq", pm, "Banned provider groq must not be enabled in providers_meta.json")
        for pid, cfg in pm.items():
            for req in ("base_url", "api_format", "auth_env_hint", "probe_policy", "quota", "last_verified"):
                self.assertIn(req, cfg, f"Provider {pid} missing required field {req}")
            self.assertTrue(cfg["base_url"].startswith("https://"), f"Invalid base_url for {pid}")
            self.assertNotIn("api_key", cfg, f"Secret field api_key must never exist in {pid}")

    def test_02_contract_schema_and_metadata(self):
        fc_path = OUT / "free_channels.json"
        self.assertTrue(fc_path.exists(), "out/free_channels.json not generated")
        with open(fc_path, encoding="utf-8") as f:
            fc = json.load(f)
        self.assertEqual(fc.get("schema_version"), "1.0")
        for key in ("generated_at", "benchmark_ref", "providers", "source_status", "summary", "entries"):
            self.assertIn(key, fc, f"Missing top-level contract field: {key}")
        self.assertGreater(len(fc["entries"]), 5, "Expected >5 benchmark-matched free channel entries")

    def test_03_zero_secrets_and_latency_delegated_to_atf(self):
        with open(OUT / "free_channels.json", encoding="utf-8") as f:
            raw_text = f.read()
            fc = json.loads(raw_text)
        for bad_tok in ("sk-", "nvapi-", "Bearer "):
            self.assertNotIn(bad_tok, raw_text, f"Potential secret token '{bad_tok}' leaked!")
        for e in fc["entries"]:
            self.assertIsNone(e.get("latency"), f"Entry {e['provider']}/{e['model_id']} must leave latency=None for ATF local probing")
            for req in ("provider", "model_id", "plane_key", "display_name", "tier", "capacity", "capacity_reason", "upstream_sources"):
                self.assertIn(req, e, f"Entry missing required contract field: {req}")

    def test_04_benchmark_tier_exact_alignment(self):
        with open(OUT / "benchmark_re.json", encoding="utf-8") as f:
            bm = json.load(f)
        bm_by_key = {r["key"]: r for r in bm["rows"]}
        with open(OUT / "free_channels.json", encoding="utf-8") as f:
            fc = json.load(f)
        self.assertEqual(fc["benchmark_ref"]["cuts"], bm["meta"]["cuts"])
        for e in fc["entries"]:
            pk = e["plane_key"]
            self.assertIn(pk, bm_by_key, f"Matched plane_key {pk} not found in benchmark_re.json")
            br = bm_by_key[pk]
            self.assertEqual(e["tier"], br["tier"], f"Tier drift for {pk}: {e['tier']} vs {br['tier']}")
            self.assertEqual(e["S_plan"], br["S_plan"])
            self.assertEqual(e["S_exec"], br["S_exec"])
            self.assertEqual(e["E"], br["E"])

    def test_05_capacity_classification_rules(self):
        import fetch_free_channels as ffc
        pm = ffc.load_providers_meta()
        self.assertEqual(ffc.classify_capacity("nvidia", 64000, pm)[0], "burst")
        self.assertEqual(ffc.classify_capacity("navy", 256000, pm)[0], "burst")
        self.assertEqual(ffc.classify_capacity("openrouter", 256000, pm)[0], "burst")
        self.assertEqual(ffc.classify_capacity("ovh", 256000, pm)[0], "burst")
        self.assertEqual(ffc.classify_capacity("nvidia", 262144, pm)[0], "task")
        self.assertEqual(ffc.classify_capacity("nvidia", None, pm)[0], "task")
        # opencode 官方未公布数值（留空 => 保守归 burst）
        self.assertEqual(ffc.classify_capacity("opencode", 200000, pm)[0], "burst")

    def test_06_no_false_model_matching(self):
        import fetch_free_channels as ffc
        with open(OUT / "benchmark_re.json", encoding="utf-8") as f:
            bm = json.load(f)
        plane = {r["key"]: r for r in bm["rows"] if r["effort"] == "default"}

        m1, _ = ffc.match_benchmark("moonshotai/kimi-k3.1-pro", "Kimi K3.1 Pro", plane)
        self.assertIsNotNone(m1)
        self.assertEqual(m1["key"], "kimik3.1pro")

        m2, _ = ffc.match_benchmark("deepseek-ai/deepseek-v4.1-flash", "DeepSeek V4.1 Flash", plane)
        self.assertIsNotNone(m2)
        self.assertEqual(m2["key"], "deepseekv4.1flash")

        m3, _ = ffc.match_benchmark("z-ai/glm-5.3-flash", "GLM-5.3-Flash", plane)
        self.assertIsNotNone(m3)
        self.assertEqual(m3["key"], "glm5.3flash")

        m4, _ = ffc.match_benchmark("nvidia/nemotron-3.5-super-vl-120b-a12b", "Nemotron 3.5 Super VL", plane)
        self.assertIsNotNone(m4)
        self.assertEqual(m4["key"], "nemotron3.5supervl")

        m5, _ = ffc.match_benchmark("acme/totally-unknown-mini-7b", "Unknown Mini 7B", plane)
        self.assertIsNone(m5)

    def test_07_dedup_ordering_and_csv_output(self):
        with open(OUT / "free_channels.json", encoding="utf-8") as f:
            fc = json.load(f)
        seen = set()
        tier_rank = {"M0": 0, "M1": 1, "M2": 2, "M3": 3, "M4": 4, "仅R": 5}
        prev_rank = -1
        for e in fc["entries"]:
            pair = (e["provider"], e["model_id"].lower())
            self.assertNotIn(pair, seen, f"Duplicate entry: {pair}")
            seen.add(pair)
            self.assertNotEqual(e["provider"], "groq")
            tr = tier_rank.get(e["tier"], 9)
            self.assertGreaterEqual(tr, prev_rank, "Entries must be sorted by tier M0->M4")
            prev_rank = tr
        self.assertTrue((OUT / "free_channels.csv").exists(), "out/free_channels.csv missing")


    def test_08_multi_provider_scale_and_account_channels(self):
        with open(OUT / "free_channels.json", encoding="utf-8") as f:
            fc = json.load(f)
        self.assertGreaterEqual(len(fc["providers"]), 30, f"Too few providers covered: {len(fc['providers'])}")
        for must_have in ("nvidia", "modelscope", "huggingface", "chutes", "sambanova", "google-ai-studio", "alibaba-model-studio"):
            self.assertIn(must_have, fc["providers"], f"Missing key free-account provider: {must_have}")
        self.assertEqual(fc["providers"]["modelscope"]["probe_policy"], "skip_credit_burn")
        self.assertGreaterEqual(fc["summary"]["matched_count"], 70, f"Too few matched entries: {fc['summary']['matched_count']}")
        self.assertGreaterEqual(fc["summary"]["by_tier"].get("M1", 0), 6, "Expected >=6 M1 free channel entries")

if __name__ == "__main__":
    unittest.main()
