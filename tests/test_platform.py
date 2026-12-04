"""End-to-end run on a small synthetic warehouse, including the web API."""

import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from helpers import cfg

from churn_platform import export, pipeline, policy, server, synthetic, warehouse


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
        cls.web = server.Server(("127.0.0.1", 0), server.make_handler(cls.platform))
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

    def test_acquisition_context_links_adult_accounts_only(self):
        graph = self.platform.graph
        for score in self.platform.scores.values():
            relations = {e["relation"] for e in graph.out_edges(f"account:{score['user_id']}")}
            linked = {"ACQUIRED_THROUGH", "USES_DEVICE"} <= relations
            self.assertEqual(linked, score["adult"])
        campaign = graph.of_type("campaign")[0]["id"]
        self.assertEqual({e["relation"] for e in graph.out_edges(campaign)}, {"RUNS_ON", "FEATURES"})
        acquisition = json.loads(self.get("/api/overview"))["acquisition"]
        self.assertEqual(sum(c["accounts"] for c in acquisition["by_channel"]),
                         sum(n for _, n in acquisition["devices"]))

    def test_acquisition_economics_and_attribution_reconcile(self):
        acquisition = json.loads(self.get("/api/overview"))["acquisition"]
        accounts = sum(c["acquired"] for c in acquisition["by_channel"])
        self.assertEqual(accounts, acquisition["funnel_total"]["acquired"])
        for channel in acquisition["by_channel"]:
            if channel["spend"]:
                self.assertAlmostEqual(channel["cac"], channel["spend"] / channel["acquired"])
                self.assertLess(channel["cost_per_install"], channel["cost_per_registration"])
            else:
                self.assertIsNone(channel["cac"])
        for model in ("first", "last", "linear"):  # every account gives exactly one unit of credit
            self.assertAlmostEqual(sum(c[model] for c in acquisition["attribution"]), accounts)
        kpis = json.loads(self.get("/api/overview"))["retention_kpis"]
        self.assertEqual({s["segment"] for s in kpis["segments"]}, {"sports_led", "long_tenure_light", "other"})

    def test_strategy_scale_weights_reproduce_the_reference_sizes(self):
        plan = json.loads(self.get("/api/strategy"))
        sc = plan["scale"]
        self.assertAlmostEqual(sc["paid_sample"] * sc["paid_weight"], sc["paid_reference"]["value"], delta=1)
        self.assertAlmostEqual(sc["free_sample"] * sc["free_weight"], sc["free_reference"]["value"], delta=1)
        self.assertEqual(sum(sc["billing_mix"].values()), 100)
        self.assertGreater(sc["paid_revenue_12m_cr"], 0)
        for key in ("facts", "partnerships", "reviews", "research"):
            self.assertTrue(plan["market"][key])
        self.assertTrue(all(f["source"] and f["url"] for f in plan["market"]["facts"]))

    def test_content_economics_gives_every_title_a_decision(self):
        content = json.loads(self.get("/api/strategy"))["content"]
        ids = [t["id"] for t in content["titles"]]
        self.assertEqual(len(ids), len(set(ids)))
        for item in content["titles"]:
            self.assertTrue(item["recommendation"] and item["why"])
            self.assertAlmostEqual(item["contribution_cr"], max(item["hold_contribution_cr"], item["pull_contribution_cr"]))
            if item["upcoming"]:
                self.assertIn(item["recommendation"], ("Plan the launch", "Plan the spike"))
            if not item["aired_in_window"]:
                self.assertEqual(item["charged_cost_cr"], 0.0)
            if item["too_early"] and not item["upcoming"]:
                self.assertEqual(item["recommendation"], "Too early to judge")
        shares = sum(t["signup_share"] for t in content["titles"])
        self.assertLessEqual(shares, 1.0 + 1e-9)

    def test_monetisation_and_channel_values_are_consistent(self):
        plan = json.loads(self.get("/api/strategy"))
        m = plan["monetisation"]
        self.assertAlmostEqual(sum(s["share"] for s in m["segments"]), 1.0, places=6)
        self.assertEqual([d["decile"] for d in m["deciles"]], list(range(1, 11)))
        self.assertGreaterEqual(m["deciles"][0]["mean_p"], m["deciles"][-1]["mean_p"])
        self.assertGreater(m["avod_monthly_per_active"], 0)
        for group in plan["ltv"]["by_plan"]:
            self.assertGreaterEqual(group["ltv36"], group["ltv12"])
        for channel in plan["acquisition_value"]:
            self.assertAlmostEqual(channel["value"], channel["realised"] + channel["expected"])
            if channel["cac"]:
                self.assertAlmostEqual(channel["ltv_cac"], channel["value"] / channel["cac"])

    def test_free_panel_upgrades_only_once_and_after_first_month(self):
        db = sqlite3.connect(str(self.db))
        twice = db.execute("SELECT COUNT(*) FROM (SELECT user_id FROM free_month WHERE upgraded = 1 GROUP BY user_id HAVING COUNT(*) > 1)").fetchone()[0]
        hooks = db.execute("SELECT COUNT(*) FROM free_month WHERE upgraded = 1 AND (upgrade_plan IS NULL OR upgrade_hook IS NULL)").fetchone()[0]
        db.close()
        self.assertEqual((twice, hooks), (0, 0))

    def test_payment_warnings_only_for_card_and_upi_and_raise_failures(self):
        db = sqlite3.connect(str(self.db))
        mandates = {r[0] for r in db.execute("""SELECT DISTINCT p.mandate_type FROM subscription_event e
            JOIN subscription_period p ON p.user_id = e.user_id AND e.event_date BETWEEN p.start_date AND p.end_date
            WHERE e.event_type IN ('card_expiring', 'mandate_paused')""")}
        rate = lambda flagged: db.execute(f"""SELECT AVG(EXISTS (SELECT 1 FROM subscription_event f WHERE f.user_id = p.user_id
                AND f.event_type = 'payment_failed' AND f.event_date = p.end_date))
            FROM subscription_period p WHERE p.mandate_type IN ('card', 'upi_autopay') AND p.end_date <= ?
            AND {'' if flagged else 'NOT'} EXISTS (SELECT 1 FROM subscription_event w WHERE w.user_id = p.user_id
                AND w.event_type IN ('card_expiring', 'mandate_paused') AND w.event_date BETWEEN p.start_date AND p.end_date)""",
            (cfg.day(self.config["dataset"]["data_through"]),)).fetchone()[0]
        flagged, unflagged = rate(True), rate(False)
        db.close()
        self.assertLessEqual(mandates, {"card", "upi_autopay"})
        self.assertGreater(flagged, 2 * unflagged)

    def test_partner_billed_accounts_come_through_partner_channels(self):
        db = sqlite3.connect(str(self.db))
        partners = {r[0] for r in db.execute("""SELECT x.channel FROM account_context x
            JOIN dim_account a USING (user_id) WHERE a.billing_owner != 'direct'""")}
        db.close()
        self.assertEqual(partners, {"telco", "aggregator", "partner_bundle"})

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
        for path in ("/api/overview", "/api/accounts", "/api/models", "/api/experiments", "/api/dashboard",
                     "/api/cockpit", "/api/predict",
                     "/api/customers", "/api/tour", f"/api/account/{user}", f"/api/exposure/{content}",
                     f"/api/network/{content}", "/style.css", *(f"/{name}" for name in server.SCRIPTS)):
            self.assertTrue(self.get(path), path)
        page = self.get("/").decode()
        for name in server.SCRIPTS:
            self.assertIn(f'src="/{name}"', page)

    def test_cockpit_figures_agree_with_the_warehouse(self):
        cockpit = json.loads(self.get("/api/cockpit"))
        users, activity, complaints = cockpit["users"], cockpit["activity"], cockpit["complaints"]
        self.assertEqual(users["current"], len(self.platform.scores))
        self.assertEqual(users["monthly"][-1]["paying"], users["current"])
        self.assertIsNone(users["monthly"][-1]["lapsed"])  # grace period has not passed
        for key in ("by_plan", "by_billing", "by_region", "by_language", "by_tenure"):
            self.assertEqual(sum(count for _, count in users[key]), users["current"], key)
        self.assertEqual(activity["adult_subscribers"], users["current"] - users["child_profiles"])
        self.assertEqual(sum(count for _, count in activity["recency"]), activity["adult_subscribers"])
        as_of = self.platform.as_of
        db = warehouse.connect(self.db, read_only=True)
        viewers, hours = db.execute("""SELECT COUNT(DISTINCT p.user_id), SUM(minutes) / 60 FROM play_session p
            JOIN dim_account a ON a.user_id = p.user_id WHERE adult_flag = 1 AND play_date > ? AND play_date <= ?""",
            (as_of - 7, as_of)).fetchone()
        open_now = db.execute("""SELECT COUNT(*) FROM support_ticket WHERE opened_date <= ?
            AND (resolved_date IS NULL OR resolved_date > ?)""", (as_of, as_of)).fetchone()[0]
        db.close()
        self.assertEqual(activity["weeks"][-1]["viewers"], viewers)
        self.assertEqual(activity["weeks"][-1]["hours"], round(hours))
        self.assertEqual(complaints["open"], open_now)
        self.assertEqual(sum(count for _, count in complaints["open_by_category"]), open_now)

    def test_predictive_figures_agree_with_the_scores(self):
        data = json.loads(self.get("/api/predict"))
        scored = [s for s in self.platform.scores.values() if s["status"] == "scored"]
        flagged = [s for s in scored if s["reason_groups"]]
        self.assertEqual(len(data["points"]), len(scored))
        self.assertEqual(sum(w["due"] for w in data["weeks"]), len(scored))
        self.assertEqual(sum(c["accounts"] for c in data["heat"]), len(scored))
        self.assertEqual(sum(n for _, _, n in data["flow"]["reason_action"]),
                         sum(len(s["reason_groups"]) for s in flagged))
        for item in data["feed"]:
            score = self.platform.scores[item["user_id"]]
            self.assertTrue(score["adult"])
            self.assertEqual(item["reasons"], score["reason_groups"])

    def test_static_export_answers_every_linked_page(self):
        out = Path(self.tmp.name) / "public"
        self.assets.mkdir(exist_ok=True)
        (self.assets / "logo.png").write_bytes(b"private")
        self.addCleanup(lambda: [p.unlink() for p in self.assets.iterdir()])
        export.export(self.platform, out)
        export.export(self.platform, out)  # replacing an earlier export is allowed
        read = lambda route: json.loads((out / "data" / export.data_name(route)).read_text())
        self.assertIn("data-static", (out / "index.html").read_text())
        for name, _ in server.STATIC.values():
            self.assertTrue((out / name).is_file(), name)
        self.assertEqual(read("assets"), {})
        self.assertFalse(list(out.rglob("*.png")))
        self.assertTrue(read("cockpit")["users"]["current"])
        linked = {c["user_id"] for c in read("customers")["customers"]}
        linked |= {item["user_id"] for item in read("predict")["feed"]}
        linked |= {t["user_id"] for t in read("tour")}
        for item in read("content"):
            linked |= {a["user_id"] for a in read(f"exposure/{item['id']}")["top_accounts"]}
            linked |= {f["user_id"] for f in read(f"network/{item['id']}")["followers"]}
        for user in linked:
            self.assertEqual(read(f"account/{user}")["score"]["user_id"], user)

    def test_export_never_deletes_a_folder_it_did_not_make(self):
        other = Path(self.tmp.name) / "keep"
        other.mkdir(exist_ok=True)
        (other / "notes.txt").write_text("mine")
        with self.assertRaises(RuntimeError):
            export.export(self.platform, other)
        self.assertEqual((other / "notes.txt").read_text(), "mine")

    def test_hosting_settings_match_the_export(self):
        settings = json.loads((cfg.ROOT / "vercel.json").read_text())
        self.assertIn(f"--out {settings['outputDirectory']}", settings["buildCommand"])
        self.assertIn(f"{settings['outputDirectory']}/", (cfg.ROOT / ".gitignore").read_text().splitlines())

    def test_many_requests_at_once_all_succeed(self):
        results, paths = [], ["/", "/style.css", *(f"/{n}" for n in server.SCRIPTS)] * 5
        workers = [threading.Thread(target=lambda p=p: results.append(len(self.get(p)))) for p in paths]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        self.assertEqual(len(results), len(paths))

    def test_value_at_risk_and_activity(self):
        prices = {p["plan_id"]: p["price"] for p in self.config["plans"]}
        for score in self.platform.scores.values():
            if score["status"] == "scored":
                expected = min(1.0, score["p_voluntary"] + score["p_involuntary"]) * prices[score["plan_id"]]
                self.assertAlmostEqual(score["value_at_risk"], expected, delta=0.25)
            else:
                self.assertIsNone(score["value_at_risk"])
            self.assertEqual(len(score["activity"]), 12 if score["adult"] else 0)

    def test_dashboard_figures_agree_with_the_scores(self):
        data = json.loads(self.get("/api/dashboard"))
        scored = [s for s in self.platform.scores.values() if s["status"] == "scored"]
        figures = data["summary"]
        self.assertEqual(sum(b["accounts"] for b in figures["risk_bands"]), len(scored))
        self.assertEqual(figures["value_at_risk"], round(sum(s["value_at_risk"] for s in scored)))
        self.assertTrue(0 <= figures["top_decile_share"] <= 1)
        self.assertTrue(data["insights"])
        for item in data["insights"]:
            self.assertTrue(item["title"] and item["evidence"] and item["step"] and item["link"].startswith("#"))

    def test_queue_is_ordered_and_never_lists_children(self):
        queue = self.platform.customers(limit=10000)["customers"]
        values = [c["value_at_risk"] or 0 for c in queue]
        self.assertEqual(values, sorted(values, reverse=True))
        for item in queue:
            self.assertTrue(self.platform.scores[item["user_id"]]["adult"])
        for item in self.platform.customers(reason="payment")["customers"]:
            self.assertIn("payment", item["reason_groups"])

    def test_walkthrough_examples_are_ones_to_act_on(self):
        for item in self.platform.tour():
            score = self.platform.scores[item["user_id"]]
            self.assertTrue(score["execute"] and score["adult"])
            self.assertEqual(score["recommended_action"], item["action"])

    def test_network_never_offers_the_title_itself(self):
        content = self.platform.content()[0]
        network = self.platform.network(content["id"])
        self.assertEqual(network["total"], content["followers"])
        ids = [f["user_id"] for f in network["followers"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), min(90, network["total"] - max(0, network["flagged"] - 36)))
        self.assertNotIn(content["title"], [f["alternative"] for f in network["followers"]])
        self.assertIsNone(self.platform.network("account:nobody"))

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
