"use strict";
// The ontology page: the research behind the knowledge graph, as seven domains
// of classes, the KPIs they feed, and the relationships that answer a question.
// Source: the team's own Sony LIV ontology research note. It is a design input,
// not a description of data held by any real service.

const ONTOLOGY_QUESTIONS = [
  "What content should the platform acquire, commission and promote?",
  "Which consumers can be monetised, through ad-supported or subscription, and what is their predicted lifetime value?",
  "Which acquisition channels bring high-quality incremental users?",
  "Which users are likely to churn, why, and what intervention will retain them?",
];

const ONTOLOGY_DOMAINS = [
  { key: "customer", title: "1. The customer", link: ["#customers", "At-risk customers"],
    classes: [
      ["Customer", "User ID, registration date, authentication status, age band, gender if consented, geography, type (free, paid, hybrid)"],
      ["Household", "Household ID (largely derived), number of profiles, shared devices and IPs, payer identity, household composition estimate"],
      ["Profile", "Profile ID, kids or adult status, preferred languages, genre affinities, maturity settings"],
      ["Audience segment", "Lifecycle, engagement, content-affinity and price-sensitivity segments"],
      ["User lifecycle", "Anonymous visitor, registered free user, trial, active subscriber, grace period, cancelled, dormant, reactivated"],
      ["Current state", "Propensity to subscribe, churn risk, renewal probability, ad responsiveness, offer sensitivity, content exhaustion risk"],
    ], kpis: [] },
  { key: "content", title: "2. The content", link: ["#content", "Content impact"],
    classes: [
      ["Content asset", "Title, series, season, episode, film, repurposed clip, live event or sport"],
      ["Content taxonomy", "Genre, subgenre, theme, mood, format, language, country of origin, target audience"],
      ["Content attributes", "Cast, director, creator, franchise, characters, production house, certification, duration"],
      ["Sports content", "Sport, tournament, league, team, match, season; live, replay, highlights or short form"],
      ["Rights owned", "Territory, language, platform, device, exclusivity, start and end date, type of rights"],
      ["Content cost", "Licence fee, production cost, localisation cost, marketing cost, content amortisation"],
      ["Localisation", "Original, dubbed and subtitle language, dubbed voice and cast, localisation quality"],
      ["Content lifecycle", "Upcoming, newly released, in season, completed, library, expiring, removed"],
    ], kpis: [] },
  { key: "consumption", title: "3. Consumption", link: ["#predict", "Predictive analytics"],
    classes: [
      ["Content display", "Content shown, placement, rail, position, promo artwork, time, device"],
      ["Content selection", "Click timestamp, source surface, recommendation ID, search result rank"],
      ["Content playback", "Start and end time, watch minutes, playback position, content, device, user"],
      ["Viewing quality", "Start-up time, buffering, crash, bitrate, resolution, playback failure"],
      ["Completion", "Percentage completed, episode completion, series completion"],
      ["Frequency", "Active days, sessions per day, titles per session, weekly and monthly frequency"],
      ["Recency", "Time since last visit, last playback, last completed title"],
      ["Depth and breadth", "Episodes per series, consecutive episodes, season progression; genres, languages, titles and formats consumed"],
      ["Binge behaviour", "Episodes in sequence, inter-episode gap, binge duration"],
      ["Live behaviour", "Live join time, minutes watched, peak concurrency, match completion"],
      ["Discovery event", "Search, browse, recommendation click, deep link, notification click"],
      ["Engagement action", "Add to watchlist, like, share, download, reminder, follow team or show"],
    ], kpis: ["Total active users (daily, weekly, monthly), with one clear definition of active", "Watch time per user", "Active days per user", "Sessions per active user",
      "Titles watched", "Completion rate (episode to episode)", "Series completion", "Time to first play", "Search-to-play conversion",
      "Impression-to-play conversion", "Recommendation acceptance", "Content discovery breadth", "Live-event stickiness", "Days since last active session"] },
  { key: "monetisation", title: "4. Monetisation", link: ["#monetise", "Monetisation"],
    classes: [
      ["Monetisation type", "Free (ad supported), mobile only, premium, monthly, annual, non-ad supported"],
      ["Subscription", "Start, renewal and expiry date, status, billing cycle, acquisition source, blended acquisition cost"],
      ["Offer", "Discount, free trial, coupon, bundle, cashback, introductory price"],
      ["Transaction", "Gross amount, discount, tax, net revenue, refund, currency, timestamp"],
      ["Payment method", "Card, UPI, wallet, app store, telco billing, partner billing"],
      ["Payment status", "Successful, failed, retried, grace period, refunded, chargeback"],
      ["Cancellation", "Cancellation and effective date, voluntary or involuntary, reason, grace period"],
      ["Bundle", "Telco, broadband, OEM, aggregator, connected-TV or other partner bundle"],
      ["Renewal", "Auto-renew state, renewal success, renewal failure, reactivation"],
    ], kpis: ["Visitor-to-registration conversion", "Registration-to-trial conversion", "Trial-to-paid conversion", "Monthly-to-annual upgrade", "Renewal rate",
      "Voluntary churn (own cancellation)", "Involuntary churn (pack expiry, payment failure), to be defined clearly", "Downgrade rate", "Reactivation rate",
      "Average revenue per paying user", "Net subscription revenue", "Payment failure rate", "Revenue retention", "Customer LTV"] },
  { key: "acquisition", title: "5. Customer acquisition", link: null,
    classes: [
      ["Acquisition channel", "Paid search, social, affiliate, OEM, telco, app store, organic, coupon"],
      ["Campaign", "Campaign ID and variables, start and end date, budget, targeted cohort"],
      ["Creative", "Format, message, featured title, celebrity, sport, language, call to action"],
      ["Touchpoint", "Impression, click, install, app open, registration, subscription"],
      ["Attribution", "First, last and multi-touch, view-through, attribution window (critical for card mandates, where inactive periods are high)"],
      ["Acquisition cohort", "Acquisition date, campaign, channel, offer, content hook"],
      ["Marketing cost", "Media spend, agency fee, incentive, affiliate fee, production cost"],
      ["Install quality", "Fraud traffic and installs, uninstall, registration, playback, paid conversion"],
    ], kpis: ["Cost per install", "Cost per registered user", "Gross customer acquisition cost", "Incremental customer acquisition cost", "Day-7, day-30 and day-90 retention",
      "Revenue and contribution by acquisition cohort", "CAC payback period", "LTV/CAC ratio", "Fraud rate"] },
  { key: "retention", title: "6. Customer retention", link: ["#retain", "Retention"],
    classes: [
      ["Churn event", "Cancellation, expiry, non-renewal, prolonged inactivity even if not churned out"],
      ["Churn type", "Voluntary, involuntary, seasonal (for example post-Diwali or sports led), content led, price led, experience"],
      ["Churn signal", "Falling frequency, declining watch time, payment failure, searches with no result"],
      ["Intervention", "Recommendation, notification, email, price offer, payment retry, intervention cohort"],
      ["Control group", "Comparable audience not receiving the intervention, against one that does"],
      ["Outcome", "Renewal, continued activity, reactivation, downgrade, cancellation"],
      ["Reason", "Declared reason, inferred reason, supporting evidence of loss"],
    ], kpis: ["Subscriber retention % (of the intervention group)", "Win-back conversion rate", "Churn risk score", "Cost per retained subscriber (added to CAC in LTV as retention cost)",
      "Incremental retention rate lift", "Renewal probability score"] },
  { key: "experience", title: "7. Customer experience and device", link: ["#insights", "Insights"],
    classes: [
      ["Device", "Mobile, web, smart TV, connected-TV device (STB or Fire stick), operating system, model"],
      ["Application", "App version, release version, feature flags"],
      ["Network", "Connection type, bandwidth, ISP, gateway"],
      ["Experience event", "App crash, playback failure, buffering, login failure, payment failure"],
      ["Feature usage", "Search, downloads, watchlist, casting, profiles, parental controls"],
      ["Customer support", "Complaint, issue type, resolution time, satisfaction or NPS"],
    ], kpis: [] },
];

