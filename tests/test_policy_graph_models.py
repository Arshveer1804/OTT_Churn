import random
import unittest

from helpers import cfg, empty_warehouse

from churn_platform import features, graph, models, pipeline, policy, synthetic

CONFIG = cfg.load()
USERS = [f"u{i:06d}" for i in range(4000)]


def account(user_id, **changes):
    base = {"user_id": user_id, "adult_flag": 1, "consent_marketing": 1,
            "messages_last_7_days": 0, "billing_complaint_open": False}
    base.update(changes)
    return base


def targetable():
    """A user outside the holdout who lands in the treatment arm of the bridge."""
    return next(u for u in USERS if not policy.in_global_holdout(CONFIG, u)
                and policy.campaign_arm(CONFIG, u, "content_bridge") == "treatment")


class PolicyTest(unittest.TestCase):
    def test_holdout_share_and_stability(self):
        first = [policy.in_global_holdout(CONFIG, u) for u in USERS]
        self.assertEqual(first, [policy.in_global_holdout(cfg.load(), u) for u in USERS])
        self.assertAlmostEqual(sum(first) / len(first), 0.10, delta=0.015)

    def test_holdout_never_receives_an_action(self):
        every_reason = list(CONFIG["ontology"]["reasons"])
        for user in (u for u in USERS if policy.in_global_holdout(CONFIG, u)):
            for pending in (False, True):
                result = policy.decide(CONFIG, account(user), every_reason, pending, True)
                self.assertEqual((result["arm"], result["action"], result["execute"]),
                                 ("global_holdout", None, False))

    def test_control_arm_is_not_executed(self):
        user = next(u for u in USERS if not policy.in_global_holdout(CONFIG, u)
                    and policy.campaign_arm(CONFIG, u, "content_bridge") == "control")
        result = policy.decide(CONFIG, account(user), ["content_ended"], has_bridge=True)
        self.assertEqual((result["action"], result["execute"]), ("content_bridge", False))

    def test_opted_out_children_and_limits_get_no_message(self):
        user = targetable()
        cases = {"consent": {"consent_marketing": 0}, "adults_only": {"adult_flag": 0},
                 "contact_limit": {"messages_last_7_days": 2}, "no_open_complaint": {"billing_complaint_open": True}}
        for expected, change in cases.items():
            result = policy.decide(CONFIG, account(user, **change), ["content_ended"], has_bridge=True)
            self.assertIsNone(result["action"], expected)
            self.assertIn(expected, result["blocked_by"])

    def test_child_profile_gets_no_action_of_any_kind(self):
        reasons = list(CONFIG["ontology"]["reasons"])
        for user in USERS[:300]:
            for pending in (False, True):
                self.assertFalse(policy.decide(CONFIG, account(user, adult_flag=0), reasons, pending, True)["execute"])

    def test_discount_offer_is_blocked(self):
        result = policy.decide(CONFIG, account(targetable()), ["price"])
        self.assertIsNone(result["action"])
        self.assertIn("no_discounts", result["blocked_by"])

    def test_bridge_needs_a_title(self):
        self.assertIsNone(policy.decide(CONFIG, account(targetable()), ["content_ended"], has_bridge=False)["action"])

    def test_retry_limit_and_revoke(self):
        self.assertTrue(policy.can_retry(CONFIG, 3, False))
        self.assertFalse(policy.can_retry(CONFIG, 4, False))
        self.assertFalse(policy.can_retry(CONFIG, 0, True))


class GraphTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = empty_warehouse()
        content, calendar = synthetic.content_catalogue()
        synthetic.insert(db, "dim_content", content)
        synthetic.insert(db, "content_calendar", calendar)
        cls.catalogue = graph.build_catalogue(db)
        cls.db = db

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_followed_title_ending(self):
        shares = {"content:t_nz_tour": 0.8, "content:s_kbc": 0.1}
        found = graph.followed_ending(self.catalogue, shares, cfg.day("2026-12-01"))
        self.assertEqual(found, [("content:t_nz_tour", 13)])

    def test_bridge_is_on_air_and_not_the_ending_title(self):
        shares = {"content:t_nz_tour": 0.9}
        bridge = graph.content_bridge(self.catalogue, shares, "Hindi", cfg.day("2026-12-01"))
        self.assertIsNotNone(bridge)
        self.assertNotEqual(bridge["content_id"], "content:t_nz_tour")
        self.assertGreaterEqual(cfg.day(bridge["ends"]), cfg.day("2026-12-31"))
        self.assertIn(bridge["content_id"], bridge["path"])

    def test_no_bridge_when_nothing_relevant_keeps_running(self):
        # A cricket-only viewer in a language with no titles: the tour ends and nothing matching runs on.
        shares = {"content:t_nz_tour": 0.9}
        self.assertIsNone(graph.content_bridge(self.catalogue, shares, "Kannada", cfg.day("2026-12-01")))

    def test_new_film_never_counts_as_ending(self):
        as_of = cfg.day("2027-01-05")  # five days before this film stops counting as new
        self.assertEqual(graph.followed_ending(self.catalogue, {"content:f_meesaya": 0.9}, as_of), [])

    def test_excluded_title_is_never_offered(self):
        shares = {"content:t_nz_tour": 0.9}
        as_of = cfg.day("2026-12-01")
        first = graph.content_bridge(self.catalogue, shares, "Hindi", as_of)["content_id"]
        second = graph.content_bridge(self.catalogue, shares, "Hindi", as_of, exclude=(first,))
        self.assertTrue(second is None or second["content_id"] != first)

    def test_unknown_node_is_rejected(self):
        with self.assertRaises(KeyError):
            graph.KnowledgeGraph().add_edge("account:x", "WATCHED", "content:y")

    def test_ontology_links_every_actionable_reason(self):
        ontology = graph.KnowledgeGraph()
        graph.add_ontology(ontology, CONFIG["ontology"])
        for key in CONFIG["ontology"]["reasons"]:
            if key != "billing_context":
                self.assertTrue(ontology.out_edges(f"reason:{key}", "ADDRESSED_BY"), key)

    def test_signals_cover_every_model_feature_once(self):
        listed = [f for s in CONFIG["ontology"]["signals"].values() for f in s["features"]]
        self.assertEqual(sorted(listed), sorted(features.FEATURES))

    def test_save_and_load_round_trip(self):
        db = empty_warehouse()
        self.catalogue.save(db)
        loaded = graph.KnowledgeGraph.load(db)
        db.close()
        self.assertEqual(loaded.nodes, self.catalogue.nodes)
        self.assertEqual(len(list(loaded.edges())), len(list(self.catalogue.edges())))


