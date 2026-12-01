# Sony LIV: Churn Prediction and Retention Solution Spec

**Version:** 0.1 draft | **Date:** 1 December 2026 | **Status:** for build planning

## 0. How to use this file

Build in the order of section 17. Each phase has acceptance criteria. If you use a coding agent, give it this file and ask for one phase at a time.

Every claim or choice carries one of these tags:

| Tag | Meaning |
|---|---|
| `[PUBLIC]` | Found in a public source (section 20). May be out of date |
| `[RESEARCH]` | From published research or industry data, mostly **not** about Sony LIV |
| `[PROPOSED]` | A design default suggested here. Change as needed |
| `[CONFIRM]` | Depends on internal Sony LIV facts that this spec does not know |

This spec uses no internal Sony LIV data. Nothing here describes how Sony LIV currently predicts churn, apart from the public items in section 2.

---

## 1. Goal and success measures

**Goal:** increase retained net revenue by predicting which subscribers are at risk, understanding why, and acting only where an action changes the outcome.

| Level | Metric | Definition `[PROPOSED]` |
|---|---|---|
| Primary | Incremental net revenue | Net revenue per user in treatment minus randomized holdout, after discounts and delivery cost |
| Secondary | Voluntary renewal-loss rate | Share of periods due that lapse by customer choice |
| Secondary | Involuntary renewal-loss rate | Share of periods due that lapse from failed payment |
| Secondary | 30 / 90 / 180 / 365-day survival | By sign-up cohort, plan, channel, acquisition content |
| Secondary | Win-back rate | Lapsed users returning within 3 / 6 / 12 months |
| Guardrail | Opt-outs | Push, email, SMS, WhatsApp opt-out and app uninstall |
| Guardrail | Complaints | Billing and cancellation complaints, refunds, mandate disputes |
| Guardrail | Discount dependency | Share of renewals on discount; repeat claimers |

**Non-goals for v1** `[PROPOSED]`: real-time scoring during live events, replacing the recommender system, ad-yield optimisation.

---

## 2. Business context (public information)

### 2.1 Plans

| Plan | Listed price | Note |
|---|---|---|
| LIV Premium monthly | ₹399 | `[PUBLIC]` third-party listings |
| LIV Premium annual | ₹1,499 | `[PUBLIC]` third-party listings |
| Mobile Only annual | ₹699 | `[PUBLIC]` third-party listings |

`[CONFIRM]` Sources disagree on screen limits, and one reports a 6-month plan and another offers from ₹299 a month. Load the plan catalogue from billing. Never hard-code prices.

**Annual-offer arithmetic** (gross list price, excludes ads, tax, fees and year-2 renewal):

- Annual costs the same as 1,499 / 399 = **3.76 monthly payments**.
- Moving a monthly user to annual raises year-1 gross revenue only if that user would otherwise have paid for **fewer than 3.76 months** in the next 12.
- So do not push annual discounts to loyal monthly users without testing. Rank by predicted paid months and measure against a holdout.

### 2.2 Content that can drive joining and leaving

| Item | Detail | Tag |
|---|---|---|
| Sports | Bilateral India cricket, UEFA Champions League, French Open, Commonwealth Games, UFC | `[PUBLIC]` Oct 2026 |
| Asian Cricket Council | Asia Cup rights 2024 to 2031 | `[PUBLIC]` |
| New Zealand cricket | May 2024 to April 2031, including India's 2026-27 tour | `[PUBLIC]` |
| Live now / recent | India tour of New Zealand and Asia Cup Rising Stars, from 19 Nov 2026 | `[PUBLIC]` |
| Originals | *Scam* franchise, *Gullak* and others | `[PUBLIC]` |
| Television | Sony SET and SAB shows, including *Kaun Banega Crorepati* and *Indian Idol* | `[PUBLIC]` |
| Languages | Originals in Hindi, Marathi, Tamil, Malayalam, Telugu | `[PUBLIC]` |

**Immediate check** (inference): monthly subscribers who joined around 19 November reach their first renewal around 19 December. Tag this cohort now and keep a random holdout before contacting them. `[CONFIRM]` rights and fixtures with the content team.

### 2.3 Distribution

- Direct app and web `[CONFIRM mix]`
- Prime Video India add-on, announced October 2026 `[PUBLIC]`
- Telco and partner bundles, for example Airtel Xstream and TimesPrime `[PUBLIC]` third-party listings, `[CONFIRM]` current terms
- Coupons and bank offers `[CONFIRM]`

