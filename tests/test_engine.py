"""End-to-end automated test suite for Living World Engine."""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import numpy as np

from living_world_engine.database import WORLD_DB_TABLES
from living_world_engine.gev_choice import MultiAgentGEVSelector, adapt_agent_weights, sample_frechet_black_swan
from living_world_engine.models import load_worldpack
from living_world_engine.simulator import run_multiverse, run_world

REPO_ROOT = Path(__file__).resolve().parents[1]
PACK_AETHERIA = REPO_ROOT / "worldpacks" / "aetheria_realms"
PACK_FANFIC = REPO_ROOT / "worldpacks" / "fanfic_academy_template"


class TestLivingWorldEngine(unittest.TestCase):
    def test_01_gev_math_and_determinism(self) -> None:
        sel = MultiAgentGEVSelector({"n1": ["a", "b"], "n2": ["c"]}, {"n1": 0.55, "n2": 0.85})
        probs = sel.choice_probabilities({"a": 1.2, "b": 0.8, "c": 1.0})
        self.assertAlmostEqual(sum(probs.values()), 1.0, places=6)
        w2 = adapt_agent_weights({"ally": 0.5, "war": 0.5}, {"ally": 1.0, "war": -0.5}, reward=0.8)
        self.assertGreater(w2["ally"], 0.5)
        self.assertLess(w2["war"], 0.5)
        self.assertEqual(
            sample_frechet_black_swan(np.random.default_rng(77), xi=0.36, threshold=6.4),
            sample_frechet_black_swan(np.random.default_rng(77), xi=0.36, threshold=6.4),
        )

    def test_02_worldpack_validation_both_demos(self) -> None:
        p1 = load_worldpack(PACK_AETHERIA)
        p2 = load_worldpack(PACK_FANFIC)
        self.assertEqual(p1.meta.pack_id, "aetheria_realms")
        self.assertEqual(p2.meta.pack_id, "fanfic_academy_template")
        self.assertGreaterEqual(len(p1.realms), 6)
        self.assertGreaterEqual(len(p2.actors), 4)

    def test_03_single_run_sqlite_9tables_and_guardrails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = run_world(PACK_AETHERIA, fate_mode="canon_anchored", ticks=160, seed=42, out_root=tmp)
            self.assertEqual(res["firewall_hits"], 0)
            self.assertGreater(res["event_rows"], 60)
            self.assertGreaterEqual(res["coalition_count"], 1)
            self.assertGreaterEqual(res["fuses_fired"], 2)
            self.assertGreaterEqual(res["emergent_gods"], 1)
            self.assertGreaterEqual(res["living_friends"], 1)

            conn = sqlite3.connect(res["sqlite_path"])
            try:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                for tbl in WORLD_DB_TABLES:
                    self.assertIn(tbl, tables)
                zenith = conn.execute("SELECT discovered FROM realms WHERE id='RLM-06-ZENITH'").fetchone()
                self.assertEqual(zenith, (1,))
                for (pay_s,) in conn.execute("SELECT payload FROM pantheon_faiths WHERE tier='cosmic_ceiling'").fetchall():
                    self.assertFalse(json.loads(pay_s).get("direct_appearance"))
            finally:
                conn.close()

    def test_04_same_seed_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            r1 = run_world(PACK_AETHERIA, fate_mode="ruthless_free", ticks=100, seed=999, out_root=Path(tmp) / "a")
            r2 = run_world(PACK_AETHERIA, fate_mode="ruthless_free", ticks=100, seed=999, out_root=Path(tmp) / "b")
            self.assertEqual(r1["event_rows"], r2["event_rows"])
            self.assertEqual(r1["black_swans"], r2["black_swans"])
            self.assertEqual(r1["causal_backbites"], r2["causal_backbites"])

    def test_05_multiverse_fanfic_template_parallel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mv = run_multiverse(PACK_FANFIC, ticks=120, n_runs=4, base_seed=501, out_root=tmp)
            self.assertEqual(mv["runs"], 4)
            self.assertTrue(Path(mv["compare_md"]).is_file())
            self.assertTrue(Path(mv["summary_json"]).is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
