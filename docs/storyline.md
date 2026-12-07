# Storyline: Customer Intelligence Sentinels for a streaming business like Sony LIV

Working narrative for the client demo, as of 3 December 2026. Every subscriber,
viewing session and result in the demo is simulated. Market facts below are
public and carry a source; anything not sourced is an assumption and is labelled
as one on the site.

## The arc in one paragraph

India's streaming market is large but crowded, and paid growth is hard. Sony LIV
holds rights that bring people in on a calendar (Champions League, India cricket
tours, UFC, ISL, Asia Cup 2027) and an originals library that keeps some of them,
but every tournament that ends takes subscribers with it, and new distribution
(Prime Video add-on, telco bundles) changes who the customer is and what each one
is worth. Four questions decide the economics: what content to buy, make and
push; whom to monetise through ads versus subscription and what each is worth;
which channels bring people who stay; and who will leave, why, and what keeps
them. They are one question seen from four sides: **for a given user, household
or cohort, what should we show next, through which surface and commercial model,
to maximise long-term contribution without hurting the experience?** The
platform answers it with machine learning that predicts (risk, propensity,
lifetime value), one knowledge graph over viewing, content, billing, acquisition
and experience data that explains and connects, and randomized holdouts that show
what an action is really worth.

## Act 1. The market moment (public facts)

| Fact | Figure | Source |
|---|---|---|
| India OTT audience | 601 million, 41% of population | Ormax OTT Audience Report 2025 |
| Active paid OTT subscriptions in India | 148 million | Ormax 2025 |
| Paid video OTT households | 143 million, 216 million subscriptions; video subscription revenue ₹14,800 crore, +61% in 2025 | FICCI-EY 2026 |
| Leader | JioHotstar, about 300 million subscribers (bundles included) | Outlook Business, Business Standard |
| Sony LIV paid base | 33.3 million, May 2023; the last public figure | Mint, via Wikipedia |
| SPNI FY26 | Revenue ₹6,830 crore (+9%), advertising +19%, subscription income −4% (Tata Play dispute) | Storyboard18, Exchange4media |
| New distribution | Sony LIV as a Prime Video add-on, ₹399 a month or ₹1,499 a year, from 21 October 2026 | Bollywood Hungama, MediaNews4U |
| Sports calendar | UEFA club competitions through 2026-27; ISL 2026-27 with YouTube as free streamer; Asian Games 2026; India tour of New Zealand; UFC; Asia Cup 2027 listed for June–July 2027 | SportBusiness, Free Press Journal, Indian Television, sonyliv.com |
| Viewer complaints | Ads on paid plans (sports, exclusives, reality), app crashes, billing that charges but does not activate, slow support | App Store reviews, m9.news, Kimola |
| Churn behaviour | 39% of US consumers cancelled an SVOD service in six months; about a quarter of cancellers are serial churners | Deloitte Digital Media Trends 2025, Deloitte TMT Predictions 2025 |

What the live site showed on 3 December 2026 (screenshots supplied by the
client): Hanuman Ansh as the hero exclusive; Best of NZ vs IND as the tour
closes; Champions League Matchday 6 on 9–10 December; UFC 335 on 13 December;
Asia Cup 2027 as upcoming; a deep Malayalam, Tamil, Telugu, Bengali and Marathi
slate; Crunchyroll anime; free TV shows and highlights next to crowned premium
originals; sponsor branding on titles (ChatGPT, Liebherr, Kohler, Spotify).

**So what.** Sony LIV's demand is event-shaped, regional and split between a
free ad-funded tier and a paid tier, and its distribution is moving to partners.
Averages hide all of that. Decisions have to be made per title, per segment and
per channel.

## Act 2. Four questions, one method

Each question gets the same treatment on the site: the decision, the data, the
published method, what the simulation shows and the rule we would run.

### Q1. What content should we acquire, commission and promote?

- **Decision.** Renew or bid for rights; commission new seasons; choose what the
  home rails promote.
- **Data.** Viewing by title, sign-ups and upgrades triggered by a title,
  renewal of its followers, its end date and what replaces it, its cost.
- **Method.** Attribute subscription revenue by viewing share and by acquisition
  hook, add ad revenue, subtract cost; look separately at pull (acquisition) and
  hold (retention), because a title can be strong at one and weak at the other.
  Value of a recommendation follows Gomez-Uribe and Hunt (2015).
