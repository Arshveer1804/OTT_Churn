import unittest

from helpers import cfg, empty_warehouse

from churn_platform import features, graph, synthetic, warehouse

SNAPSHOT = cfg.day("2026-06-01")
END = SNAPSHOT + 10
LATER = SNAPSHOT + 200


class LabelTest(unittest.TestCase):
    def setUp(self):
        self.db = empty_warehouse()

    def tearDown(self):
        self.db.close()

    def period(self, user, start, end):
        self.db.execute("INSERT INTO subscription_period VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (f"{user}-{start}", user, "premium_monthly", start, end, 399, 0, "direct", "card", 1))

    def event(self, user, when, kind):
        self.db.execute("INSERT INTO subscription_event VALUES (?,?,?,?)", (user, when, kind, when))

    def outcomes(self, data_through=LATER):
        return {r["user_id"]: r["outcome"] for r in warehouse.labels(self.db, [SNAPSHOT], data_through)}

    def due(self, user):
        self.period(user, END - 30, END)

    def test_renewed(self):
        self.due("a")
        self.period("a", END, END + 30)
        self.assertEqual(self.outcomes(), {"a": "retained"})

    def test_voluntary_after_cancel_and_silent_lapse(self):
        self.due("cancel")
        self.event("cancel", SNAPSHOT + 2, "cancel_request")
        self.due("silent")
        self.assertEqual(self.outcomes(), {"cancel": "voluntary", "silent": "voluntary"})

    def test_involuntary(self):
        self.due("a")
        self.event("a", END, "payment_failed")
        self.assertEqual(self.outcomes(), {"a": "involuntary"})

    def test_late_recovery_counts_as_retained(self):
        self.due("a")
        self.event("a", END, "payment_failed")
        self.period("a", END + 9, END + 39)
        self.assertEqual(self.outcomes(), {"a": "retained"})

    def test_cancel_pending_is_excluded(self):
        self.due("a")
        self.event("a", SNAPSHOT - 1, "mandate_revoked")
        self.assertEqual(self.outcomes(), {})

    def test_immature_label_is_excluded(self):
        self.due("a")
        self.assertEqual(self.outcomes(data_through=SNAPSHOT + 59), {})
        self.assertEqual(self.outcomes(data_through=SNAPSHOT + 60), {"a": "voluntary"})


class PointInTimeTest(unittest.TestCase):
    def build(self, extra_future):
        db = empty_warehouse()
        content, calendar = synthetic.content_catalogue()
        synthetic.insert(db, "dim_content", content)
        synthetic.insert(db, "content_calendar", calendar)
        db.execute("INSERT INTO dim_account VALUES ('a',?,'North','Hindi','s_maharani','direct',1,1)", (SNAPSHOT - 40,))
        db.execute("INSERT INTO subscription_period VALUES ('p','a','premium_monthly',?,?,399,0,'direct','card',1)",
                   (SNAPSHOT - 20, END))
        plays = [("a", SNAPSHOT - 3, "t_monsoon", 60, 1, 1, 0, SNAPSHOT - 3)]
        if extra_future:
            plays += [
                ("a", SNAPSHOT + 1, "s_maharani", 500, 0, 50, 1, SNAPSHOT + 1),  # happens later
                ("a", SNAPSHOT - 2, "s_maharani", 500, 0, 50, 1, SNAPSHOT + 2),  # arrives later
            ]
            db.execute("INSERT INTO subscription_event VALUES ('a',?,'payment_failed',?)", (SNAPSHOT + 1,) * 2)
            db.execute("INSERT INTO subscription_event VALUES ('a',?,'payment_failed',?)", (SNAPSHOT - 1, SNAPSHOT + 3))
            db.execute("INSERT INTO support_ticket VALUES ('a',?,'billing',NULL)", (SNAPSHOT + 1,))
            db.execute("INSERT INTO subscription_period VALUES ('n','a','premium_monthly',?,?,399,0,'direct','card',1)",
                       (END, END + 30))
        synthetic.insert(db, "play_session", plays)
        history = features.History(db)
        period = history.periods["a"][0]
        result = features.build(history, graph.build_catalogue(db), "a", period, SNAPSHOT)
        db.close()
        return result

    def test_future_and_late_arriving_rows_change_nothing(self):
        self.assertEqual(self.build(False), self.build(True))

    def test_feature_names_match_model_list(self):
        values, _ = self.build(False)
        self.assertEqual(sorted(values), sorted(features.FEATURES))


if __name__ == "__main__":
    unittest.main()