const ONTOLOGY_RELATIONSHIPS = [
  ["Identity", ["Household contains account", "Account contains profile", "Account owns subscription", "Profile uses device", "Payer purchases subscription", "User belongs to audience segment", "Segment changes over time"]],
  ["Content", ["Series contains seasons", "Season contains episodes", "Title belongs to genre", "Title features talent", "Title belongs to franchise", "Title has original language", "Title has dubbed or subtitled version", "Title is governed by rights window", "Title incurs content and localisation costs"]],
  ["Discovery and consumption", ["Profile receives content impression", "Impression occurs in placement", "Impression uses artwork or creative", "Profile selects title", "Selection initiates playback", "Playback occurs on device", "Playback experiences quality events", "Playback contributes to engagement state", "Playback is attributed to recommendation, search, campaign or organic discovery"]],
  ["Acquisition", ["Campaign runs on channel", "Campaign uses creative", "Creative features content, talent or offer", "Touchpoint is exposed to user", "Touchpoint contributes to registration or subscription", "User belongs to acquisition cohort", "Cohort generates revenue and retention outcomes", "Campaign incurs acquisition cost"]],
  ["Monetisation", ["Account purchases plan", "Plan is modified by offer", "Subscription generates transaction", "Transaction is processed through payment method", "Transaction results in partner commission", "Viewing session creates ad opportunities", "Ad opportunity results in impression or unfilled inventory", "Impression generates gross and net advertising revenue"]],
  ["Retention", ["User exhibits churn signals", "Churn signal is associated with probable cause(s)", "User receives intervention", "Intervention targets churn cause", "Intervention produces outcome", "Outcome is compared with control group", "Incremental retention changes expected lifetime value", "Incremental retention incurs an additional retention cost"]],
  ["Content economics", ["Content drives acquisition", "Content drives engagement", "Content influences retention", "Content generates subscription and advertising revenue", "Content incurs rights, production, localisation and marketing costs", "Revenue minus attributable and allocated costs determines contribution (at an IP level)"]],
];