**Design consequence** `[PROPOSED]`: for partner-billed users you may not receive billing events, cancel intent or full viewing data. Treat `billing_owner` as a first-class segment, and do not mix partner and direct users in one model until data parity is proven.

### 2.4 Existing tooling (public)

- Sony Pictures Networks India announced CleverTap for SonyLIV analytics and engagement in 2017 `[PUBLIC]`. The current privacy policy still lists CleverTap IDs.
- A vendor case study (published 2018) describes segments by viewing behaviour and genre, content-matched push, and deep links. It reports 16% more conversions and 25% higher campaign click-through. These are vendor-reported, undated results and are **not churn results**.
- `[CONFIRM]` current stack: CDP, engagement tool, warehouse, billing, payment gateways, player analytics, recommender.

---

## 3. Decisions to confirm before building

| # | Question | Default if unanswered `[PROPOSED]` |
|---|---|---|
| 1 | Market scope | India, direct-billed paid subscribers first |
| 2 | What counts as lost | No new paid period within 30 days of period end |
| 3 | Prediction horizon | Periods ending in the next 30 days; separate 7-day payment model |
| 4 | Scoring frequency | Daily batch |
| 5 | Global holdout | 5 to 10% of eligible users, never targeted by this system |
| 6 | Discount budget and approval | No discounts until phase 3 sign-off |
| 7 | Data history available | At least 18 months, to cover a full sports and content cycle |
| 8 | Unit of prediction | Account (add profile-level features only where permitted) |

---

## 4. Definitions and labels

| Term | Definition `[PROPOSED]` |
|---|---|
| Voluntary loss | User cancelled, revoked or opted out of the mandate, or chose not to buy again |
| Involuntary loss | Renewal payment failed, no cancel intent, not recovered within 30 days |
| Cancel-pending | Auto-renew already off but paid access continues. Route to save flow; exclude from risk model |
| Pause / downgrade | Tracked as separate outcomes, not churn |
| Reactivation | New paid period after a loss |
| Dormant | Paying, with no play in 14 days (monthly) or 30 days (annual) |

### 4.1 Label query (DuckDB SQL)

Inputs: `snapshots(snapshot_date, data_through)`, `subscription_period(period_id, user_id, start_date, end_date)`, `subscription_event(user_id, event_date, event_type)`.

```sql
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
```

`[CONFIRM]` Map your real event names. Handle refunds, plan switches, grace periods and partner billing before trusting labels.

### 4.2 Point-in-time rules (mandatory)

1. Features use only data with `event_time <= snapshot_date` **and** `ingested_at <= scoring cut-off`.
2. Store slowly changing attributes as history, not current values.
3. Do not use fields written because of cancellation (reason codes, retention-offer flags, support tags added later).
4. Split train, validation and test by time, with a gap of at least horizon plus grace (60 days).
5. Plan type and auto-renew status can dominate the signal. Report results **within** each billing segment. `[RESEARCH]` A 2026 preprint on music streaming found early behaviour was often a proxy for contract status.

---

## 5. Key data points for prediction

Priority: **P0** needed for the first model, **P1** next, **P2** later.

### 5.1 What the public privacy policy already lists

`[PUBLIC]` (policy dated 15 April 2024): mobile number, email, IP-based and latitude/longitude location, name and profile name, coupon and order IDs, session, device and advertising IDs, content viewed and when, My List additions, visit counts, page views, operating system, browser, ISP, streaming quality, concurrent sessions, logs, vendor IDs, inferred interests (described as anonymized), and postal address with payments. Card and bank details are collected by payment gateways.

Being listed does not mean a field may be used for churn modelling. `[CONFIRM]` purpose, consent and legal basis for each field with the privacy team. Do not use name, phone, email, exact coordinates, camera, storage or microphone data as model features.

### 5.2 Subscription and billing