- **Rule.** Acquire or renew when attributed revenue covers the fee; commission
  when followers renew well and the series has a next season; promote titles
  whose followers renew well but whose reach is small; plan a bridge before every
  tournament ends.

### Q2. Whom do we monetise through ads (AVOD) or subscription (SVOD), and what is each worth?

- **Decision.** Keep a viewer on the free tier and sell their attention, or ask
  them to pay; and at what price point (mobile plan versus premium).
- **Data.** Free-tier viewing, ad impressions and CPM by content, paywall
  encounters, live-sport windows, device.
- **Method.** Expected lifetime value from retention (Fader and Hardie 2007;
  Gupta et al. 2006). AVOD value is ad revenue per active month times expected
  active months; SVOD value is realised revenue per period times expected paid
  periods from the churn model. Upgrade propensity by logistic regression.
- **Rule.** Push the paywall only where predicted value gained is larger than ad
  value put at risk; offer the mobile plan to mobile-first, price-sensitive
  viewers; keep low-propensity viewers on ads and sell sponsorship around them.

### Q3. Which acquisition channels bring high-quality incremental users?

- **Decision.** Where to spend the next rupee of marketing and how to price
  partner deals.
- **Data.** Spend, installs, registrations, touchpoints, first-period renewal,
  realised revenue and predicted lifetime value by channel and campaign.
- **Method.** CAC, payback and LTV/CAC by channel; compare first, last and linear
  attribution; measure incrementality only with holdouts or geo experiments,
  because observational attribution misleads (Gordon et al. 2019; Lewis and Rao
  2015).
- **Rule.** Shift budget toward channels whose LTV/CAC is high and stable, cap
  partner bundles whose realised revenue per subscriber is low unless they lift
  retention, and run a geo holdout before scaling any channel.

### Q4. Who is likely to churn, why, and what intervention will retain them?

- **Decision.** Who to contact, with what, and who to leave alone.
- **Data.** Renewal dates, payment attempts, viewing trend, followed titles and
  their end dates, playback quality, support tickets.
- **Method.** Separate voluntary and involuntary churn models; reasons from the
  graph; act on uplift, not risk, because the riskiest customers are often not
  the most persuadable (Ascarza 2018; Lemmens and Gupta 2020); prove value with
  randomized control groups.
- **Rule.** Fix payment and playback first, bridge sports-led viewers to the next
  fixture, leave long-tenure light viewers alone where the test shows harm.

## Act 3. At Sony LIV scale

The simulation is a panel: a sample of synthetic paid subscribers and a sample of
synthetic free viewers, each weighted up to a reference size, the way audience
panels are. The paid weight uses the last public paid figure (33.3 million, May
2023). The free-tier size has no public figure, so it is an assumption the client
should replace. Totals at scale are shown with that caveat and with a calibration
check against SPNI's reported subscription income.

## Act 4. Approach: machine learning and the knowledge graph together

Machine learning ranks people (risk, upgrade propensity, lifetime value). The
knowledge graph is the shared layer underneath: it feeds the models, explains each
score and picks the action within consent and holdout rules. In the simulation,
graph features improved prediction in only one of four tests, so the graph's value
is mainly explanation, next steps and content economics; prediction is the
model's job. Randomized holdouts decide what is worth doing. The pilot (16 weeks,
one cohort) is proposed in conversation rather than on the site.

## Published methods referred to

- Ascarza, E. (2018). Retention futility: targeting high-risk customers might be ineffective. *Journal of Marketing Research*, 55(1).
- Lemmens, A., and Gupta, S. (2020). Managing churn to maximize profits. *Marketing Science*, 39(5).
- Fader, P., and Hardie, B. (2007). How to project customer retention. *Journal of Interactive Marketing*, 21(1).
- Gupta, S., Hanssens, D., Hardie, B., et al. (2006). Modeling customer lifetime value. *Journal of Service Research*, 9(2).
- Gordon, B., Zettelmeyer, F., Bhargava, N., and Chapsky, D. (2019). A comparison of approaches to advertising measurement: evidence from big field experiments at Facebook. *Marketing Science*, 38(2).
- Lewis, R., and Rao, J. (2015). The unfavorable economics of measuring the returns to advertising. *Quarterly Journal of Economics*, 130(4).
- Gomez-Uribe, C., and Hunt, N. (2015). The Netflix recommender system: algorithms, business value, and innovation. *ACM Transactions on Management Information Systems*, 6(4).
- Radcliffe, N., and Surry, P. (2011). Real-world uplift modelling with significance-based uplift trees. Stochastic Solutions white paper.
