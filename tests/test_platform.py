"""End-to-end run on a small synthetic warehouse, including the web API."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from helpers import cfg

from churn_platform import pipeline, policy, server, synthetic, warehouse


class PlatformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.config = cfg.load()
        cls.db = Path(cls.tmp.name) / "platform.db"
        cls.scores = Path(cls.tmp.name) / "scores.jsonl"
        synthetic.generate(cls.db, cls.config, accounts=1500)
        cls.summary = pipeline.run(cls.db, cls.config, cls.scores, log=lambda _: None)
        cls.assets = Path(cls.tmp.name) / "assets"
        cls.platform = server.Platform(cls.db, cls.assets)
        cls.web = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(cls.platform))
        threading.Thread(target=cls.web.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.web.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.web.shutdown()
        cls.web.server_close()
        cls.tmp.cleanup()

    def get(self, path, headers=None):
        request = urllib.request.Request(self.base + path, headers=headers or {})
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.read()

    def test_scores_follow_the_output_contract(self):
        rows = [json.loads(line) for line in self.scores.read_text().splitlines()]
        self.assertEqual(len(rows), self.summary["scored"])
        self.assertGreater(len(rows), 0)
        for row in rows:
            self.assertTrue(0 <= row["p_voluntary"] <= 1)
            self.assertTrue(0 <= row["p_involuntary"] <= 1)
            self.assertIsNone(row["expected_incremental_value_inr"])

    def test_holdout_children_and_opt_outs_are_never_executed(self):
        db = warehouse.connect(self.db, read_only=True)
        accounts = {r["user_id"]: r for r in db.execute("SELECT * FROM dim_account")}
        db.close()
        for user, score in self.platform.scores.items():
            if not score["execute"]:
                continue
            self.assertFalse(policy.in_global_holdout(self.config, user))
            self.assertTrue(accounts[user]["adult_flag"])
            kind = self.config["ontology"]["actions"][score["recommended_action"]]["kind"]
            if kind in ("message", "offer"):
                self.assertTrue(accounts[user]["consent_marketing"])

    def test_holdout_was_never_in_the_historical_test(self):
        db = warehouse.connect(self.db, read_only=True)
        rows = list(db.execute(
            """SELECT DISTINCT t.user_id, a.adult_flag, a.consent_marketing FROM treatment_log t
               JOIN dim_account a USING (user_id) WHERE t.policy_version = ?""", (pipeline.EXPERIMENT_VERSION,)))
        db.close()
        self.assertTrue(rows)
        for user, adult, consent in rows:
            self.assertFalse(policy.in_global_holdout(self.config, user))
            self.assertTrue(adult and consent)

    def test_partner_and_cancel_pending_accounts_have_no_risk_score(self):
        for score in self.platform.scores.values():
            if score["status"] != "scored":
                self.assertIsNone(score["p_voluntary"])
            if score["status"] == "cancel_pending":
                self.assertIn(score["recommended_action"], ("save_flow", None))

    def test_child_profiles_are_not_profiled(self):
        children = [s for s in self.platform.scores.values() if not s["adult"]]
        self.assertTrue(children)
        for score in children:
            self.assertEqual((score["status"], score["signals"], score["drivers"], score["bridge"]),
                             ("child_profile", [], [], None))
            relations = {e["relation"] for e in self.platform.graph.out_edges(f"account:{score['user_id']}")}
            self.assertEqual(relations, {"SUBSCRIBES_TO", "PAYS_WITH", "BILLED_BY"})

    def test_backtest_compares_models_with_and_without_the_graph(self):
        report = json.loads(self.get("/api/models"))
        for result in report["targets"].values():
            rows = result["graph_comparison"]
            self.assertEqual([r["window"] for r in rows], list(result["windows"]))
            for row in rows:
                self.assertAlmostEqual(row["difference"], row["with_graph"] - row["without_graph"])
                self.assertLessEqual(row["low"], row["high"])

    def test_only_listed_local_images_are_served(self):
        self.assertEqual(json.loads(self.get("/api/assets")), {})
        self.assets.mkdir(exist_ok=True)
        self.addCleanup(lambda: [p.unlink() for p in self.assets.iterdir()])
        (self.assets / "logo.png").write_bytes(b"\x89PNG test")
        (self.assets / "notes.txt").write_text("private")
        (self.assets / "bad.svg").write_text("<svg/>")
        (self.assets / "link.png").symlink_to(self.assets / "notes.txt")
        self.assertEqual(json.loads(self.get("/api/assets")), {"logo": "logo.png"})
        self.assertEqual(self.get("/assets/logo.png"), b"\x89PNG test")
        for name in ("notes.txt", "bad.svg", "link.png", "../platform.db", "%2e%2e/platform.db"):
            with self.assertRaises(urllib.error.HTTPError, msg=name) as caught:
                self.get(f"/assets/{name}")
            self.assertEqual(caught.exception.code, 404, name)
            caught.exception.close()

    def test_brand_assets_are_ignored_by_git(self):
        ignored = (cfg.ROOT / ".gitignore").read_text().splitlines()
        self.assertIn(f"{cfg.ASSETS_DIR.name}/", ignored)

    def test_pages_and_api(self):
        self.assertIn(b"All subscribers, viewing and results are made up", self.get("/"))
        user = next(iter(self.platform.scores))
        content = json.loads(self.get("/api/content"))[0]["id"]
        for path in ("/api/overview", "/api/accounts", "/api/models", "/api/experiments",
                     f"/api/account/{user}", f"/api/exposure/{content}", "/app.js", "/style.css"):
            self.assertTrue(self.get(path), path)

    def test_unknown_paths_and_foreign_hosts_are_refused(self):
        for path, headers, status in (("/api/account/nobody", None, 404), ("/../config/churn.json", None, 404),
                                      ("/api/overview", {"Host": "evil.example"}, 403)):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.get(path, headers)
            self.assertEqual(caught.exception.code, status, path)
            caught.exception.close()

    def test_generator_is_reproducible(self):
        other = Path(self.tmp.name) / "again.db"
        first = synthetic.generate(other, self.config, accounts=100)
        a = warehouse.connect(other)
        snapshot = list(map(tuple, a.execute("SELECT * FROM play_session")))
        a.close()
        self.assertEqual(synthetic.generate(other, self.config, accounts=100), first)
        b = warehouse.connect(other)
        self.assertEqual(list(map(tuple, b.execute("SELECT * FROM play_session"))), snapshot)
        b.close()

    def test_failed_quality_gate_stops_scoring(self):
        broken = Path(self.tmp.name) / "broken.db"
        scores = Path(self.tmp.name) / "broken.jsonl"
        synthetic.generate(broken, self.config, accounts=100)
        db = warehouse.connect(broken)
        db.execute("UPDATE play_session SET ingested_at = ingested_at - 5")
        db.commit()
        db.close()
        scores.write_text("stale\n")
        with self.assertRaisesRegex(RuntimeError, "Freshness"):
            pipeline.run(broken, self.config, scores, log=lambda _: None)
        self.assertFalse(scores.exists())
        with self.assertRaises(RuntimeError):
            server.Platform(broken)


if __name__ == "__main__":
    unittest.main()