| Data point | Why it may predict | P |
|---|---|---|
| Plan, price paid, billing period | Different renewal behaviour per plan | P0 |
| Auto-renew status and mandate type (UPI AutoPay, card, app store, prepaid, partner) | Strong driver of renewal and failure mode | P0 |
| Days to renewal, tenure, renewal number | Risk changes sharply with lifecycle | P0 |
| Past cancels, lapses, returns, days between | Identifies repeat cancel-and-return users | P0 |
| Payment attempts, failures, decline reason, recoveries | Involuntary loss | P0 |
| Mandate paused, modified, revoked | Direct intent or payment risk | P0 |
| Pre-debit notice sent, opt-out of that debit | Decision moment before renewal | P0 |
| Discount, coupon, trial, first-period price | Price-led joiners may leave at full price | P0 |
| Upcoming price change, or end of discount | Price shock | P1 |
| Card expiry or reissue | Payment risk | P1 |
| Refunds and chargebacks | Dissatisfaction | P1 |
| Billing owner (direct, Prime Video, telco, aggregator) | Data coverage and behaviour differ | P0 |

### 5.3 Engagement (compute over 1, 7, 14, 30, 90 days)

| Data point | Why | P |
|---|---|---|
| Watch minutes, active days, sessions | Core engagement. `[RESEARCH]` Light viewers consider switching more | P0 |
| Days since last play | Recency | P0 |
| Trend: last 7 days vs prior 28-day weekly average | Decline often matters more than level | P0 |
| First play within 24 and 72 hours; minutes in week 1 | Onboarding quality | P0 |
| Completion rate; titles started and abandoned | Fit of content | P1 |
| Distinct titles, genres, languages; share of top title | Dependence on one title | P0 |
| Live vs on-demand share | Event-led behaviour | P0 |
| Search count, zero-result searches, browse without play | Discovery failure | P1 |
| My List adds and unplayed items | Intent to continue | P1 |
| Recommendation impressions and click-to-play | Recommender fit | P2 |
| Active devices, connected TV use, profiles, concurrent sessions | Household embedding | P1 |
| Time-of-day and weekday pattern | Habit strength | P2 |

### 5.4 Content, sports and calendar

| Data point | Why | P |
|---|---|---|
| Acquisition title, sport or tournament (first 7 days of plays) | Reason for joining | P0 |
| Share of minutes by sport, team, tournament | Event dependence | P0 |
| Days until followed tournament ends; days to next relevant fixture | Exit and return timing | P0 |
| Favourite series: finale watched, days since, next season date | Completion-driven exit | P0 |
| New relevant releases in the next 30 days (language and genre match) | Reason to stay | P1 |
| Television catch-up cadence (for example daily or weekly shows) | Habit loop | P1 |
| Rights gained or lost affecting a user's top content | Supply shock | P1 |
| Competitor tentpoles and holidays | Outside pressure | P2 |

### 5.5 Quality of experience

| Data point | Why | P |
|---|---|---|
| Video start failures and startup time | `[RESEARCH]` In a 2012 study, abandonment rose about 5.8% per extra second beyond 2 seconds | P0 |
| Rebuffer ratio, bitrate, resolution | `[RESEARCH]` Same study: rebuffering reduced viewing time | P0 |
| Crashes, playback errors, error codes | Frustration | P1 |
| Quality **during live matches**, especially final overs or finals | Highest-stakes moments | P0 |
| Concurrency-limit or device-limit blocks | Plan mismatch | P1 |
| Login and OTP failures | Access friction | P1 |

The study measured viewing abandonment, not subscription churn. Test the link on your own data.

### 5.6 Support, communication and acquisition

| Data point | Why | P |
|---|---|---|
| Tickets by category, repeat contacts, resolution time | Unresolved problems | P1 |
| App-store or in-app ratings, survey scores | Satisfaction (check linkage consent) | P2 |
| Messages sent, opened, clicked; opt-outs; uninstall | Reachability and fatigue | P1 |
| Previous retention offers and response | Treatment history; required for uplift | P0 |
| Cancel-reason survey | Diagnosis only; never a pre-cancel feature | P1 |
| Acquisition source, campaign, partner | Cohort quality | P0 |
| Device class, OS, app version | Experience differences | P1 |
| Coarse region and network type | Connectivity and language context | P1 |

### 5.7 Excluded by default `[PROPOSED]`

Children's profiles and behaviour, precise location, contact details, religion, caste, health, or any proxy deliberately built for them, message content, and data from camera, files or microphone.

---

## 6. Data model