class MetricAndModelTest(unittest.TestCase):
    def test_metrics_on_known_ranking(self):
        y, scores = [1, 0, 1, 0], [0.9, 0.8, 0.7, 0.1]
        self.assertAlmostEqual(models.roc_auc(y, scores), 0.75)
        self.assertAlmostEqual(models.average_precision(y, scores), (1 + 2 / 3) / 2)

    def test_ties_give_chance_level(self):
        y = [1, 0, 0, 0] * 10
        flat = [0.5] * 40
        self.assertAlmostEqual(models.roc_auc(y, flat), 0.5)
        self.assertAlmostEqual(models.average_precision(y, flat), 0.25)
        self.assertAlmostEqual(models.top_decile(y, flat)[0], 1.0)

    def test_logistic_learns_a_planted_driver(self):
        rng = random.Random(3)
        rows, y = [], []
        for _ in range(1500):
            row = {name: rng.random() for name in features.FEATURES}
            rows.append(row)
            y.append(int(rng.random() < (0.8 if row["dormant"] > 0.5 else 0.1)))
        model = models.Logistic(epochs=8).fit(rows, y)
        strongest = max(zip(model.weights, features.FEATURES), key=lambda pair: abs(pair[0]))
        self.assertEqual(strongest[1], "dormant")
        self.assertGreater(strongest[0], 0)

    def test_feature_subset_ignores_the_rest(self):
        rng = random.Random(5)
        rows = [{name: rng.random() for name in features.FEATURES} for _ in range(300)]
        y = [int(r["dormant"] > 0.5) for r in rows]
        kept = [f for f in features.FEATURES if f not in features.GRAPH_FEATURES]
        model = models.Logistic(epochs=3, features=kept).fit(rows, y)
        changed = dict(rows[0], **{name: 99 for name in features.GRAPH_FEATURES})
        self.assertEqual(model.predict(rows[0]), model.predict(changed))
        self.assertEqual(list(model.contributions(rows[0])), kept)

    def test_comparison_verdicts(self):
        y = [1, 0, 0, 0] * 100
        good = [0.9 if label else 0.1 for label in y]
        flat = [0.5] * len(y)
        groups = list(range(len(y)))
        better = models.compare_pr_auc(y, good, flat, groups, samples=50)
        self.assertEqual(better["verdict"], "graph helps")
        self.assertAlmostEqual(better["difference"], 0.75)
        self.assertEqual(models.compare_pr_auc(y, flat, good, groups, samples=50)["verdict"], "graph hurts")
        same = models.compare_pr_auc(y, good, good, groups, samples=50)
        self.assertEqual((same["difference"], same["verdict"]), (0, "no clear difference"))

    def test_one_class_is_rejected(self):
        with self.assertRaises(ValueError):
            models.Logistic().fit([{name: 0 for name in features.FEATURES}], [0])


if __name__ == "__main__":
    unittest.main()


class ReleaseGateTest(unittest.TestCase):
    def window(self, predicted, actual, rows, lift=2.5):
        margin = 1.96 * (actual * (1 - actual) / rows) ** 0.5
        segment = {"segment": "annual", "rows": rows, "actual": actual, "predicted": predicted,
                   "margin": margin, "relative_error": abs(predicted - actual) / actual}
        return {"M0": {"pr_auc": 0.1, "top_decile_lift": 1.0}, "M1": {"pr_auc": 0.2, "top_decile_lift": lift},
                "segments": [segment]}

    def test_calibration_allows_sampling_error_but_not_real_bias(self):
        # 3 losses in 130 rows: a 15% miss is within sampling error.
        self.assertTrue(pipeline.release_gates({"A": self.window(0.0265, 0.023, 130)})[2]["passed"])
        # The same 15% miss on 20,000 rows is a real bias.
        self.assertFalse(pipeline.release_gates({"A": self.window(0.0265, 0.023, 20000)})[2]["passed"])
        self.assertFalse(pipeline.release_gates({"A": self.window(0.2, 0.2, 500, lift=1.9)})[1]["passed"])
