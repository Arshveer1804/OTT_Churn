-- All *_date and ingested_at columns are integer day numbers (Python date.toordinal()).
CREATE TABLE dim_plan (plan_id TEXT PRIMARY KEY, name TEXT, price REAL, period_days INTEGER);
CREATE TABLE dim_account (
  user_id TEXT PRIMARY KEY, signup_date INTEGER, region TEXT, language_pref TEXT,
  acquisition_content TEXT, billing_owner TEXT, adult_flag INTEGER, consent_marketing INTEGER);
CREATE TABLE dim_content (
  content_id TEXT PRIMARY KEY, type TEXT, title TEXT, genre TEXT, language TEXT, sport TEXT,
  collection TEXT, featured INTEGER);
CREATE TABLE content_calendar (event_id TEXT PRIMARY KEY, content_id TEXT, start_date INTEGER, end_date INTEGER, rights_flag INTEGER);
CREATE TABLE subscription_period (
  period_id TEXT PRIMARY KEY, user_id TEXT, plan_id TEXT, start_date INTEGER, end_date INTEGER,
  amount REAL, discount REAL, billing_owner TEXT, mandate_type TEXT, auto_renew INTEGER);
CREATE TABLE subscription_event (user_id TEXT, event_date INTEGER, event_type TEXT, ingested_at INTEGER);
CREATE TABLE payment_attempt (
  attempt_id TEXT PRIMARY KEY, user_id TEXT, period_id TEXT, attempt_date INTEGER,
  status TEXT, amount REAL, retry_no INTEGER);
CREATE TABLE play_session (
  user_id TEXT, play_date INTEGER, content_id TEXT, minutes REAL, live_flag INTEGER,
  rebuffer_min REAL, error_flag INTEGER, ingested_at INTEGER);
CREATE TABLE support_ticket (user_id TEXT, opened_date INTEGER, category TEXT, resolved_date INTEGER);
-- Synthetic acquisition and device context, one row per account.
CREATE TABLE account_context (user_id TEXT PRIMARY KEY, channel TEXT, campaign TEXT, device TEXT);
-- Synthetic earlier marketing touches (the last touch is the acquisition channel itself).
CREATE TABLE touchpoint (user_id TEXT, touch_date INTEGER, channel TEXT, touch_no INTEGER);
-- Synthetic monthly spend and funnel counts per channel. Unit costs are assumptions.
CREATE TABLE marketing_spend (month TEXT, channel TEXT, spend REAL, installs INTEGER, registrations INTEGER);
-- Tier, origin and assumed annual cost (rupees crore) per title.
CREATE TABLE content_economics (content_id TEXT PRIMARY KEY, tier TEXT, origin TEXT, annual_cost_cr REAL, cost_basis TEXT);
-- Synthetic free (ad-supported) panel, monthly aggregates. Separate sample from the paid panel.
CREATE TABLE free_user (user_id TEXT PRIMARY KEY, signup_date INTEGER, language TEXT, device TEXT, sport TEXT);
CREATE TABLE free_month (
  user_id TEXT, month TEXT, minutes REAL, sport_minutes REAL, paywall_views INTEGER, impressions REAL,
  ad_revenue REAL, live_sport INTEGER, premium_release INTEGER, upgraded INTEGER, upgrade_plan TEXT, upgrade_hook TEXT);
CREATE TABLE free_title_month (month TEXT, content_id TEXT, minutes REAL, impressions REAL, ad_revenue REAL, viewers INTEGER);
CREATE INDEX ix_free_month_user ON free_month(user_id, month);
CREATE TABLE treatment_log (
  decision_id TEXT PRIMARY KEY, user_id TEXT, period_id TEXT, decided_on INTEGER, policy_version TEXT,
  arm TEXT, action TEXT, segment TEXT, propensity REAL, delivered INTEGER, cost REAL);
CREATE INDEX ix_period_end ON subscription_period(end_date);
CREATE INDEX ix_period_user ON subscription_period(user_id, end_date);
CREATE INDEX ix_event_user ON subscription_event(user_id, event_date);