| Table | Grain | Key columns |
|---|---|---|
| `dim_user` (history) | user, valid_from | user_id (pseudonymous), signup_date, region, language_pref, acquisition_source, adult_flag, consent flags |
| `dim_plan` | plan, valid_from | plan_id, price, period_days, screens, quality |
| `subscription_period` | paid period | period_id, user_id, plan_id, start_date, end_date, amount, discount, billing_owner, mandate_type, auto_renew |
| `subscription_event` | event | user_id, event_date, event_ts, event_type, reason_code, ingested_at |
| `payment_attempt` | attempt | attempt_id, user_id, period_id, ts, method, status, decline_code, retry_no |
| `play_session` | session | session_id, user_id, profile_id, content_id, start_ts, minutes, live_flag, device_type, startup_ms, rebuffer_ms, error_code |
| `app_event` | event | user_id, ts, type (search, browse, list_add, login_fail), properties |
| `dim_content` | content | content_id, type, genre, language, sport, tournament_id, series_id, season, release_ts |
| `content_calendar` | event | event_id, tournament_id, series_id, start_ts, end_ts, rights_flag |
| `support_ticket` | ticket | user_id, opened_ts, category, resolved_ts |
| `treatment_log` | decision | decision_id, user_id, ts, policy_version, arm, action, propensity, channel, delivered, cost |

`treatment_log` is essential from day one. Log the control arm and the assignment probability too.

**Data quality gates** (stop scoring if failed) `[PROPOSED]`: freshness under 24 hours; daily row counts within 30% of the same weekday baseline (widen for tentpoles); null rate on P0 fields under 2%; one active direct paid period per user; billing totals reconcile within 0.5%.

---

## 7. Models

| ID | Model | Purpose | When |
|---|---|---|---|
| M0 | Rules: payment failed, dormant, discount ending, tournament ending | Baseline to beat | Phase 1 |
| M1 | Regularised logistic regression | Transparent baseline | Phase 2 |
| M2 | LightGBM, separate voluntary and involuntary targets | Main risk model | Phase 2 |
| M3 | Discrete-time hazard or survival model | When loss is likely; value curve | Phase 2 |
| M4 | Uplift: T-learner, then X-learner or causal forest | Who changes behaviour if treated | Phase 4 |
| M5 | Value and policy optimiser | Which action, if any | Phase 4 |
| M6 | Win-back propensity and uplift | Who to re-invite, and when | Phase 5 |

**Segments to model or report separately** `[PROPOSED]`: new (first period), established monthly, annual at renewal, direct vs partner billed, sports-led vs entertainment-led vs mixed (define from first-30-day minutes).

**Do not** start with deep sequence models. Add them only if they beat M2 on a later time window by a margin worth the cost.

**Explainability:** store top SHAP drivers per user, mapped to reason groups (payment, disengagement, content ended, price, quality, support). These explain the model, not the cause. Only experiments show what changes behaviour.

---

## 8. Evaluation

| Area | Metrics |
|---|---|
| Risk | PR-AUC, ROC-AUC, Brier score, calibration curve, lift and recall in top 10% |
| Survival | Concordance, integrated Brier score |
| Uplift | Qini or AUUC on randomized data, effect by score decile |
| Policy | Incremental net revenue vs holdout; doubly robust off-policy estimate before launch |
| Stability | All of the above by segment, month, and tentpole vs normal weeks |

**Release gates** `[PROPOSED]`: M2 beats M0 and M1 on PR-AUC in at least two later time windows; top-decile lift of at least 2.0 (less may be acceptable where base loss is high); mean predicted vs actual within 10% in each major segment; no feature fails the leakage check.

---

## 9. Decisioning

For user *i* and action *a* over horizon *h*:

```
value(i, a) = E[net revenue over h | a] - E[net revenue over h | no action] - delivery cost(a)
choose argmax value(i, a), only if value > 0, within budget and contact limits
```

Net revenue already includes the discount, so do not subtract it twice. `[RESEARCH]` Target by response to treatment and profit, not by risk alone (Ascarza; Lemmens and Gupta).

**Contact policy** `[PROPOSED]`: at most 2 retention messages per user per week and 1 monetary offer per 90 days; respect consent, opt-outs and quiet hours; suppress during an open billing complaint; no marketing to children's profiles.

---

## 10. Playbooks

All timings and actions are `[PROPOSED]` hypotheses. Test each against a holdout.

### 10.1 Lifecycle