/* Retention KPIs from the ontology that this simulation can measure. Shown on the Retention page. */
function retentionKpiTable() {
  const k = state.overview.retention_kpis, e = k.experiment;
  const signed = (x) => (x > 0 ? "+" : "") + pct(x);
  const rows = [
    e && ["Subscriber retention % (intervention group)", pct(e.treatment_retention),
      `Renewed within 30 days of period end, among ${whole(e.treatment_n)} accounts in the randomized content-bridge test who were acted on.`],
    e && ["Retention % (control group)", pct(e.control_retention), "The same measure for comparable accounts left alone."],
    e && ["Incremental retention rate lift", `${signed(e.lift)} (${signed(e.low)} to ${signed(e.high)})`,
      `Treatment minus control, 95% interval, ${e.verdict}. This mixes a segment that was helped with one that was harmed; the next table splits them.`],
    e && ["Cost per retained subscriber", e.cost_per_retained === null ? "No net gain" : rupees(e.cost_per_retained),
      e.cost_per_retained === null
        ? `Test spend ${rupees(e.spend)}; across all segments the recommendation kept no extra subscribers, so there is no cost per retained subscriber. The segment table shows where it worked.`
        : `Test spend ${rupees(e.spend)} divided by about ${whole(Math.round(e.incremental_retained))} extra renewals. Simulated unit cost, not a real rate.`],
    ["Win-back conversion rate", pct(k.win_back.rate), `${whole(k.win_back.returned)} of ${whole(k.win_back.lapses)} lapses returned within 180 days.`],
    ["Churn risk score (mean voluntary)", pct(k.mean_p_voluntary), `Average modelled chance of choosing to leave across ${whole(k.scored)} scored renewals.`],
    ["Renewal probability score (mean)", pct(k.mean_renewal_probability), "One minus the voluntary and involuntary loss probabilities, averaged."],
  ].filter(Boolean);
  return [table(["Ontology KPI", "In this simulation", "How it is measured"], rows),
    h("h3", {}, "The same KPIs by segment of the test"),
    table(["Segment", "Acted on", "Retention (act)", "Retention (control)", "Lift (95% interval)", "Verdict", "Cost per retained"],
      k.segments.map((g) => [capital(words(g.segment)), whole(g.treatment_n), pct(g.treatment_retention), pct(g.control_retention),
        `${signed(g.lift)} (${signed(g.low)} to ${signed(g.high)})`, g.verdict, g.cost_per_retained !== null ? rupees(g.cost_per_retained) : g.verdict === "increases loss" ? "None: it lost subscribers" : "Not established"])),
    h("p", { class: "muted" }, "Each recommendation is an in-app message at a simulated ₹0.20, so the cost per subscriber kept is small. Only one randomized test exists in this simulation, so these KPIs cover that one intervention. A payment-retry or offer test would need its own control group.")];
}

/* Acquisition channels measured from the synthetic context table. */
function acquisitionTable() {
  const a = state.overview.acquisition, money = (v) => (v === null || v === undefined ? "–" : rupees(v));
  const ratio = (v, suffix) => (v === null || v === undefined ? "–" : `${v.toFixed(1)}${suffix}`);
  return [
    table(["Channel", "Accounts", "Active now", "Renewed first period", "Revenue per account"],
      a.by_channel.map((c) => [c.label, whole(c.accounts), whole(c.active), pct(c.first_renewal), rupees(c.revenue_per_account)])),
    h("h3", {}, "Spend and acquisition cost"),
    table(["Channel", "Spend", "Cost per install", "Cost per registration", "CAC", "Payback", "Revenue to date per ₹1 spent"],
      a.by_channel.map((c) => [c.label, money(c.spend), money(c.cost_per_install), money(c.cost_per_registration), money(c.cac),
        ratio(c.payback_months, " months"), ratio(c.revenue_to_date_per_cac, "×")])),
    h("p", { class: "muted" }, `Blended CAC is ${rupees(a.funnel_total.blended_cac)} across ${whole(a.funnel_total.acquired)} accounts. Spend and funnel counts are simulated from assumed unit costs, so these are illustrations of the calculation, not benchmarks. Revenue to date is what each cohort has paid so far, not a predicted lifetime value. Incremental CAC needs a holdout test, which this simulation does not run.`),
    h("h3", {}, "Who gets the credit: first, last and linear touch"),
    table(["Channel", "First touch", "Last touch (acquired through)", "Linear"],
      a.attribution.map((c) => [c.label, whole(Math.round(c.first)), whole(Math.round(c.last)), whole(Math.round(c.linear))])),
    h("p", { class: "muted" }, "Earlier touches are simulated and skew to awareness channels such as social and paid search, so last-touch credit under-counts them. Direct channels are otherwise assigned at random, so gaps in renewal between them are chance. Telco, aggregator and partner bundle follow the billing owner, and partner-billed subscribers behave differently by construction. Nothing here says which real channel is better."),
    h("h3", {}, "Largest campaigns (a channel pushing one title)"),
    table(["Campaign", "Accounts", "Renewed first period"], a.top_campaigns.map((c) => [c.label, whole(c.accounts), pct(c.first_renewal)])),
  ];
}

