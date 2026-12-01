WITH due AS (
  SELECT s.snapshot_date, p.user_id, p.period_id, p.start_date, p.end_date
  FROM snapshots s
  JOIN subscription_period p
    ON p.start_date <= s.snapshot_date
   AND p.end_date   >  s.snapshot_date
   AND p.end_date   <= s.snapshot_date + 30
  WHERE s.snapshot_date + 60 <= s.data_through          -- label has matured
    AND NOT EXISTS (                                    -- not already cancel-pending
      SELECT 1 FROM subscription_event e
      WHERE e.user_id = p.user_id
        AND e.event_type IN ('cancel_request', 'mandate_revoked')
        AND e.event_date BETWEEN p.start_date AND s.snapshot_date)
),
flags AS (
  SELECT d.*,
    EXISTS (SELECT 1 FROM subscription_period n
            WHERE n.user_id = d.user_id
              AND n.end_date > d.end_date
              AND n.start_date <= d.end_date + 30) AS renewed,
    EXISTS (SELECT 1 FROM subscription_event e
            WHERE e.user_id = d.user_id
              AND e.event_type IN ('cancel_request', 'mandate_revoked')
              AND e.event_date >  d.snapshot_date
              AND e.event_date <= d.end_date + 30) AS cancelled,
    EXISTS (SELECT 1 FROM subscription_event e
            WHERE e.user_id = d.user_id
              AND e.event_type = 'payment_failed'
              AND e.event_date BETWEEN d.end_date - 3 AND d.end_date + 30) AS pay_failed
  FROM due d
)
SELECT snapshot_date, user_id, period_id, end_date,
  CASE WHEN renewed    THEN 'retained'
       WHEN cancelled  THEN 'voluntary'
       WHEN pay_failed THEN 'involuntary'
       ELSE 'voluntary'                                 -- lapsed without renewal
  END AS outcome
FROM flags;
