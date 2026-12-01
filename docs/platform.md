# Platform design and status

## Flow

```mermaid
flowchart LR
  G[Synthetic generator] --> W[(SQLite warehouse)]
  W --> Q[Data quality gates]
  Q --> F[Labels and point-in-time features]
  C[Content catalogue graph] --> F
  F --> M[M0 rules and M1 logistic]
  M --> D[Decision policy: holdout, consent, limits]
  O[Ontology: signals, reasons, actions, constraints] --> K[(Knowledge graph)]
  C --> K
  D --> K
  D --> T[(treatment_log and scores)]
  K --> UI[Local web platform]
```

## Knowledge graph

| Relationship | From → to | Used for |
|---|---|---|
| `WATCHED` (share) | account → content | Dependence on a title |
| `IS_SPORT`, `IN_LANGUAGE`, `HAS_GENRE` | content → attribute | Finding related titles |
| `SUBSCRIBES_TO`, `PAYS_WITH`, `BILLED_BY` | account → plan, mandate, billing owner | Context |
| `EXHIBITS` (detail) | account → signal | Observed facts |
| `INDICATES` | signal → reason | Meaning of a fact |
| `AT_RISK_FOR` | account → reason | Reasons that raise this account's risk |
| `ADDRESSED_BY` | reason → action | Playbooks |
| `RECOMMENDED` (arm) | account → action | Today's decision |
| `SUBJECT_TO` | action → constraint | Why an action may be blocked |
| `MEASURED_BY` | action → metric | How an action is judged |
| `BRIDGE_TO` | account → content | Next title to recommend |
| `IN_COHORT` | account → cohort | The 19 November joiners |

The graph does three jobs:

1. **Features.** "Followed title ending" and "no bridge" come from walking the
   content calendar, using only what each account had watched by the snapshot.
2. **Explanation.** Account → signal → reason → action → constraint.
3. **Impact analysis.** For a title: who follows it, who is at high risk, and
   what they have left if it ends or its rights are lost.

**Does it improve prediction?** The "Models and tests" page compares the model
with and without the features in `features.GRAPH_FEATURES`, with a bootstrap
interval for the difference. Check it before claiming any lift from the graph.
Better accuracy would still not show more retained revenue; that needs a
randomized test.

Reasons, signals, actions and constraints live in `config/ontology.json`. Adding
a signal also needs its detection rule in `features.active_signals`.

It is an in-memory property graph stored in two SQLite tables. A graph database
would be worth considering if the graph outgrows memory or several services need
to query it.

## Content catalogue

| Source | Titles | What is assumed |
|---|---|---|
| Featured: listed on the Sony LIV public home page, 1 December 2026 | Sports, originals, TV shows, new releases and the Crunchyroll category | Genre, language, run dates and all viewing |
| Invented | Other tournaments and regional series | Everything |

The list is a one-time, signed-out snapshot, typed into `synthetic.py`. Nothing
fetches it again, and it is not a popularity ranking. No logo or artwork is used.
This project is not affiliated with or endorsed by Sony LIV.

Films never count as "ending". The dates drive content-ending flags and next-title
suggestions, so replace them with a confirmed schedule before relying on either.

## Logos and artwork

The repository contains no third-party logos or artwork. Title cards use simple
original drawings.

If you have permission to use official files, put them in `brand_assets/` and
reload the page. Git ignores that folder, so the files are not committed.

| File name | Where it appears |
|---|---|
| `logo.png` | Top of the side menu |
| `<content id>.png`, for example `t_nz_tour.png` | That title's card and banner |

PNG, JPG and WebP work. Content ids are the keys in `TOURNAMENTS`, `SERIES` and
`FILMS` in `churn_platform/synthetic.py`. Remove the files before sharing
screenshots or a copy of the folder with anyone not covered by that permission.

## What is covered

| Spec area | Status |
|---|---|
| Renewal labels (4.1) | Spec query in `sql/labels.sql`, run on SQLite |
| Point-in-time features (4.2) | Built and tested; metrics split by monthly and annual |
| Data points (5) | A subset of the P0 list |
| Data model (6) and quality gates | Simplified tables, no attribute history; 5 gates |
| Models (7) | M0 and M1 only |
| Evaluation (8) | PR-AUC, ROC-AUC, Brier, calibration, top-decile lift, release gates; M1 with and without graph features |
| Decisioning (9) | Holdout, campaign control, consent, weekly message limit; value left null |
| Playbooks (10) | One action per account; nothing is sent |
| Experiments (12) | Analysis of a randomized test with planted effects |
| Score output (13.1) | `var/scores.jsonl` |
| Synthetic data (15) | 12,000 accounts by default rather than 100,000 |

## Not built

- LightGBM, survival, uplift, value optimiser and win-back models (M2–M6), and SHAP.
- Payment retry scheduler. The retry-limit rule exists but nothing calls it.
- Quiet hours, the 90-day limit on monetary offers (all offers are blocked), and
  delivery to any channel.
- Monitoring and drift alerts, cohort survival dashboard, sample-size tooling.
- Models for partner-billed users, who get no risk score.
- DuckDB, dbt, MLflow, Airflow, authentication and deployment.

## Before using real data

- Answer the spec's open decisions and every item it marks for confirmation.
- Get privacy and legal review of each field, including the region and
  language attributes shown here.
- Replace the placeholder plan prices with the billing catalogue.
- Map real event names, and handle refunds, plan switches, grace periods and
  partner billing in the labels.
- Add authentication before the platform leaves one person's machine.