function ontologyDomain(domain) {
  const open = domain.key === "retention";
  return h("details", { class: "card", open, id: `ont-${domain.key}` },
    h("summary", {}, h("b", {}, domain.title), " ", h("span", { class: "muted" }, `${domain.classes.length} classes`
      + (domain.kpis.length ? ` · ${domain.kpis.length} KPIs` : ""))),
    table(["Class", "Variables"], domain.classes),
    domain.kpis.length ? h("div", {}, h("h3", {}, "Key KPIs derived"), domain.kpis.map((k) => h("span", { class: "tag" }, k))) : null,
    domain.key === "retention" ? [h("h3", {}, "Measured in this demo (simulated)"), retentionKpiTable()] : null,
    domain.key === "acquisition" ? [h("h3", {}, "Channels and campaigns in this demo (simulated)"), acquisitionTable()] : null,
    domain.link ? h("p", {}, "In this demo: ", h("a", { href: domain.link[0] }, `${domain.link[1]} ›`)) : null);
}

function ontologyPage() {
  const classCount = ONTOLOGY_DOMAINS.reduce((n, d) => n + d.classes.length, 0);
  const kpiCount = ONTOLOGY_DOMAINS.reduce((n, d) => n + d.kpis.length, 0);
  const relCount = ONTOLOGY_RELATIONSHIPS.reduce((n, [, items]) => n + items.length, 0);
  return [
    pageHead("The ontology", "One vocabulary for customers, content, money and experience.",
      "This is the design research behind the knowledge graph: the classes and variables worth capturing, the KPIs that come from them, and the relationships that let one question draw on all of them together."),
    tiles([["Domains", ONTOLOGY_DOMAINS.length], ["Classes", classCount], ["KPIs", kpiCount], ["Relationships", relCount]]),
    card("The questions it must answer", "Four problems for an OTT platform like Sony LIV.",
      h("ul", {}, ONTOLOGY_QUESTIONS.map((q) => h("li", {}, q)))),
    card("The question that ties them together",
      "Every variant of the four questions above is a version of this one.",
      h("blockquote", {}, "For a particular user, profile, household or cohort, what content or experience should the platform present next, through which surface and commercial model, in order to maximise expected long-term contribution while maintaining user experience?")),
    h("section", { class: "band" }, h("p", { class: "eyebrow" }, "Classes and variables"), h("h2", {}, "Seven domains"),
      h("div", { class: "stack" }, ONTOLOGY_DOMAINS.map(ontologyDomain))),
    h("section", { class: "band" }, h("p", { class: "eyebrow" }, "Relationships"),
      h("h2", {}, "How the classes connect"),
      h("p", { class: "muted" }, "These sets are meant to be used together to answer a question or to build the knowledge graph."),
      h("div", { class: "features three" }, ONTOLOGY_RELATIONSHIPS.map(([name, items]) => h("article", { class: "card feature" },
        h("h3", {}, name), h("ul", {}, items.map((item) => h("li", {}, item))))))),
    card("What this demo covers today",
      "The prototype implements the retention slice of this ontology, on synthetic data. The wider research is the roadmap, not something the demo already does.",
      h("p", {}, "Built: churn signals, reasons, interventions with a control group, payment and cancellation, content catalogue and calendar, playback quality and support, and acquisition channel, campaign, simulated spend and touches, and device as graph nodes or tables. ",
        "Only a thin start: a rights flag on the calendar, and campaigns that are a channel plus the title that drove sign-up. Not built: incremental CAC and attribution from real touchpoint data, advertising, household identity, content cost and title-level contribution. Spend, funnel and touches are simulated."),
      h("p", {}, h("a", { href: "#graph" }, "See the live graph ›"))),
  ];
}
