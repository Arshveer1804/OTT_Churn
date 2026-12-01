# OTT Churn

Churn analysis for an OTT (streaming) subscription service.

> **The data in this repository is synthetic.** The churn patterns come from
> assumptions written into the generator, so they are useful for building and
> testing the workflow but say nothing about real subscribers.

## Layout

| Path | Contents |
|---|---|
| `data/sample/ott_churn_sample.csv` | 5,000 made-up subscribers |
| `scripts/generate_sample_data.py` | Creates the sample data |
| `scripts/churn_summary.py` | Prints churn rates by segment |
| `tests/` | Checks for the two scripts |

## Usage

Needs Python 3.9 or later and no extra packages.

```bash
python3 scripts/churn_summary.py
```

```bash
python3 scripts/generate_sample_data.py --rows 5000 --seed 42
```

```bash
python3 -m unittest discover -s tests
```

## Data dictionary

Each row is one subscriber at a snapshot date. Features describe the subscriber
as of that date.

| Column | Meaning |
|---|---|
| `customer_id` | Made-up identifier; not a model feature |
| `age` | Age in years (18–75) |
| `region` | North, South, East or West |
| `plan` | Basic, Standard or Premium |
| `monthly_fee` | List price of the plan (determined entirely by `plan`) |
| `billing_cycle` | Monthly or Annual |
| `payment_method` | Credit Card, Debit Card, Digital Wallet or Bank Transfer |
| `auto_renew` | Yes or No |
| `tenure_months` | Months subscribed (1–72) |
| `primary_device` | Smart TV, Mobile, Laptop or Tablet |
| `favorite_genre` | Most watched genre |
| `profiles` | Profiles on the account (1–4) |
| `avg_weekly_watch_hours` | Average hours watched per week |
| `days_since_last_login` | Days since last login, capped at 90 |
| `support_tickets_90d` | Support tickets in the past 90 days (0–3) |
| `payment_failures_90d` | Failed payments in the past 90 days (0–3) |
| `churned` | **Target.** 1 if cancelled in the 30 days after the snapshot |

## How churn is simulated

Churn is drawn from a logistic model (`churn_score` in the generator).

- **Raises churn:** days since last login, support tickets, payment failures,
  auto-renew off, Premium plan.
- **Lowers churn:** watch hours, tenure, more profiles, annual billing.
- **No direct effect:** age, region, payment method, device, genre.