| Stage | Signal | Action | Measure |
|---|---|---|---|
| Day 0 to 3 | No play | Deep link to the content that drove sign-up; language choice; TV sign-in help | First play; period-1 renewal |
| Day 4 to 14 | Only one title or sport | Recommend a second reason to stay; add to My List | Breadth; renewal |
| Mid-period | Viewing trend down | Personalised content reminder, no discount | Active days; renewal |
| Pre-renewal | High risk | Show upcoming relevant fixtures and releases; relevant plan choice | Renewal, margin |
| Cancel flow | Cancel request | Short reason, one relevant option (pause, cheaper plan, annual), cancel always one clear step away | Saves still active at 90 days |
| Post-loss | Lapsed | Return message timed to relevant content | Return and 6-month value |

`[CONFIRM]` whether pause and downgrade are technically and commercially available.

### 10.2 Live sport and tentpole content

| Window | Practice |
|---|---|
| T-30 to T-7 days | Forecast sign-ups and expected exits; freeze holdout; load-test; agree offers |
| T-7 to start | Set favourite sport or team and language; recommend between-match content |
| During | Monitor start failures and rebuffering by device, ISP and region; incident owner on call; no sales pressure during a failure |
| Last 3 days | Bridge to the next relevant fixture or an original in the viewer's language |
| T+1 to first renewal | Score the event cohort separately; test content bridge vs plan offer vs nothing |
| T+30 / T+90 | Report retention by tournament, net of discounts; feed content planning |
| After a bad stream | Apologise and fix first; test make-goods against holdout |

`[RESEARCH]` In a 2026 Parks Associates report, 67% of sport-service subscribers kept the service after the season ended (US-market research).

### 10.3 Series and television

- Before a finale, line up the next best title. `[RESEARCH]` Antenna reports above-benchmark retention for HBO Max joiners who watched *The Pitt*; this is observational.
- Test weekly against all-at-once release for suitable originals. `[RESEARCH]` A randomized study found gradual release raised engagement and exploration, while all-at-once drew more people at premiere.
- Use finished-season users as an audience for the next season's return campaign.

### 10.4 Payment recovery (India)

Rules below come from a third-party summary of the RBI e-mandate framework of 21 April 2026 and NPCI UPI AutoPay rules. `[CONFIRM]` against official circulars and your gateway.

| Rule | Build requirement |
|---|---|
| Notice at least 24 hours before each debit | Log send status; treat as a renewal decision moment |
| No extra authentication up to ₹15,000 for ordinary recurring debits | Listed plans fall below this; registration still needs authentication |
| UPI AutoPay: 1 attempt plus up to 3 retries, in non-peak windows | Scheduler must enforce both; spend retries on the best slot |
| Customer can opt out, pause or revoke | Stop retries; classify as voluntary; never override |
| Card e-mandates can be mapped to reissued cards | Check gateway support |

Practices `[PROPOSED]`: classify decline codes; time retries using past success patterns; offer another payment method; send a clear one-tap fix link; set a grace period if commercially approved. Measure recovered **and still active** after 60 days.

`[RESEARCH]` A payments vendor estimates involuntary churn at 20 to 40% of subscription churn across industries. Measure your own share first.

### 10.5 Win-back

Group lapsed users by reason (event ended, series ended, price, quality, payment, unknown). Contact at the matching trigger: next tournament, next season, fixed problem, new payment option. Judge on 6 to 12-month net value. `[RESEARCH]` In US premium services, 42% of 2024 cancellations returned to the same service within 12 months (Antenna).

---

## 11. Working practices

### 11.1 Team and ownership `[PROPOSED]`

| Role | Owns |
|---|---|
| Retention product owner | Goals, backlog, decisions |
| Data engineering | Pipelines, quality gates |
| Data science | Labels, models, experiment analysis |
| CRM / lifecycle marketing | Journeys, contact policy |
| Content and sports | Calendar, rights changes, bridges |
| Streaming engineering | Quality of experience, event readiness |
| Payments | Mandates, retries, recovery |
| Customer support | Reason codes, save handling |
| Finance | Net revenue definition, offer budget |
| Privacy and legal | Consent, minimisation, cancellation design |

### 11.2 Operating rhythm

| Frequency | Practice |
|---|---|
| Daily | Check data gates and scoring; failed-payment queue; live-event quality |
| Weekly | Retention review: cohorts, experiment health, complaints, next 14 days of content |
| Per tentpole | Readiness review before; retrospective at T+30 |
| Monthly | Calibration and drift review; segment performance; offer spend vs incremental revenue |
| Quarterly | Retrain decision, holdout review, feature and consent audit, roadmap |

### 11.3 Ways of working

1. One agreed churn definition, versioned in code.
2. Every campaign has a hypothesis, owner, holdout, metric and stop rule before launch.
3. No claim of "saved users" without a randomized comparison.
4. Stop actions with zero or negative effect.
5. Peer review for labels, features and experiment analysis.
6. Model card per release: data window, segments, metrics, limits, approver.
7. Rollback path: the rules baseline always runs.
8. Blameless review after quality or billing incidents, with affected users tagged.
9. Shared experiment log, including failures.

---

## 12. Experimentation

- Randomize by account. Keep a persistent global holdout plus per-campaign controls.
- Pre-register primary metric, horizon, sample size and segments.
- Check sample ratio mismatch daily.
- Do not stop early without a sequential testing method.
- Randomize or stratify within each tournament cohort, so event timing does not confound results.
- Measure at least one renewal after treatment; two where offers are discounted.
- Short-term surrogates are useful only after validation. `[RESEARCH]` At Netflix, 14-day surrogates agreed about 95% with day-63 inferences across 200 tests.

**Sample size per arm** (two-sided alpha 0.05, power 80%, equal arms):

| Baseline loss | Target loss | Users per arm |
|---:|---:|---:|
| 5% | 4.5% | 28,408 |
| 10% | 9% | 13,495 |
| 20% | 18% | 6,039 |
| 30% | 27% | 3,554 |

These baselines are illustrations, not Sony LIV figures.

```python
from math import sqrt, ceil
from statistics import NormalDist

def n_per_arm(p1, p2, alpha=0.05, power=0.80):
    za = NormalDist().inv_cdf(1 - alpha / 2)
    zb = NormalDist().inv_cdf(power)
    pbar = (p1 + p2) / 2
    num = (za * sqrt(2 * pbar * (1 - pbar))
           + zb * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return ceil(num / (p1 - p2) ** 2)
```

**First experiments** `[PROPOSED]`: (1) payment retry timing and fix link; (2) day-0 to 3 activation; (3) post-tournament content bridge; (4) pre-renewal reminder vs nothing; (5) annual-plan offer to users with low predicted paid months.

---

## 13. Architecture

```mermaid
flowchart LR
  A[App, web, TV events] --> W[(Warehouse / lakehouse)]
  B[Billing and payments] --> W
  P[Player quality] --> W
  C[Content and sports calendar] --> W
  S[Support and CRM] --> W
  W --> Q[Data quality gates]
  Q --> F[Point-in-time features]
  F --> M[Risk, survival, uplift models]
  M --> D[Decision engine: value, consent, limits, holdout]
  D --> E[Engagement tool, in-app, payment retry, support]
  E --> T[(treatment_log)]
  T --> W
  W --> R[Dashboards and experiment analysis]
```

**Default stack** `[PROPOSED]`, replace with existing platforms: Python 3.11+, DuckDB for development, your warehouse in production, SQL transforms (dbt or similar), pandas or Polars, scikit-learn, LightGBM, scikit-survival or lifelines, EconML or CausalML, SHAP, MLflow, Airflow or Prefect, FastAPI only if real-time lookup is needed.

### 13.1 Score output contract

```json
{
  "user_id": "pseudonymous-id",
  "scored_on": "2026-12-01",
  "period_end": "2026-12-19",
  "p_voluntary": 0.31,
  "p_involuntary": 0.04,
  "reason_groups": ["event_ending", "viewing_decline"],
  "experiment_arm": "treatment",
  "recommended_action": "content_bridge",
  "expected_incremental_value_inr": null,
  "model_version": "m2-0.1.0",
  "policy_version": "p0-0.1.0"
}
```

Values are examples. Value stays `null` until uplift is validated.

---

## 14. Repository layout

```
churn/
  README.md
  config/            # churn definition, plans, contact policy, thresholds
  sql/               # staging, labels, features
  src/
    data/            # loaders, quality gates, synthetic generator
    features/
    models/          # rules, logistic, gbm, survival, uplift
    policy/          # value, constraints, holdout assignment
    experiments/     # power, assignment, analysis
    serving/         # batch scoring, exports
    monitoring/
  tests/             # leakage, label, assignment, policy tests
  notebooks/
  docs/              # model cards, playbooks, decision log
```

**Required tests:** label cases (renewed, voluntary, involuntary, late recovery, cancel-pending, immature); no feature row uses future data; holdout users never receive actions; assignment is stable across runs; opted-out and child profiles are never targeted; retry limits are enforced.

---

## 15. Synthetic data for development

Use this to build the pipeline before real data access. Results from it say nothing about real churn.

- 100,000 accounts over 24 months, seeded and reproducible.
- Plans, mandate types, billing owners and sign-up spikes around a made-up sports calendar.
- Hidden traits: sports affinity, entertainment affinity, price sensitivity, payment reliability.
- Loss probability depends on engagement trend, event end, price, rebuffering and payment reliability, plus noise.
- Randomized treatment with a **known** effect that differs by segment, including one segment where it increases churn.
- Accept when the models recover the planted drivers and uplift ranks the helped segment above the harmed one.

---

## 16. Monitoring

| Monitor | Alert `[PROPOSED]` |
|---|---|
| Pipeline | Late or failed run |
| Feature drift | Population stability index above 0.2 on a P0 feature (annotate known tentpoles) |
| Score drift | Large shift in score distribution |
| Calibration | Actual vs predicted differs over 15% on matured labels |
| Policy | Spend above budget; contact-limit breach; holdout contamination |
| Customer harm | Opt-outs or complaints above control |
| Segment fairness | Material differences in offers or errors across language, region or device |

---

## 17. Delivery plan

Durations are estimates for a small team and depend on data access.

### Phase 0: Discovery (2 weeks)
- [ ] Answer section 3 and every `[CONFIRM]`
- [ ] Data inventory with owner, history, freshness and consent per field
- [ ] Tag the current cricket cohort with a holdout

**Accept:** signed churn definition, data map, privacy review plan.

### Phase 1: Foundations (4 to 6 weeks)
- [ ] Synthetic generator, tables, quality gates, labels, tests
- [ ] Cohort survival and loss dashboard split voluntary / involuntary
- [ ] M0 rules; `treatment_log`; holdout assignment
- [ ] Payment recovery experiment

**Accept:** labels reconcile with finance on a sample; all required tests pass.

### Phase 2: Prediction (4 to 6 weeks)
- [ ] P0 features, M1, M2, M3, SHAP reason groups
- [ ] Time-window backtests, model card, daily batch scoring

**Accept:** section 8 release gates met.

### Phase 3: Interventions (8+ weeks, at least one full renewal cycle plus grace)
- [ ] First experiments from section 12
- [ ] Tentpole playbook run end to end

**Accept:** each test has a decision: scale, change or stop.

### Phase 4: Optimisation
- [ ] P1 features, M4 uplift on randomized data, M5 policy, off-policy checks

**Accept:** policy beats risk-only targeting on incremental net revenue in a live test.

### Phase 5: Scale
- [ ] Win-back models, partner segments, near-real-time triggers where tests justify them

---

## 18. Privacy, consent and consumer protection

Not legal advice. Review with counsel.

- **DPDP Act 2023 and Rules 2025:** most duties, including notice, consent, security, breach reporting, rights, retention and children's data, apply from **May 2027** `[PUBLIC]`. Build for them now.
- **Children:** the Act requires verifiable parental consent under 18 and restricts tracking, behavioural monitoring and targeted advertising directed at children `[PUBLIC]`. Exclude those profiles from behavioural targeting.
- **Sony LIV policy** `[PUBLIC]`: access is for adults, under-18 viewing is through a parent's profile, and cross-context behavioural advertising is stated as not currently done. Check that new uses fit the stated purposes.
- **Dark patterns:** India's 2023 CCPA guidelines prohibit subscription traps, including hidden, complex or lengthy cancellation `[PUBLIC]`. Save offers must not obstruct cancelling.
- Pseudonymise identifiers, restrict access, set retention limits, support access and erasure requests (including derived features and scores), and check vendor and cross-border terms.

---

## 19. Risks

| Risk | Mitigation |
|---|---|
| Leakage from billing or cancel fields | Section 4.2 and tests |
| Tournament effects mistaken for model or campaign effects | Within-cohort randomization, time backtests |
| Discounting users who would have stayed | Holdout, uplift, offer limits |
| Training spills across arms (shared households) | Account-level assignment; report limits |
| Partner data gaps | Separate segment; data-sharing terms |
| Alerting users who would otherwise renew | Include a no-contact arm |
| Short history for rare tournaments | Pool by sport; show uncertainty |

---

## 20. Sources

### Sony LIV and India
- [Sony LIV privacy policy](https://www.sonyliv.com/privacy-policy)
- [Plan listing, Cashify](https://www.cashify.in/sony-liv-subscription-plans-explained-monthy-yearly-plans) and [price check note, Subspace](https://subspace.money/guides/cheapest-sonyliv-premium)
- [Prime Video add-on, Deadline, Oct 2026](https://deadline.com/2026/10/prime-video-adds-sony-liv-india-1237169498/) (search excerpt only)
- [Partner offers listing](https://tricksszone.com/sony-liv-subscription-offers/)
- [ACC rights, Variety](https://variety.com/2024/tv/news/sony-india-acc-cricket-rights-deal-1236218898/)
- [New Zealand cricket rights](https://www.afaqs.com/news/media/sonys-acquisition-of-new-zealand-cricket-rights-will-engage-existing-fans-attract-new-viewers-rajesh-kaul)
- [November 2026 cricket schedule](https://www.adgully.com/post/24039/sony-sports-network-sony-liv-to-broadcast-india-new-zealand-tests-and-asia-cup-rising-stars)
- [Language slate](https://creativebrandsmag.com/sony-liv-strengthens-its-position-as-indias-premier-streaming-destination/)
- [CleverTap announcement, 2017](https://clevertap.com/news/press-release/sony-selects-clevertap-analytics-and-engagement-platform-to-drive-growth-of-sonyliv-vod-app/) and [case study](https://clevertap.com/case-study/how-sonyliv-increased-conversions-with-clevertap/)
- [RBI e-mandate summary (third party)](https://paymentsecuritypros.com/rbi-e-mandate-framework-2026/)
- [DPDP timeline](https://enactia.com/india-dpdp-act/) and [children's data duties](https://veritect.ai/digital-data-ai-law/dpdp-childrens-data-compliance-playbook)
- [Dark patterns guidelines overview](https://www.mondaq.com/article/1844140/ccpas-guidelines-on-dark-patterns-an-overview)

### Research and industry
- [Ascarza et al., retention management review](https://lbsresearch.london.edu/id/eprint/915/1/Retention_Symposium_2017-10-05.docx)
- [Ascarza, Retention Futility (award summary)](https://www.ama.org/press-releases/eva-ascarza-receives-2023-weitz-winer-odell-award-for-retention-futility/)
- [Lemmens and Gupta, Managing Churn to Maximize Profits](https://pubsonline.informs.org/doi/pdf/10.1287/mksc.2020.1229)
- [Yang et al., Targeting for long-term outcomes](https://arxiv.org/pdf/2010.15835v2.pdf)
- [Netflix surrogate index study](https://arxiv.org/pdf/2311.11922)
- [Content release strategy, Marketing Science](https://dx.doi.org/10.1287/mksc.2023.0106)
- [Observation windows in churn prediction (preprint)](https://arxiv.org/abs/2607.00473)
- [KKBox XGBoost entry](https://arxiv.org/pdf/1802.03396) and [neural Cox survival](https://arxiv.org/pdf/1907.00825)
- [Video quality and viewer behaviour](https://groups.cs.umass.edu/ramesh/wp-content/uploads/sites/3/2019/12/Video-stream-quality-impacts-viewer-behavior-inferring-causality-using-quasi-experimental-designs.pdf)
- [Antenna 2025 Year in Review](https://cdn.prod.website-files.com/6756b521db09e280168a4cf3/699da4453c52c6c16fba9a45_Antenna%20x%20State%20of%20Subscriptions%20-%20Premium%20SVOD%202025%20Year%20in%20Review.pdf)
- [Deloitte, Oct 2026](https://www.deloitte.com/us/en/insights/industry/technology/streaming-portfolio-strategy.html)
- [Parks Associates 2026 report](https://www.parksassociates.com/storage/medias/5c0c8d1ee917c961c21db40eaa8db4113c4356214f608f90e17b405eb0af20df.pdf)
- [Recurly on failed payments](https://recurly.com/blog/failed-payment-recovery-data-based-strategy/)
